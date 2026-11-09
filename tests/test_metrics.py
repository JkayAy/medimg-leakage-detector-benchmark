import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.metrics import (auroc, brier, ece, group_bootstrap, macro_auroc,  # noqa: E402
                                    paired_group_bootstrap)


def bruteforce_auroc(y, s):
    pos, neg = s[y == 1], s[y == 0]
    return np.mean([(p > q) + 0.5 * (p == q) for p in pos for q in neg])


def test_auroc_matches_bruteforce_with_ties():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 200)
    s = np.round(rng.random(200) + 0.3 * y, 1)  # coarse rounding creates ties
    assert auroc(y, s) == pytest.approx(bruteforce_auroc(y, s))


def test_auroc_edge_cases():
    assert auroc(np.array([1, 1]), np.array([0.2, 0.3])) != auroc(np.array([1, 1]), np.array([0.2, 0.3]))  # nan
    assert auroc(np.array([0, 1]), np.array([0.1, 0.9])) == 1.0


def test_macro_auroc_skips_undefined_labels():
    Y = np.array([[0, 1], [1, 1], [0, 1]])
    S = np.array([[0.1, 0.5], [0.9, 0.6], [0.2, 0.7]])
    v, used = macro_auroc(Y, S)
    assert used == 1 and v == 1.0


def test_ece_and_brier():
    y = np.array([0, 1, 0, 1])
    assert ece(y, np.array([0.0, 1.0, 0.0, 1.0])) == 0.0
    assert brier(y, np.full(4, 0.5)) == 0.25


def test_group_bootstrap_ci_contains_point_and_respects_groups():
    rng = np.random.default_rng(1)
    g = np.repeat(np.arange(100), 3)
    y = rng.integers(0, 2, 300)
    s = rng.random(300) + 0.5 * y
    r = group_bootstrap(auroc, g, y, s, n=200, seed=0)
    assert r["lo"] <= r["point"] <= r["hi"] and r["resamples"] == 200


def test_paired_bootstrap_zero_for_identical_models():
    rng = np.random.default_rng(2)
    g = np.arange(80)
    y = rng.integers(0, 2, 80)
    s = rng.random(80)
    r = paired_group_bootstrap(auroc, g, y, s, s, n=100)
    assert r["point"] == 0 and r["lo"] == 0 and r["hi"] == 0
