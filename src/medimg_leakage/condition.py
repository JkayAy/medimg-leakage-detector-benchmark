"""One experimental condition, end to end, apart from model training (prereg v0.7 sections 5.2-5.4).

  leaky train set  = inject(reference train, T, P, type, rate, seed)   (replacement design, constant size)
  scores           = detector score of every leaky-train row against T (cached by image and perturbation)
  cleaned set      = depends on the detector label (cleaning mode):
      "<det>"                 calibrated threshold: rows with score < threshold (fixed on the calibration split)
      "<det>@default"         the tool's documented default threshold (sensitivity analysis)
      "<det>@budget<m>"       operating-curve arm: remove the top round(m * k) rows by score, k = rows injected;
                              ties broken by a seeded random order
      "random@budget<m>"      chance line of the operating curve: remove round(m * k) rows at random
      "random_removal@<det>"  size control: the REFERENCE set (no leakage) minus n random rows, n = rows the
                              detector <det> flagged in the matched leaky condition (same type, rate, seed)
  detector metrics = precision, recall, AP of the flags against the injected ground truth

The training-set hash identifies byte-identical cleaned sets so a run can be reused, not repeated
(prereg 5.4). It covers the image IDs, their perturbation specs and the classifier seed.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .inject import inject
from .thresholds import average_precision, choose_threshold


@dataclass(frozen=True)
class Condition:
    dataset: str
    leak_type: int        # 0 for the reference condition
    rate: float
    detector: str         # "none" (uncleaned or reference) or a detector name
    seed: int

    @property
    def key(self) -> str:
        return f"{self.dataset}|t{self.leak_type}|r{self.rate:g}|{self.detector}|s{self.seed}"


def row_key(image_id: str, perturb: str) -> str:
    return f"{image_id}|{perturb}" if perturb else image_id


def training_set_hash(frame: pd.DataFrame, image_col: str, seed: int) -> str:
    keys = sorted(row_key(i, p) for i, p in zip(frame[image_col], frame["perturb"].fillna("")))
    h = hashlib.sha256(f"seed={seed}\n".encode())
    for k in keys:
        h.update(k.encode() + b"\n")
    return h.hexdigest()


def detector_metrics(scores: np.ndarray, is_leak: np.ndarray, threshold: float) -> dict:
    flag = scores >= threshold
    tp = int((flag & (is_leak == 1)).sum())
    fp = int((flag & (is_leak == 0)).sum())
    pos = int(is_leak.sum())
    return {"threshold": float(threshold), "flagged": int(flag.sum()), "true_leaks_removed": tp,
            "clean_removed": fp, "leaks_total": pos,
            "precision": tp / (tp + fp) if tp + fp else float("nan"),
            "recall": tp / pos if pos else float("nan"),
            "ap": average_precision(scores, is_leak) if pos else float("nan")}


def score_rows(frame: pd.DataFrame, image_col: str, score_fn, cache: dict) -> np.ndarray:
    """score_fn(list_of_row_keys) -> scores against T. `cache` maps row key -> score and is filled in."""
    keys = [row_key(i, p) for i, p in zip(frame[image_col], frame["perturb"].fillna(""))]
    todo = sorted({k for k in keys if k not in cache})
    if todo:
        for k, s in zip(todo, score_fn(todo)):
            cache[k] = float(s)
    return np.array([cache[k] for k in keys])


def calibrate(train: pd.DataFrame, calib_T: pd.DataFrame, calib_P: pd.DataFrame, image_col: str,
              score_fn_calib, seed: int, rate: float = 0.10, min_precision: float = 0.9) -> dict:
    """Threshold for one detector on one dataset, from the calibration split only.

    Queries are the reference training rows (negatives) plus injected copies of all three leakage types
    from the calibration groups (positives), scored against calib_T. One threshold per detector and
    dataset is then used for every condition. The rate and the type mixture are fixed here.
    """
    parts = [inject(train, calib_T, calib_P, t, rate, seed, image_col) for t in (1, 2, 3)]
    pos = pd.concat([p[p["is_leak"] == 1] for p in parts], ignore_index=True)
    neg = parts[0].iloc[:0]  # schema
    neg = pd.concat([neg, train.assign(is_leak=0, leak_type=0, leak_target_group="", leak_target_image="",
                                       perturb="")], ignore_index=True)  # every reference row is a negative
    q = pd.concat([neg, pos], ignore_index=True)
    scores = score_rows(q, image_col, score_fn_calib, {})
    res = choose_threshold(scores, q["is_leak"].to_numpy(), min_precision)
    res |= {"calib_rate": rate, "calib_types": [1, 2, 3], "calib_positives": int(len(pos)),
            "calib_negatives": int(len(neg)), "calib_ap": average_precision(scores, q["is_leak"].to_numpy())}
    return res


def cleaning_mode(detector: str) -> tuple[str, str, float | None]:
    """(mode, base detector, budget multiple) parsed from a detector label."""
    if detector == "none":
        return "none", "none", None
    if detector.startswith("random_removal@"):
        return "random_removal", detector.split("@", 1)[1], None
    if "@budget" in detector:
        base, m = detector.split("@budget")
        return "budget", base, float(m)
    if detector.endswith("@default"):
        return "default", detector[: -len("@default")], None
    return "calibrated", detector, None


def _rng(cond: Condition, salt: int) -> np.random.Generator:
    return np.random.default_rng([cond.seed, cond.leak_type, int(round(cond.rate * 1000)), salt])


def build_condition(cond: Condition, train: pd.DataFrame, test_T: pd.DataFrame, test_P: pd.DataFrame,
                    image_col: str, score_fn=None, score_cache: dict | None = None,
                    threshold: float | None = None, n_remove: int | None = None,
                    donor: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Return (training frame for the classifier, record for the log). n_remove is the matched detector's
    flagged count, needed only for random_removal@<det>."""
    mode, base, mult = cleaning_mode(cond.detector)
    if cond.leak_type == 0 or mode == "random_removal":
        leaky = inject(train, test_T, test_P, 1, 0.0, cond.seed, image_col)
    else:
        leaky = inject(train, test_T, test_P, cond.leak_type, cond.rate, cond.seed, image_col, donor=donor)
    if cond.leak_type == 4 and mode != "none":
        raise ValueError("the donor control is never cleaned")
    k = int(leaky["is_leak"].sum())
    inj = leaky[leaky["is_leak"] == 1]
    n_donor = int((leaky["leak_type"] == 4).sum()) if "leak_type" in leaky else 0
    rec = {"condition": cond.key, "mode": mode, "leaky_rows": int(len(leaky)), "injected": k, "donor_rows": n_donor,
           "realised_rate": max(k, n_donor) / len(test_T),
           "exposure_fraction": inj["group_id"].nunique() / max(test_T["group_id"].nunique(), 1),
           "leak_groups": sorted(inj["group_id"].astype(str).unique())}
    flag = np.zeros(len(leaky), bool)
    if mode == "none":
        pass
    elif mode == "random_removal":
        if n_remove is None:
            raise ValueError("random_removal needs the matched detector's flagged count")
        rec["matched_detector"], rec["matched_flagged"] = base, int(n_remove)
        rec["matched_capped"] = int(n_remove) > len(leaky)
        flag[_rng(cond, 11).choice(len(leaky), size=min(int(n_remove), len(leaky)), replace=False)] = True
    elif mode == "budget" and base == "random":
        n = int(mult * k + 0.5)
        flag[_rng(cond, 13).choice(len(leaky), size=min(n, len(leaky)), replace=False)] = True
        rec["budget"] = {"multiple_of_k": mult, "n_remove": n}
        rec["detector"] = detector_metrics(flag.astype(float), leaky["is_leak"].to_numpy(), 0.5)
        rec["detector"]["ap"] = float("nan")  # AP is undefined for a random ranking of binary flags
    else:
        if score_fn is None:
            raise ValueError("a cleaned condition needs a detector score function")
        scores = score_rows(leaky, image_col, score_fn, score_cache if score_cache is not None else {})
        if mode == "budget":
            n = min(int(mult * k + 0.5), len(leaky))
            tie = _rng(cond, 17).random(len(leaky))
            order = np.lexsort((tie, -scores))  # score descending, seeded random order within ties
            flag[order[:n]] = True
            thr = float(scores[order[n - 1]]) if n else float("inf")
            rec["budget"] = {"multiple_of_k": mult, "n_remove": n, "score_at_cut": thr,
                             "ties_at_cut": int((scores == thr).sum()) if n else 0}
            rec["detector"] = detector_metrics(scores, leaky["is_leak"].to_numpy(), thr) | {
                "flagged": n, "true_leaks_removed": int((flag & (leaky["is_leak"] == 1).to_numpy()).sum())}
            rec["detector"]["clean_removed"] = n - rec["detector"]["true_leaks_removed"]
            tp = rec["detector"]["true_leaks_removed"]
            rec["detector"]["precision"] = tp / n if n else float("nan")
            rec["detector"]["recall"] = tp / k if k else float("nan")
        else:
            if threshold is None:
                raise ValueError("a thresholded condition needs a calibrated or default threshold")
            flag = scores >= threshold
            rec["detector"] = detector_metrics(scores, leaky["is_leak"].to_numpy(), threshold)
    keys = [row_key(i, p) for i, p in zip(leaky[image_col], leaky["perturb"].fillna(""))]
    rec["flagged_keys"] = sorted(k_ for k_, f in zip(keys, flag) if f)
    out = leaky[~flag].reset_index(drop=True)
    rec["train_rows"] = int(len(out))
    rec["residual_leaks"] = int(out["is_leak"].sum())
    rec["retained_leak_groups"] = sorted(out.loc[out["is_leak"] == 1, "group_id"].astype(str).unique())
    rec["training_set_hash"] = training_set_hash(out, image_col, cond.seed)
    return out, rec
