"""Run and log one Paper 3 condition (prereg v0.5). Example:

  python scripts/run_condition.py --dataset nih --cache-dir /workspace/p3/cache --out /workspace/p3/runs \
      --leak-type 3 --rate 0.10 --detector hash_baseline --seed 0

Detectors: none | hash_baseline | cleanvision | phash_embedding | selfclean | fastdup | linker | cleanlab.
Embedding detectors read <emb-dir>/<name>/{items.csv,emb.npy} (selfclean, fastdup, linker, imagenet), made
by prepare_items.py plus the matching *_embed.py script. phash_embedding = max(pHash, ImageNet cosine).
cleanlab is the negative control: it removes the same number of images the hash baseline removes in the
same condition (removal budget), ranked by label-issue score.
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--emb-dir", help="default <out>/<dataset>/emb")
    ap.add_argument("--leak-type", type=int, choices=[0, 1, 2, 3], required=True)
    ap.add_argument("--rate", type=float, required=True)
    ap.add_argument("--detector", default="none")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--threshold-mode", choices=["calibrated", "default"], default="calibrated",
                    help="default = tool's documented cut-off (sensitivity analysis); calibrated = prereg rule")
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
    label = a.detector + ("@default" if a.threshold_mode == "default" else "")
    cond = Condition(a.dataset, a.leak_type, a.rate, label, a.seed)
    recipe = Recipe(arch=cfg["arch"], multilabel=cfg["multilabel"], n_out=cfg["n_out"], workers=a.workers)
    if a.smoke:
        recipe = Recipe(arch="resnet18", multilabel=cfg["multilabel"], n_out=cfg["n_out"], pretrained=False,
                        batch_size=16, max_epochs=1, patience=1, workers=0)
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    lt = a.leak_type or 1
    leaky = inject(tr, T, P, lt, a.rate if a.leak_type else 0.0, a.seed, image_col)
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
    if a.detector == "cleanlab":
        # removal budget = images the hash baseline removes in this condition
        hT, hC = fns_for("hash_baseline")
        h_thr = calibrate_detector("hash_baseline", df, a.dataset, work, hC)["threshold"]
        hstore = ScoreStore(work / "scores" / "hash_baseline_T.json")
        _, hrec = build_condition(Condition(a.dataset, a.leak_type, a.rate, "hash_baseline", a.seed), tr, T, P,
                                  image_col, score_fn=hT, threshold=h_thr, score_cache=hstore.d)
        hstore.save()
        budget = hrec.get("detector", {}).get("flagged", 0)
        from medimg_leakage.detectors.cleanlab_control import CleanlabControl
        from medimg_leakage.detectors.embedding import torchvision_embedder
        from medimg_leakage.train import load_image
        Y = leaky[cfg["labels"]].to_numpy() if cfg["multilabel"] else leaky["label"].to_numpy()
        from medimg_leakage.condition import row_key
        cl = CleanlabControl(torchvision_embedder("resnet50"), seed=a.seed)
        inet = emb_dir / "imagenet"
        if (inet / "emb.npy").is_file():  # same ImageNet ResNet-50 features, computed once per dataset
            E = load_embeddings(inet / "items.csv", inet / "emb.npy")
            X = np.stack([E[row_key(i, p)] for i, p in zip(leaky[image_col], leaky["perturb"].fillna(""))])
            s = cl.score_features(X, Y, cfg["multilabel"])
        else:
            arrs = [load_image(cache, int(r), p) for r, p in zip(leaky["cache_row"], leaky["perturb"].fillna(""))]
            s = cl.score_labels(arrs, Y, cfg["multilabel"])
        smap = {row_key(i, p): v for i, p, v in zip(leaky[image_col], leaky["perturb"].fillna(""), s)}
        score_fns["cleanlab"] = lambda keys: [smap[k] for k in keys]
        thresholds["cleanlab"] = float(np.sort(s)[::-1][budget - 1]) if budget > 0 else float("inf")
    elif a.detector != "none":
        fT, fC = fns_for(a.detector)
        score_fns[label] = fT
        thresholds[label] = (DEFAULT_THRESHOLDS[a.detector] if a.threshold_mode == "default"
                             else calibrate_detector(a.detector, df, a.dataset, work, fC)["threshold"])
        if a.detector in ("hash_baseline", "cleanvision", "phash_embedding"):
            stores[label] = ScoreStore(work / "scores" / f"{a.detector}_T.json")
    if a.calibrate_only:
        print("P3CALIB", a.dataset, a.detector, json.dumps({k: float(v) for k, v in thresholds.items()}))
        return
    ext_name = cfg["external"]
    ext_npy = Path(a.cache_dir) / f"{ext_name}_224.npy"
    external = None
    if ext_npy.is_file():
        import pandas as pd
        external = (ext_name, pd.read_csv(Path(a.cache_dir) / f"{ext_name}_224_index.csv"),
                    np.load(ext_npy, mmap_mode="r"))
    elif a.stage == "grid":
        raise SystemExit(f"external evaluation set {ext_npy} is missing; grid runs require it (prereg section 4)")
    else:
        print(f"WARNING: no external set {ext_npy}; external evaluation skipped (stage={a.stage})")
    recipe_note = f"stage={a.stage}; threshold_mode={a.threshold_mode}" + ("; NOT REPORTABLE (pre-freeze)" if a.stage != "grid" else "")
    res = run_condition(cond, df, cache, work, Path(a.out) / "logs", recipe, score_fns=score_fns,
                        thresholds=thresholds, score_stores=stores, n_boot=a.n_boot,
                        manifest_hash=meta["manifest_hash"], repo=Path(__file__).resolve().parents[1],
                        require_clean=not a.allow_dirty, note=recipe_note, external=external)
    t = res["metrics"].get("test", {}).get("macro_auroc", {})
    print("P3RUN", res["run_id"], cond.key, json.dumps({"macro_auroc": t, "record": res["metrics"]["condition_record"]},
                                                       default=str)[:600])


if __name__ == "__main__":
    main()
