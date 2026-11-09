import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.condition import Condition, build_condition, calibrate, training_set_hash  # noqa: E402
from medimg_leakage.splits import reference_split  # noqa: E402

from test_splits_inject import synth  # noqa: E402


@pytest.fixture(scope="module")
def parts():
    df = synth(600)
    role = reference_split(df, seed=1, image_col="image_id")
    return {r: df[role == r] for r in role.unique()}


def fake_score_fn(T):
    """Scores 1.0 for exact copies, 0.8 for perturbed copies, 0.6 for same group as T, else noise < 0.5."""
    t_ids, t_groups = set(T["image_id"]), set(T["group_id"])
    rng = np.random.default_rng(0)

    def fn(keys):
        out = []
        for k in keys:
            img, _, pert = k.partition("|")
            grp = "G" + img.split("_")[1]
            if img in t_ids:
                out.append(0.8 if pert else 1.0)
            elif grp in t_groups:
                out.append(0.6)
            else:
                out.append(float(rng.uniform(0, 0.5)))
        return out
    return fn


def test_reference_and_rate0_uncleaned_share_hash(parts):
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    a, _ = build_condition(Condition("x", 0, 0.0, "none", 0), tr, T, P, "image_id")
    b, _ = build_condition(Condition("x", 3, 0.0, "none", 0), tr, T, P, "image_id")
    assert training_set_hash(a, "image_id", 0) == training_set_hash(b, "image_id", 0)


def test_cleaning_with_oracle_threshold_removes_all_leaks(parts):
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    for t in (1, 2, 3):
        out, rec = build_condition(Condition("x", t, 0.10, "fake", 0), tr, T, P, "image_id",
                                   score_fn=fake_score_fn(T), threshold=0.55)
        assert rec["residual_leaks"] == 0 and rec["detector"]["recall"] == 1.0
        assert rec["detector"]["clean_removed"] == 0


def test_weak_threshold_leaves_type3_residual(parts):
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    _, rec = build_condition(Condition("x", 3, 0.10, "fake", 0), tr, T, P, "image_id",
                             score_fn=fake_score_fn(T), threshold=0.7)
    assert rec["residual_leaks"] == rec["injected"] > 0


def test_cleaned_condition_requires_threshold(parts):
    tr, T, P = parts["train"], parts["test_T"], parts["test_P"]
    with pytest.raises(ValueError):
        build_condition(Condition("x", 1, 0.05, "fake", 0), tr, T, P, "image_id", score_fn=lambda k: [0] * len(k))


def test_calibration_uses_calib_split_and_finds_threshold(parts):
    tr, cT, cP = parts["train"], parts["calib_T"], parts["calib_P"]
    res = calibrate(tr, cT, cP, "image_id", fake_score_fn(cT), seed=0)
    assert not res["flag"] and res["recall"] == 1.0 and 0.5 <= res["threshold"] <= 0.6
