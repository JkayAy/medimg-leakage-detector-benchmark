"""One logged Paper 3 run: build the condition, train the fixed classifier, evaluate on T (prereg v0.5).

Kept separate from the CLI (scripts/run_condition.py) so that it can be tested on synthetic data.
Everything that is fixed per dataset (reference split, detector thresholds, detector scores against T) is
computed once, saved under <out>/<dataset>/ with hashes, and reused by every condition.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .condition import Condition, build_condition, calibrate, row_key, training_set_hash
from .data import CHEXPERT_TO_NIH, HAM_DX, NIH_LABELS, PAD_TO_HAM
from .metrics import (auroc, brier, calibration_slope_intercept, ece, eligible_labels, group_bootstrap, macro_auroc,
                      macro_auroc_fixed, one_hot)
from .splits import apply_exclusions, check_split, reference_split
from .volume_lock import atomic_write_text, locked

EXCLUSIONS = Path(__file__).resolve().parents[2] / "registers" / "cross_split_exclusions.csv"

SPLIT_SEED = 20261108
DATASETS = {
    "nih": {"image_col": "Image Index", "arch": "densenet121", "multilabel": True, "labels": NIH_LABELS,
            "n_out": len(NIH_LABELS), "age_col": "Patient Age", "external": "chexpert",
            "subgroups": ["sex", "age_band", "View Position"]},
    "ham": {"image_col": "image_id", "arch": "resnet50", "multilabel": False, "labels": [], "n_out": 7,
            "age_col": "age", "external": "pad",
            "subgroups": ["sex", "age_band", "dataset"]},  # HAM `dataset` = contributing site / image source
}
AGE_BANDS = [0, 18, 40, 60, 80, 200]  # [0,18) [18,40) [40,60) [60,80) [80,+)


def load_index(cache_dir: str | Path, dataset: str, size: int = 224) -> pd.DataFrame:
    df = pd.read_csv(Path(cache_dir) / f"{dataset}_{size}_index.csv")
    age = pd.to_numeric(df[DATASETS[dataset]["age_col"]], errors="coerce")
    df["age_band"] = pd.cut(age, AGE_BANDS, right=False, labels=["<18", "18-39", "40-59", "60-79", "80+"]).astype(str)
    df["sex"] = df["sex"].astype(str)
    return df


def frame_sha(frame: pd.DataFrame, cols: list[str]) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(frame[cols], index=False).values.tobytes()).hexdigest()


def get_split(df: pd.DataFrame, dataset: str, work: Path) -> tuple[dict[str, pd.DataFrame], str]:
    """Reference split, computed once and saved (protocol: split files are saved and hashed)."""
    image_col = DATASETS[dataset]["image_col"]
    path = work / "split.csv"
    if path.is_file():
        role_df = pd.read_csv(path)
        role = df[image_col].map(dict(zip(role_df[image_col], role_df["role"])))
        if EXCLUSIONS.is_file():  # a split saved before the exclusion list existed must not be reused
            ex = pd.read_csv(EXCLUSIONS, dtype=str)
            ex = set(ex.loc[ex["dataset"] == dataset, "train_image"])
            stale = df[image_col].astype(str).isin(ex) & (role == "train")
            if stale.any():
                raise SystemExit(f"{path} predates registers/cross_split_exclusions.csv; use a fresh --out")
    else:
        role = reference_split(df, seed=SPLIT_SEED, image_col=image_col)
        if EXCLUSIONS.is_file():
            ex = pd.read_csv(EXCLUSIONS, dtype=str)
            ex = set(ex.loc[ex["dataset"] == dataset, "train_image"])
            if ex:
                role = apply_exclusions(role, df[image_col], ex)
        work.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, pd.DataFrame({image_col: df[image_col], "group_id": df["group_id"],
                                              "role": role}).to_csv(index=False))
    counts = check_split(df, role)
    (work / "split_counts.json").write_text(json.dumps(counts, indent=2))
    split_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    parts = {r: df[role == r].reset_index(drop=True) for r in sorted(role.unique())}
    return parts, split_hash


class ScoreStore:
    """Persistent key -> score map for one (detector, reference set). Scores depend only on the image (and
    perturbation) and the fixed reference set, so they are shared by every condition and seed."""

    def __init__(self, path: Path):
        self.path = path
        self.d: dict[str, float] = json.loads(path.read_text()) if path.is_file() else {}

    def save(self) -> None:
        """Merge with whatever other processes saved meanwhile (scores are deterministic, so a key computed
        twice has the same value), then write atomically."""
        with locked(self.path):
            if self.path.is_file():
                self.d = json.loads(self.path.read_text()) | self.d
            atomic_write_text(self.path, json.dumps(self.d))


def live_score_fn(detector, cache, lookup: dict[str, tuple[int, str]], reference: pd.DataFrame):
    """score_fn(keys) for detectors that work on pixel arrays (hash baseline, CleanVision, ...)."""
    from .train import load_image

    refs = [load_image(cache, int(r), "") for r in reference["cache_row"]]

    def fn(keys):
        arrs = [load_image(cache, *lookup[k]) for k in keys]
        return detector.score(arrs, refs)

    return fn


def lookup_for(frames: list[pd.DataFrame], image_col: str) -> dict[str, tuple[int, str]]:
    out = {}
    for f in frames:
        pert = f["perturb"].fillna("") if "perturb" in f else pd.Series("", index=f.index)
        for img, row, p in zip(f[image_col], f["cache_row"], pert):
            out[row_key(img, p)] = (int(row), p)
    return out


MIN_POS = 50  # eligible label: >= 50 positives and negatives on T (prereg v0.7 section 6)
SUB_MIN_POS = 20  # a label enters a subgroup's macro AUROC only with >= 20 positives and negatives there


def _nanmean(v) -> float:
    v = np.asarray(v, float)
    return float(np.nanmean(v)) if np.isfinite(v).any() else float("nan")


def targets(frame: pd.DataFrame, dataset: str) -> np.ndarray:
    cfg = DATASETS[dataset]
    return frame[cfg["labels"]].to_numpy() if cfg["multilabel"] else one_hot(frame["label"].to_numpy(), cfg["n_out"])


def label_names(dataset: str) -> list[str]:
    cfg = DATASETS[dataset]
    return list(cfg["labels"]) if cfg["multilabel"] else list(HAM_DX)


def evaluate(test: pd.DataFrame, probs: np.ndarray, dataset: str, n_boot: int = 2000, seed: int = 0) -> dict:
    """Per-run evaluation on T (prereg v0.7 section 6). Point estimates for everything, plus the run-level
    group-bootstrap interval of the primary metric. All other intervals (subgroups, calibration, paired and
    hierarchical intervals across seeds) are computed by analysis/analyze.py from the saved probabilities,
    with the full 2,000 resamples."""
    Y = targets(test, dataset)
    names = label_names(dataset)
    cols = eligible_labels(Y, MIN_POS)
    if not cols:
        raise ValueError(f"no label has {MIN_POS} positives on T")
    g = test["group_id"].to_numpy()
    prim = lambda yy, pp: macro_auroc_fixed(yy, pp, cols)  # noqa: E731
    slopes = [calibration_slope_intercept(Y[:, j], probs[:, j]) for j in cols]
    out = {"n_images": int(len(test)), "n_groups": int(test["group_id"].nunique()),
           "eligible_labels": [names[j] for j in cols],
           "macro_auroc": group_bootstrap(prim, g, Y, probs, n=n_boot, seed=seed),
           "macro_auroc_all_labels": macro_auroc(Y, probs)[0], "labels_defined": macro_auroc(Y, probs)[1],
           "ece_mean": float(np.mean([ece(Y[:, j], probs[:, j]) for j in cols])),
           "brier_mean": float(np.mean([brier(Y[:, j], probs[:, j]) for j in cols])),
           "cal_slope_mean": _nanmean([s_[0] for s_ in slopes]),
           "cal_intercept_mean": _nanmean([s_[1] for s_ in slopes]),
           "per_label": {names[j]: {"auroc": auroc(Y[:, j], probs[:, j]), "n_positive": int(Y[:, j].sum()),
                                    "eligible": j in cols} for j in range(Y.shape[1])}}
    subs = {}
    for col in DATASETS[dataset]["subgroups"]:
        if col not in test:
            continue
        for val, idx in test.groupby(col).indices.items():
            Ys = Y[idx]
            sc = [j for j in cols if Ys[:, j].sum() >= SUB_MIN_POS and (1 - Ys[:, j]).sum() >= SUB_MIN_POS]
            subs[f"{col}={val}"] = {
                "n_images": int(len(idx)), "n_groups": int(len(np.unique(g[idx]))),
                "labels_used": [names[j] for j in sc],
                "positives_per_label": {names[j]: int(Ys[:, j].sum()) for j in cols},
                "unreliable": len(sc) < max(1, len(cols) // 2),
                "macro_auroc": macro_auroc_fixed(Ys, probs[idx], sc) if sc else float("nan")}
    out["subgroups"] = subs
    return out


def _nan_macro_auroc(Y: np.ndarray, S: np.ndarray, min_pos: int = 1) -> float:
    vals = []
    for j in range(Y.shape[1]):
        m = ~np.isnan(Y[:, j])
        y = Y[m, j]
        if y.sum() >= min_pos and (1 - y).sum() >= 1:
            vals.append(auroc(y, S[m, j]))
    return float(np.mean(vals)) if vals else float("nan")


def evaluate_external(frame: pd.DataFrame, probs: np.ndarray, dataset: str, n_boot: int = 2000,
                      seed: int = 0) -> dict:
    """External-set evaluation (inference only; prereg v0.6 section 4). Patient-level bootstrap.
    nih -> CheXpert: the seven shared findings; uncertain labels ignored (U-Ignore), with U-Zeros and U-Ones
    reported as sensitivity analyses. ham -> PAD-UFES-20: one-vs-rest AUROC on the five mapped HAM classes;
    SCC excluded (primary) or mapped to akiec (sensitivity)."""
    g = frame["group_id"].to_numpy()
    out = {"n_images": int(len(frame)), "n_groups": int(frame["group_id"].nunique())}
    if DATASETS[dataset]["multilabel"]:
        labs = list(CHEXPERT_TO_NIH.values())
        cols = [NIH_LABELS.index(lab) for lab in labs]
        S = probs[:, cols]
        Y = frame[labs].to_numpy(dtype=float)
        unc = frame[[f"{lab}__uncertain" for lab in labs]].to_numpy(dtype=bool)
        variants = {"u_ignore": Y, "u_zeros": np.where(unc, 0.0, Y), "u_ones": np.where(unc, 1.0, Y)}
        for name, YY in variants.items():
            out[name] = {"macro_auroc": group_bootstrap(_nan_macro_auroc, g, YY, S, n=n_boot, seed=seed)}
        Yp = variants["u_ignore"]
        out["per_label"] = {lab: {"auroc": _nan_macro_auroc(Yp[:, [j]], S[:, [j]]),
                                  "n_positive": int(np.nansum(Yp[:, j])), "n_labelled": int((~np.isnan(Yp[:, j])).sum()),
                                  "unreliable": bool(np.nansum(Yp[:, j]) < 50)} for j, lab in enumerate(labs)}
    else:
        classes = [HAM_DX.index(dx) for dx in PAD_TO_HAM.values()]
        for name, col in (("primary", "label"), ("scc_as_akiec", "label_scc_as_akiec")):
            lab = frame[col].to_numpy()
            keep = lab >= 0
            Y = np.full((len(frame), len(classes)), np.nan)
            Y[keep] = (lab[keep, None] == np.array(classes)[None, :]).astype(float)
            S = probs[:, classes]
            out[name] = {"macro_auroc": group_bootstrap(_nan_macro_auroc, g, Y, S, n=n_boot, seed=seed),
                         "n_images_used": int(keep.sum()),
                         "per_class": {HAM_DX[c]: {"auroc": _nan_macro_auroc(Y[:, [k]], S[:, [k]]),
                                                   "n_positive": int(np.nansum(Y[:, k])),
                                                   "unreliable": bool(np.nansum(Y[:, k]) < 50)}
                                       for k, c in enumerate(classes)}}
    return out


def run_condition(cond: Condition, df: pd.DataFrame, cache, work: Path, run_log_dir: Path, recipe,
                  score_fns: dict | None = None, thresholds: dict | None = None,
                  score_stores: dict | None = None, n_boot: int = 2000,
                  manifest_hash: str = "", repo: str | Path = ".", require_clean: bool = True,
                  reuse: bool = True, note: str = "", log=print, external: tuple | None = None,
                  stage: str = "grid", n_remove: int | None = None) -> dict:
    """Build, train, evaluate and log one condition. score_fns/thresholds map detector name -> callable/float.
    external: (name, frame, cache) of the external evaluation set, predicted with the same checkpoint."""
    from .runlog import Run
    from .train import train_and_predict

    cfg = DATASETS[cond.dataset]
    image_col = cfg["image_col"]
    parts, split_hash = get_split(df, cond.dataset, work)
    train, val, T, P = parts["train"], parts["val"], parts["test_T"], parts["test_P"]
    sf = (score_fns or {}).get(cond.detector)
    thr = (thresholds or {}).get(cond.detector)
    store = (score_stores or {}).get(cond.detector)
    train_set, rec = build_condition(cond, train, T, P, image_col, score_fn=sf, threshold=thr,
                                     score_cache=store.d if store is not None else None, n_remove=n_remove,
                                     donor=pd.concat([parts["calib_T"], parts["calib_P"]], ignore_index=True))
    cleaning = {k: rec.pop(k) for k in ("flagged_keys", "leak_groups", "retained_leak_groups")}
    rec["n_leak_groups"], rec["n_retained_leak_groups"] = len(cleaning["leak_groups"]), len(cleaning["retained_leak_groups"])
    if store is not None:
        store.save()
    from .runlog import config_hash
    reuse_key = hashlib.sha256((stage + "|" + rec["training_set_hash"] + config_hash(recipe.as_dict()) + str(n_boot)
                                + split_hash + (external[0] + frame_sha(external[1], ["image_id", "group_id"])
                                                if external else "")).encode()).hexdigest()
    reuse_path = run_log_dir / "reuse_index.csv"
    prior = None
    if reuse and reuse_path.is_file():
        idx = pd.read_csv(reuse_path)
        hit = idx[idx["reuse_key"] == reuse_key]
        prior = hit.iloc[0].to_dict() if len(hit) else None
    config = {"condition": cond.__dict__, "stage": stage, "recipe": recipe.as_dict(), "split_seed": SPLIT_SEED, "n_boot": n_boot,
              "threshold": thr, "training_set_hash": rec["training_set_hash"], "reuse_key": reuse_key,
              "note": note}
    with Run(run_log_dir, cond.dataset, config, cond.seed, f"{recipe.arch} (torchvision ImageNet DEFAULT)",
             manifest_hash, split_hash, repo=repo, require_clean=require_clean) as run:
        run.row["notes"] = note
        atomic_write_text(run.dir / "cleaning.json", json.dumps(cleaning))
        if prior is not None:
            run.row["notes"] = (note + "; " if note else "") + f"reused training set of {prior['run_id']} (identical training_set_hash)"
            metrics = json.loads(Path(prior["metrics_path"]).read_text()) | {"condition_record": rec,
                                                                            "reused_from": prior["run_id"]}
        else:
            extra = {external[0]: (external[1], external[2])} if external else None
            out = train_and_predict(recipe, cond.seed, train_set, val, T, cache, cfg["labels"],
                                    run.dir / "best.pt", log=log, extra=extra)
            np.save(run.dir / "test_probs.npy", out["test_probs"])
            metrics = {"condition_record": rec, "best_epoch": out["best_epoch"],
                       "best_val_macro_auroc": out["best_val_macro_auroc"], "history": out["history"],
                       "test": evaluate(T, out["test_probs"], cond.dataset, n_boot=n_boot),
                       "test_probs_path": str(run.dir / "test_probs.npy"),
                       "test_T_hash": frame_sha(T, [image_col, "group_id"])}
            if external:
                name, ext_frame, _ = external
                np.save(run.dir / f"{name}_probs.npy", out["extra_probs"][name])
                metrics["external"] = {name: evaluate_external(ext_frame, out["extra_probs"][name], cond.dataset,
                                                               n_boot=n_boot),
                                       "frame_hash": frame_sha(ext_frame, ["image_id", "group_id"])}
            (run.dir / "best.pt").unlink(missing_ok=True)  # checkpoints are not kept; predictions are
        run.write_metrics(metrics)
    if prior is None:
        new = pd.DataFrame([{"reuse_key": reuse_key, "training_set_hash": rec["training_set_hash"], "run_id": run.run_id,
                             "metrics_path": str(run.metrics_path)}])
        with locked(reuse_path):
            new.to_csv(reuse_path, mode="a", header=not reuse_path.is_file(), index=False)
    return {"run_id": run.run_id, "metrics": metrics}


def calibrate_detector(name: str, df: pd.DataFrame, dataset: str, work: Path, score_fn_calib,
                       min_precision: float = 0.9) -> dict:
    """Threshold from the calibration split only (prereg 5.3); saved once per detector and dataset."""
    path = work / "thresholds" / f"{name}.json"
    if path.is_file():
        return json.loads(path.read_text())
    parts, _ = get_split(df, dataset, work)
    res = calibrate(parts["train"], parts["calib_T"], parts["calib_P"], DATASETS[dataset]["image_col"],
                    score_fn_calib, seed=SPLIT_SEED, min_precision=min_precision)
    atomic_write_text(path, json.dumps(res | {"detector": name}, indent=2))
    return res
