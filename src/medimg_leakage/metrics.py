"""Evaluation metrics (prereg v0.5 section 6; evaluation protocol sections 5-6).

- AUROC via the Mann-Whitney statistic with mid-ranks for ties (no external dependency).
- Macro AUROC: mean over labels (NIH, multi-label) or one-vs-rest classes (HAM10000); a label with no
  positives or no negatives in a sample is skipped for that sample and the count is reported.
- Calibration: ECE with 15 equal-width bins, Brier score.
- Uncertainty: group-level (patient / lesion) bootstrap, 2,000 resamples, 95% percentile intervals; the
  paired version resamples the same groups for both models so the difference has its own interval.
"""
from __future__ import annotations

import numpy as np


def _rankdata(x: np.ndarray) -> np.ndarray:
    """Mid-ranks (1-based), vectorised: equal values share the mean of their positions."""
    _, inv, counts = np.unique(x, return_inverse=True, return_counts=True)
    upper = np.cumsum(counts)
    return ((upper - counts + 1 + upper) / 2.0)[inv]


def auroc(y: np.ndarray, s: np.ndarray) -> float:
    y, s = np.asarray(y).astype(bool), np.asarray(s, float)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = _rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def macro_auroc(Y: np.ndarray, S: np.ndarray) -> tuple[float, int]:
    """Y, S: (n, k) binary targets and scores. Returns (mean AUROC over defined labels, n labels used)."""
    vals = [auroc(Y[:, j], S[:, j]) for j in range(Y.shape[1])]
    vals = [v for v in vals if not np.isnan(v)]
    return (float(np.mean(vals)) if vals else float("nan")), len(vals)


def one_hot(labels: np.ndarray, k: int) -> np.ndarray:
    out = np.zeros((len(labels), k))
    out[np.arange(len(labels)), labels] = 1
    return out


def ece(y: np.ndarray, p: np.ndarray, bins: int = 15) -> float:
    """Expected calibration error for binary targets y and probabilities p (equal-width bins)."""
    y, p = np.asarray(y, float).ravel(), np.asarray(p, float).ravel()
    idx = np.minimum((p * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.sum() * abs(y[m].mean() - p[m].mean())
    return float(total / len(y))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def _group_index(groups: np.ndarray) -> list[np.ndarray]:
    _, inv = np.unique(groups, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    bounds = np.r_[0, np.cumsum(np.bincount(inv))]
    return [order[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]


def group_bootstrap(metric, groups: np.ndarray, *arrays, n: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    """metric(*arrays_subset) -> float. Resamples groups with replacement; returns point, CI and n used."""
    rows = _group_index(groups)
    rng = np.random.default_rng(seed)
    point = metric(*arrays)
    vals = []
    for _ in range(n):
        pick = rng.integers(0, len(rows), len(rows))
        idx = np.concatenate([rows[i] for i in pick])
        v = metric(*(a[idx] for a in arrays))
        if not np.isnan(v):
            vals.append(v)
    lo, hi = (np.quantile(vals, [alpha / 2, 1 - alpha / 2]) if vals else (np.nan, np.nan))
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "resamples": len(vals), "seed": seed}


def paired_group_bootstrap(metric, groups: np.ndarray, y: np.ndarray, s_a: np.ndarray, s_b: np.ndarray,
                           n: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    """Difference metric(y, s_a) - metric(y, s_b) with the same resampled groups for both models."""
    return group_bootstrap(lambda yy, aa, bb: metric(yy, aa) - metric(yy, bb), groups, y, s_a, s_b,
                           n=n, seed=seed, alpha=alpha)


def eligible_labels(Y: np.ndarray, min_pos: int = 50) -> list[int]:
    """Labels with at least min_pos positives and min_pos negatives on the fixed test set T (prereg v0.7
    section 6). Fixed once per dataset from T's labels only (no model output), then used in every resample."""
    Y = np.asarray(Y)
    return [j for j in range(Y.shape[1]) if Y[:, j].sum() >= min_pos and (1 - Y[:, j]).sum() >= min_pos]


def macro_auroc_fixed(Y: np.ndarray, S: np.ndarray, cols: list[int]) -> float:
    """Macro AUROC over a FIXED label set; NaN if any label is undefined in this (re)sample, so a bootstrap
    never averages over a changing label set (the dropped-resample count is reported)."""
    vals = [auroc(Y[:, j], S[:, j]) for j in cols]
    return float("nan") if any(np.isnan(v) for v in vals) else float(np.mean(vals))


def calibration_slope_intercept(y: np.ndarray, p: np.ndarray, iters: int = 50) -> tuple[float, float]:
    """Logistic recalibration y ~ a + b * logit(p) by Newton-Raphson. Returns (slope b, intercept a).
    Ideal: slope 1, intercept 0. Calibration-in-the-large (intercept with slope fixed at 1) is not used."""
    y = np.asarray(y, float).ravel()
    p = np.clip(np.asarray(p, float).ravel(), 1e-6, 1 - 1e-6)
    if y.min() == y.max():
        return float("nan"), float("nan")
    X = np.c_[np.ones_like(p), np.log(p / (1 - p))]
    w = np.zeros(2)
    for _ in range(iters):
        mu = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (y - mu)
        H = X.T @ (X * (mu * (1 - mu))[:, None]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(H, g)
        w += step
        if np.abs(step).max() < 1e-8:
            break
    return float(w[1]), float(w[0])
