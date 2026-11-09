"""One experimental condition, end to end, apart from model training (prereg v0.5 sections 5.2-5.4).

  leaky train set  = inject(reference train, T, P, type, rate, seed)
  scores           = detector score of every leaky-train row against T (cached by image and perturbation)
  cleaned set      = rows with score < threshold (threshold fixed on the calibration split only)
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
    neg = parts[0][parts[0]["is_leak"] == 0]
    q = pd.concat([neg, pos], ignore_index=True)
    scores = score_rows(q, image_col, score_fn_calib, {})
    res = choose_threshold(scores, q["is_leak"].to_numpy(), min_precision)
    res |= {"calib_rate": rate, "calib_types": [1, 2, 3], "calib_positives": int(len(pos)),
            "calib_negatives": int(len(neg)), "calib_ap": average_precision(scores, q["is_leak"].to_numpy())}
    return res


def build_condition(cond: Condition, train: pd.DataFrame, test_T: pd.DataFrame, test_P: pd.DataFrame,
                    image_col: str, score_fn=None, score_cache: dict | None = None,
                    threshold: float | None = None) -> tuple[pd.DataFrame, dict]:
    """Return (training frame for the classifier, record for the log)."""
    if cond.leak_type == 0:
        leaky = inject(train, test_T, test_P, 1, 0.0, cond.seed, image_col)
    else:
        leaky = inject(train, test_T, test_P, cond.leak_type, cond.rate, cond.seed, image_col)
    rec = {"condition": cond.key, "leaky_rows": int(len(leaky)), "injected": int(leaky["is_leak"].sum())}
    if cond.detector == "none":
        out = leaky
    else:
        if score_fn is None or threshold is None:
            raise ValueError("a cleaned condition needs a detector score function and a calibrated threshold")
        scores = score_rows(leaky, image_col, score_fn, score_cache if score_cache is not None else {})
        rec["detector"] = detector_metrics(scores, leaky["is_leak"].to_numpy(), threshold)
        out = leaky[scores < threshold]
    out = out.reset_index(drop=True)
    rec["train_rows"] = int(len(out))
    rec["residual_leaks"] = int(out["is_leak"].sum())
    rec["training_set_hash"] = training_set_hash(out, image_col, cond.seed)
    return out, rec
