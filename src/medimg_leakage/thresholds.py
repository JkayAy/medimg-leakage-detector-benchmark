"""Detector threshold rule (prereg v0.5 section 5.3), fixed before any experiment.

Chosen on the calibration split only: the threshold with the highest recall on ground-truth leakage
subject to precision >= min_precision. If no threshold reaches it, the highest-precision threshold is
used and the result is flagged. Flagging, not silent fallback, is required by the pre-registration.
"""
from __future__ import annotations

import numpy as np


def pr_at(scores: np.ndarray, is_leak: np.ndarray, thr: float) -> tuple[float, float, int]:
    flag = scores >= thr
    tp = int((flag & (is_leak == 1)).sum())
    fp = int((flag & (is_leak == 0)).sum())
    pos = int((is_leak == 1).sum())
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / pos if pos else float("nan")
    return prec, rec, int(flag.sum())


def _curve(scores: np.ndarray, is_leak: np.ndarray):
    """Precision, recall and flagged count at every unique score used as a cut (score >= t)."""
    order = np.argsort(-scores, kind="stable")
    s, y = scores[order], is_leak[order]
    tp, fp = np.cumsum(y == 1), np.cumsum(y == 0)
    last = np.r_[np.nonzero(np.diff(s))[0], len(s) - 1]  # last index of each tie block
    t, tp, fp = s[last], tp[last], fp[last]
    prec = tp / (tp + fp)
    rec = tp / max(int(is_leak.sum()), 1)
    return t, prec, rec, (tp + fp).astype(int)


def choose_threshold(scores: np.ndarray, is_leak: np.ndarray, min_precision: float = 0.9) -> dict:
    scores, is_leak = np.asarray(scores, float), np.asarray(is_leak, int)
    if is_leak.sum() == 0:
        raise ValueError("calibration split has no injected leakage; threshold is undefined")
    t, prec, rec, n = _curve(scores, is_leak)
    ok = np.nonzero(prec >= min_precision)[0]
    if len(ok):
        i = ok[np.argmax(rec[ok])]  # recall is non-decreasing as t falls, so this is the lowest valid cut
        return {"threshold": float(t[i]), "precision": float(prec[i]), "recall": float(rec[i]),
                "flagged": int(n[i]), "rule": f"max recall s.t. precision >= {min_precision}", "flag": False}
    i = int(np.lexsort((-rec, -prec))[0])  # highest precision, then highest recall
    return {"threshold": float(t[i]), "precision": float(prec[i]), "recall": float(rec[i]), "flagged": int(n[i]),
            "rule": "highest precision (target precision not reachable)", "flag": True}


def average_precision(scores: np.ndarray, is_leak: np.ndarray) -> float:
    """Step-wise AP (no interpolation), ties broken conservatively by sorting negatives first."""
    scores, is_leak = np.asarray(scores, float), np.asarray(is_leak, int)
    order = np.lexsort((is_leak, -scores))  # by score desc, negatives before positives on ties
    y = is_leak[order]
    if y.sum() == 0:
        return float("nan")
    tp = np.cumsum(y)
    prec = tp / np.arange(1, len(y) + 1)
    return float((prec * y).sum() / y.sum())
