"""Pilot-free power check for Paper 3 (prereg section 10). Uses NO numbers from any test-set evaluation.

Model for one cell (dataset x leak type x rate x detector), per seed s = 1..k:
    AUROC_cell,s = mu_ref + I + e_cell,s + t_cell        AUROC_ref,s = mu_ref + e_ref,s + t_ref
with I the true residual inflation, e ~ N(0, sigma_seed^2) training-seed noise (correlation rho between
the two conditions run with the same seed), and (t_cell - t_ref) ~ N(0, sigma_T^2) the part of the fixed-
test-set sampling error that does not cancel in a paired difference. The estimate is the mean over seeds of
the paired differences; the 95% interval is t(k-1) x sqrt(SE_seed^2 + sigma_T^2), exactly as in
analysis/analyze.py (v2, 11 Nov 2026: v1 applied t only to the seed part and 1.96 to the test-set part). Decision rules from prereg section 6 with delta = 0.01:
    "survives cleaning"  lower bound > delta;   "cleaning works"  upper bound < delta;   else inconclusive.
The sigma values are a grid of assumptions, not estimates.
"""
from __future__ import annotations

import argparse
import itertools
import json

import numpy as np
from scipy import stats


def simulate(I, sigma_seed, sigma_T, rho, k, delta=0.01, n=20000, rng=None):
    rng = rng or np.random.default_rng(0)
    cov = sigma_seed ** 2 * np.array([[1, rho], [rho, 1]])
    e = rng.multivariate_normal([0, 0], cov, size=(n, k))           # (n, k, 2)
    d = I + e[..., 0] - e[..., 1]                                     # per-seed paired differences
    est = d.mean(1) + rng.normal(0, sigma_T, n)
    se_seed = d.std(1, ddof=1) / np.sqrt(k)
    hw = stats.t.ppf(0.975, k - 1) * np.sqrt(se_seed ** 2 + sigma_T ** 2)
    lo, hi = est - hw, est + hw
    return {"p_survives": float((lo > delta).mean()), "p_works": float((hi < delta).mean()),
            "p_inconclusive": float(((lo <= delta) & (hi >= delta)).mean()),
            "p_excludes_zero": float((lo > 0).mean()), "median_halfwidth": float(np.median(hw)),
            "p_one_sided_0025": float((est / np.sqrt(se_seed ** 2 + sigma_T ** 2) > stats.t.ppf(0.975, k - 1)).mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/power_check.json")
    a = ap.parse_args()
    rng = np.random.default_rng(20261111)
    grid = {"I": [0.0, 0.005, 0.01, 0.015, 0.02, 0.03], "sigma_seed": [0.002, 0.004, 0.006, 0.008, 0.010],
            "sigma_T": [0.002, 0.004], "rho": [0.0, 0.5], "k": [5, 10]}
    rows = []
    for I, s, t, r, k in itertools.product(*grid.values()):
        rows.append({"I": I, "sigma_seed": s, "sigma_T": t, "rho": r, "k": k} | simulate(I, s, t, r, k, rng=rng))
    with open(a.out, "w") as f:
        json.dump({"model": __doc__, "grid": grid, "rows": rows}, f, indent=1)
    print(json.dumps(rows[:2]))


if __name__ == "__main__":
    main()
