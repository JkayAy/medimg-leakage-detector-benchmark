"""Run and log one Paper 3 condition (prereg v0.7). Example:

  python scripts/run_condition.py --dataset nih --cache-dir /workspace/p3/cache --out /workspace/p3/runs \
      --leak-type 3 --rate 0.10 --detector hash_baseline --seed 0

Detectors: none | hash_baseline | cleanvision | phash_embedding | selfclean | fastdup | linker | cleanlab.
Embedding detectors read <emb-dir>/<name>/{items.csv,emb.npy} (selfclean, fastdup, linker, imagenet), made
by prepare_items.py plus the matching *_embed.py script. phash_embedding = max(pHash, ImageNet cosine).
Cleaning modes (--threshold-mode): calibrated (prereg rule), default (tool default; sensitivity), budget
(operating-curve arm: remove the top --budget-mult x k rows by score, k = rows injected). Budget-only
scorers: random (chance line) and cleanlab (negative control: label-issue score, no train-test pairing).
Size control: --detector random_removal --matched <det> trains on the reference set minus as many random
rows as <det> flagged in the matched leaky condition (same type, rate, seed).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

EMBEDDING_DETECTORS = {"selfclean": "selfclean", "fastdup": "fastdup", "linker": "linker"}

# Tool defaults for the default-threshold sensitivity analysis (prereg v0.6 section 5.3), read from the
# released source on 11 Nov 2026 (see registers/detector_register.csv). Only tools with a documented cut-off
# on the score we use are listed; the others are covered by the full threshold-range analysis.
#   cleanvision 0.3.7: near duplicates = identical 8x8 pHash, exact = identical MD5; our score is 1.0 for an
#     exact set, 0.9 for a near set, so the tool's own flagging is score >= 0.9.
#   fastdup 2.54: ccthreshold default 0.96 groups "very similar images" into duplicate components.
DEFAULT_THRESHOLDS = {"cleanvision": 0.9, "fastdup": 0.96}
STORED = ("hash_baseline", "cleanvision", "phash_embedding")  # live-scored detectors with a persistent score cache


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--emb-dir", help="default <out>/<dataset>/emb")
    ap.add_argument("--leak-type", type=int, choices=[0, 1, 2, 3, 4], required=True,
                    help="4 = donor composition control (calibration-split images, uncleaned only)")
    ap.add_argument("--rate", type=float, required=True)
    ap.add_argument("--detector", default="none")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--threshold-mode", choices=["calibrated", "default", "budget"], default="calibrated",
                    help="default = tool's documented cut-off (sensitivity analysis); calibrated = prereg rule; "
                         "budget = remove top budget-mult x k rows (operating-curve arm)")
    ap.add_argument("--budget-mult", type=float, help="budget mode: removal budget as a multiple of k")
    ap.add_argument("--matched", help="random_removal: the detector whose flagged count is matched")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--stage", default="grid", help="e.g. dryrun: recorded in the run notes and config")
    ap.add_argument("--smoke", action="store_true", help="tiny random-weight recipe for code tests; not reportable")
    ap.add_argument("--allow-dirty", action="store_true", help="smoke tests only; logged runs need a clean tree")
    ap.add_argument("--calibrate-only", action="store_true",
                    help="compute and save the detector's calibration-split threshold, then exit (grid setup)")
    a = ap.parse_args()

    import numpy as np

    from medimg_leakage.condition import Condition, build_condition
    from medimg_leakage.detectors.hashing import HashBaseline
    from medimg_leakage.detectors.precomputed import load_embeddings, score_fn_from_embeddings
    from medimg_leakage.experiment import (DATASETS, SPLIT_SEED, ScoreStore, calibrate_detector, get_split,
                                           live_score_fn, load_index, lookup_for, run_condition)
    from medimg_leakage.inject import inject
    from medimg_leakage.train import Recipe

    cfg = DATASETS[a.dataset]
    image_col = cfg["image_col"]
    work = Path(a.out) / a.dataset
    emb_dir = Path(a.emb_dir) if a.emb_dir else work / "emb"
    df = load_index(a.cache_dir, a.dataset)
    cache = np.load(Path(a.cache_dir) / f"{a.dataset}_224.npy", mmap_mode="r")
    meta = json.loads((Path(a.cache_dir) / f"{a.dataset}_224_cache.json").read_text())
    parts, _ = get_split(df, a.dataset, work)
    if a.threshold_mode == "default" and a.detector not in DEFAULT_THRESHOLDS:
        raise SystemExit(f"{a.detector} has no documented default threshold; see DEFAULT_THRESHOLDS")
    if a.detector in ("random", "cleanlab") and a.threshold_mode != "budget":
        raise SystemExit(f"{a.detector} has no threshold; use --threshold-mode budget")
    if (a.threshold_mode == "budget") != (a.budget_mult is not None):
        raise SystemExit("--budget-mult goes with --threshold-mode budget, and only with it")
    if (a.detector == "random_removal") != bool(a.matched):
        raise SystemExit("--matched goes with --detector random_removal, and only with it")
    if a.detector == "random_removal":
        label = f"random_removal@{a.matched}"
    elif a.threshold_mode == "budget":
        label = f"{a.detector}@budget{a.budget_mult:g}"
    else:
        label = a.detector + ("@default" if a.threshold_mode == "default" else "")
    cond = Condition(a.dataset, a.leak_type, a.rate, label, a.seed)
    recipe = Recipe(arch=cfg["arch"], multilabel=cfg["multilabel"], n_out=cfg["n_out"], workers=a.workers)
    if a.smoke:
        recipe = Recipe(arch="resnet18", multilabel=cfg["multilabel"], n_out=cfg["n_out"], pretrained=False,
                        batch_size=16, max_epochs=1, patience=1, workers=0)
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    if a.leak_type == 4 and a.detector != "none":
        raise SystemExit("the donor control (--leak-type 4) is never cleaned")
    lt = a.leak_type if a.leak_type in (1, 2, 3) else (1 if a.leak_type == 0 else 4)
    import pandas as pd
    donor = pd.concat([parts["calib_T"], parts["calib_P"]], ignore_index=True)
    leaky = inject(tr, T, P, lt, a.rate if a.leak_type else 0.0, a.seed, image_col, donor=donor)
    cal = [inject(tr, parts["calib_T"], parts["calib_P"], t, 0.10, SPLIT_SEED, image_col) for t in (1, 2, 3)]

    def fns_for(name):
        """(score_fn against T, score_fn against calib_T) for a detector name."""
        if name in ("hash_baseline", "cleanvision"):
            det = HashBaseline() if name == "hash_baseline" else __import__(
                "medimg_leakage.detectors.cleanvision_det", fromlist=["x"]).CleanVisionDetector()
            return (live_score_fn(det, cache, lookup_for([leaky], image_col), T),
                    live_score_fn(det, cache, lookup_for(cal, image_col), parts["calib_T"]))
        src = "imagenet" if name == "phash_embedding" else EMBEDDING_DETECTORS[name]
        E = load_embeddings(emb_dir / src / "items.csv", emb_dir / src / "emb.npy")
        keys_T = [str(k) for k in T[image_col]]
        keys_C = [str(k) for k in parts["calib_T"][image_col]]
        fT, fC = score_fn_from_embeddings(E, keys_T), score_fn_from_embeddings(E, keys_C)
        if name != "phash_embedding":
            return fT, fC
        hT, hC = fns_for("hash_baseline")
        return (lambda k: np.maximum(fT(k), hT(k))), (lambda k: np.maximum(fC(k), hC(k)))

    score_fns, thresholds, stores = {}, {}, {}
    n_remove = None
    if a.detector == "random_removal":
        # n = rows the matched detector flags (calibrated threshold) in the matched leaky condition
        mT, mC = fns_for(a.matched)
        m_thr = calibrate_detector(a.matched, df, a.dataset, work, mC)["threshold"]
        mstore = ScoreStore(work / "scores" / f"{a.matched}_T.json") if a.matched in STORED else None
        _, mrec = build_condition(Condition(a.dataset, a.leak_type, a.rate, a.matched, a.seed), tr, T, P,
                                  image_col, score_fn=mT, threshold=m_thr,
                                  score_cache=mstore.d if mstore is not None else None)
        if mstore is not None:
            mstore.save()
        n_remove = mrec["detector"]["flagged"]
    elif a.detector == "cleanlab":
        from medimg_leakage.condition import row_key
        from medimg_leakage.detectors.cleanlab_control import CleanlabControl
        from medimg_leakage.detectors.embedding import torchvision_embedder
        from medimg_leakage.train import load_image
        Y = leaky[cfg["labels"]].to_numpy() if cfg["multilabel"] else leaky["label"].to_numpy()
        cl = CleanlabControl(torchvision_embedder("resnet50"), seed=a.seed)
        inet = emb_dir / "imagenet"
        if (inet / "emb.npy").is_file():  # same ImageNet ResNet-50 features, computed once per dataset
            E = load_embeddings(inet / "items.csv", inet / "emb.npy")
            X = np.stack([E[row_key(i, p)] for i, p in zip(leaky[image_col], leaky["perturb"].fillna(""))])
            s = cl.score_features(X, Y, cfg["multilabel"])
        else:
            arrs = [load_image(cache, int(r), p) for r, p in zip(leaky["cache_row"], leaky["perturb"].fillna(""))]
            s = cl.score_labels(arrs, Y, cfg["multilabel"])
        smap = {row_key(i, p): float(v) for i, p, v in zip(leaky[image_col], leaky["perturb"].fillna(""), s)}
        score_fns[label] = lambda keys: [smap[k] for k in keys]
    elif a.detector not in ("none", "random"):
        fT, fC = fns_for(a.detector)
        score_fns[label] = fT
        if a.threshold_mode == "default":
            thresholds[label] = DEFAULT_THRESHOLDS[a.detector]
        elif a.threshold_mode == "calibrated" or a.calibrate_only:
            thresholds[label] = calibrate_detector(a.detector, df, a.dataset, work, fC)["threshold"]
        if a.detector in STORED:
            stores[label] = ScoreStore(work / "scores" / f"{a.detector}_T.json")
    if a.calibrate_only:
        if a.threshold_mode != "calibrated" or a.detector in ("none", "random", "cleanlab", "random_removal"):
            raise SystemExit("--calibrate-only is for a thresholded detector in calibrated mode")
        print("P3CALIB", a.dataset, a.detector, json.dumps({k: float(v) for k, v in thresholds.items()}))
        return
    ext_name = cfg["external"]
    ext_npy = Path(a.cache_dir) / f"{ext_name}_224.npy"
    external = None
    if ext_npy.is_file():
        external = (ext_name, pd.read_csv(Path(a.cache_dir) / f"{ext_name}_224_index.csv"),
                    np.load(ext_npy, mmap_mode="r"))
    elif a.stage == "grid":
        raise SystemExit(f"external evaluation set {ext_npy} is missing; grid runs require it (prereg section 4)")
    else:
        print(f"WARNING: no external set {ext_npy}; external evaluation skipped (stage={a.stage})")
    recipe_note = f"stage={a.stage}; threshold_mode={a.threshold_mode}" + (f"; budget_mult={a.budget_mult:g}" if a.budget_mult is not None else "") + ("; NOT REPORTABLE (pre-freeze)" if a.stage != "grid" else "")
    res = run_condition(cond, df, cache, work, Path(a.out) / "logs", recipe, score_fns=score_fns,
                        thresholds=thresholds, score_stores=stores, n_boot=a.n_boot,
                        manifest_hash=meta["manifest_hash"], repo=Path(__file__).resolve().parents[1],
                        require_clean=not a.allow_dirty, note=recipe_note, external=external, stage=a.stage,
                        n_remove=n_remove)
    t = res["metrics"].get("test", {}).get("macro_auroc", {})
    print("P3RUN", res["run_id"], cond.key, json.dumps({"macro_auroc": t, "record": res["metrics"]["condition_record"]},
                                                       default=str)[:600])


if __name__ == "__main__":
    main()
