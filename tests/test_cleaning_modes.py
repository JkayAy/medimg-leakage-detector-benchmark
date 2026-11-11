"""Cleaning modes of prereg v0.7: budget (operating curve), random budget, random-removal size control."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from medimg_leakage.condition import Condition, build_condition, cleaning_mode  # noqa: E402


@pytest.fixture()
def frames():
    rng = np.random.default_rng(0)
    train = pd.DataFrame({"image_id": [f"tr{i}" for i in range(200)], "group_id": [f"g{i}" for i in range(200)]})
    T = pd.DataFrame({"image_id": [f"t{i}" for i in range(100)], "group_id": [f"h{i // 2}" for i in range(100)]})
    P = pd.DataFrame({"image_id": [f"p{i}" for i in range(50)], "group_id": [f"h{i}" for i in range(50)]})
    for f in (train, T, P):
        f["label"] = rng.integers(0, 2, len(f))
    return train, T, P


def oracle(keys):  # leaks (pool images) score 1, the rest 0: ties everywhere
    return [1.0 if k.startswith("p") else 0.0 for k in keys]


def test_parse_modes():
    assert cleaning_mode("selfclean") == ("calibrated", "selfclean", None)
    assert cleaning_mode("fastdup@default") == ("default", "fastdup", None)
    assert cleaning_mode("linker@budget2") == ("budget", "linker", 2.0)
    assert cleaning_mode("random@budget0.5") == ("budget", "random", 0.5)
    assert cleaning_mode("random_removal@hash_baseline") == ("random_removal", "hash_baseline", None)


@pytest.mark.parametrize("m", [0.5, 1.0, 2.0])
def test_budget_removes_exact_count_and_oracle_is_perfect_at_1k(frames, m):
    train, T, P = frames
    out, rec = build_condition(Condition("x", 3, 0.25, f"oracle@budget{m}", 0), train, T, P, "image_id",
                               score_fn=oracle)
    k = rec["injected"]
    n = int(m * k + 0.5)  # round half up
    assert rec["budget"]["n_remove"] == n and len(out) == len(train) - n
    assert rec["detector"]["recall"] == pytest.approx(min(n, k) / k)
    assert rec["residual_leaks"] == k - min(n, k)


def test_budget_ties_broken_reproducibly(frames):
    train, T, P = frames
    a = build_condition(Condition("x", 3, 0.25, "flat@budget1", 3), train, T, P, "image_id",
                        score_fn=lambda ks: [0.0] * len(ks))[1]
    b = build_condition(Condition("x", 3, 0.25, "flat@budget1", 3), train, T, P, "image_id",
                        score_fn=lambda ks: [0.0] * len(ks))[1]
    assert a["flagged_keys"] == b["flagged_keys"] and a["budget"]["ties_at_cut"] == len(train)


def test_random_budget_and_random_removal(frames):
    train, T, P = frames
    out, rec = build_condition(Condition("x", 3, 0.10, "random@budget1", 1), train, T, P, "image_id")
    assert len(out) == len(train) - rec["injected"]
    ref, rr = build_condition(Condition("x", 3, 0.10, "random_removal@hash_baseline", 1), train, T, P, "image_id",
                              n_remove=7)
    assert len(ref) == len(train) - 7 and rr["injected"] == 0 and rr["residual_leaks"] == 0
    zero, z = build_condition(Condition("x", 3, 0.10, "random_removal@hash_baseline", 1), train, T, P, "image_id",
                              n_remove=0)
    base, b = build_condition(Condition("x", 0, 0.0, "none", 1), train, T, P, "image_id")
    assert z["training_set_hash"] == b["training_set_hash"]  # f = 0 reuses the reference run


def test_exposure_recorded(frames):
    train, T, P = frames
    _, rec = build_condition(Condition("x", 3, 0.10, "none", 0), train, T, P, "image_id")
    assert rec["exposure_fraction"] == len(rec["leak_groups"]) / T["group_id"].nunique()
    assert rec["retained_leak_groups"] == rec["leak_groups"]


def test_donor_control_matches_type3_count_and_replaced_rows(frames):
    from medimg_leakage.inject import inject, replaced_rows
    train, T, P = frames
    donor = pd.DataFrame({"image_id": [f"c{i}" for i in range(80)], "group_id": [f"cg{i // 2}" for i in range(80)],
                          "label": 0})
    t3 = inject(train, T, P, 3, 0.25, 2, "image_id")
    d4 = inject(train, T, P, 4, 0.25, 2, "image_id", donor=donor)
    assert len(d4) == len(train) and int(d4["is_leak"].sum()) == 0
    assert int((d4["leak_type"] == 4).sum()) == int(t3["is_leak"].sum())
    assert replaced_rows(train, d4[d4["leak_type"] != 4], "image_id") == replaced_rows(train, t3, "image_id")
    out, rec = build_condition(Condition("x", 4, 0.25, "none", 2), train, T, P, "image_id", donor=donor)
    assert rec["donor_rows"] == int(t3["is_leak"].sum()) and rec["exposure_fraction"] == 0
    with pytest.raises(ValueError):
        inject(train, T, P, 4, 0.25, 2, "image_id", donor=T)  # donor must not share groups with T
