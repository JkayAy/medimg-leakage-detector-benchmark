"""Tests for the reference split and leakage injection, on synthetic metadata only (no patient data)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.inject import (RATES, apply_perturbation, check_injection, inject, replaced_rows,  # noqa: E402
                                   n_inject)
from medimg_leakage.splits import ROLES, check_split, reference_split  # noqa: E402


def synth(n_groups=400, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_groups):
        for j in range(int(rng.integers(1, 7))):
            rows.append({"image_id": f"img_{g:04d}_{j}", "group_id": f"G{g:04d}", "label": int(rng.integers(0, 2))})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def parts():
    df = synth()
    role = reference_split(df, seed=7, image_col="image_id")
    check_split(df, role)
    return df, role, df[role == "train"], df[role == "test_T"], df[role == "test_P"]


def test_split_roles_and_no_group_crossing(parts):
    df, role, *_ = parts
    counts = check_split(df, role)
    assert set(role.unique()) <= set(ROLES)
    assert sum(counts[r] for r in ROLES) == len(df)


def test_split_deterministic_and_order_independent(parts):
    df, role, *_ = parts
    shuffled = df.sample(frac=1, random_state=3)
    role2 = reference_split(shuffled, seed=7, image_col="image_id")
    assert (role2.loc[df.index] == role).all()


def test_split_changes_with_seed(parts):
    df, role, *_ = parts
    assert not (reference_split(df, seed=8, image_col="image_id") == role).all()


def test_single_image_groups_go_to_T(parts):
    df, role, *_ = parts
    sizes = df.groupby("group_id").size()
    singles = df["group_id"].map(sizes) == 1
    assert not (role[singles] == "test_P").any()


@pytest.mark.parametrize("t", [1, 2, 3])
@pytest.mark.parametrize("rate", RATES)
def test_injection_invariants(parts, t, rate):
    _, _, train, T, P = parts
    leaky = inject(train, T, P, t, rate, seed=1, image_col="image_id")
    info = check_injection(leaky, train, T, rate, t, "image_id", test_P=P)
    want = min(n_inject(rate, len(T)), len(P)) if t == 3 else n_inject(rate, len(T))
    assert info["injected"] == want
    assert len(leaky) == len(train)  # replacement design: size constant across rates
    assert len(replaced_rows(train, leaky, "image_id")) == want


@pytest.mark.parametrize("t", [1, 2, 3])
def test_rates_are_nested(parts, t):
    _, _, train, T, P = parts
    sets = []
    for rate in RATES[1:]:
        if t == 3 and n_inject(rate, len(T)) > len(P):
            break
        inj = inject(train, T, P, t, rate, seed=4, image_col="image_id")
        sets.append(list(inj.loc[inj.is_leak == 1, "image_id"]))
    for a, b in zip(sets, sets[1:]):
        assert b[: len(a)] == a


def test_type2_perturbation_logged_and_stable(parts):
    _, _, train, T, P = parts
    a = inject(train, T, P, 2, 0.05, seed=2, image_col="image_id")
    b = inject(train, T, P, 2, 0.10, seed=2, image_col="image_id")
    pa = list(a.loc[a.is_leak == 1, "perturb"])
    pb = list(b.loc[b.is_leak == 1, "perturb"])
    assert pa == pb[: len(pa)] and all(json.loads(s)["jpeg_quality"] >= 60 for s in pa)


def test_type3_capped_at_pool(parts):
    _, _, train, T, P = parts
    leaky = inject(train, T, P.iloc[:1], 3, 0.25, seed=0, image_col="image_id")
    assert int(leaky["is_leak"].sum()) == 1 and len(leaky) == len(train)


@pytest.mark.parametrize("t", [1, 3])
def test_replaced_rows_nested_across_rates(parts, t):
    _, _, train, T, P = parts
    prev = []
    for rate in RATES[1:]:
        r = replaced_rows(train, inject(train, T, P, t, rate, seed=3, image_col="image_id"), "image_id")
        assert set(prev) <= set(r)
        prev = r


def test_unregistered_rate_rejected(parts):
    _, _, train, T, P = parts
    with pytest.raises(ValueError):
        inject(train, T, P, 1, 0.07, seed=0, image_col="image_id")


@pytest.mark.parametrize("mode", ["L", "RGB"])
def test_apply_perturbation_keeps_size_and_mode_and_changes_pixels(mode):
    rng = np.random.default_rng(0)
    arr = rng.integers(0, 256, size=(64, 64) if mode == "L" else (64, 64, 3), dtype=np.uint8)
    img = Image.fromarray(arr, mode=mode)
    spec = {"jpeg_quality": 70, "resize_scale": 0.8, "crop_frac": 0.05, "brightness": 1.1, "contrast": 0.9}
    out = apply_perturbation(img, spec)
    assert out.size == img.size and out.mode == img.mode
    assert np.abs(np.asarray(out, dtype=int) - arr).mean() > 1


def test_apply_exclusions_moves_only_listed_training_images():
    from medimg_leakage.splits import apply_exclusions

    role = pd.Series(["train", "train", "test_T", "val"])
    ids = pd.Series(["a", "b", "c", "d"])
    out = apply_exclusions(role, ids, {"b"})
    assert list(out) == ["train", "train_excluded", "test_T", "val"]
    with pytest.raises(AssertionError):
        apply_exclusions(role, ids, {"c"})          # not a training image
    with pytest.raises(AssertionError):
        apply_exclusions(role, ids, {"zz"})         # not in the index


def test_check_split_accepts_excluded_training_images():
    from medimg_leakage.splits import apply_exclusions

    df = synth()
    role = reference_split(df, seed=0, image_col="image_id")
    first_train = df.loc[role == "train", "image_id"].iloc[0]
    role = apply_exclusions(role, df["image_id"], {first_train})
    counts = check_split(df, role)
    assert counts["train_excluded"] == 1
