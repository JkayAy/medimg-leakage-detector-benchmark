"""Leakage-free reference split for Paper 3 (prereg v0.5 section 5.1).

Groups (NIH patients, HAM10000 lesions) are assigned to exactly one role:
  train        reference training set
  val          early stopping and checkpoint choice only
  calib        detector-threshold calibration only (prereg 5.3); never used for model selection
  test         evaluation

Within test groups (and, separately, calib groups) images are divided into
  T  the fixed evaluation set (never changed by any condition)
  P  the pool of the same groups' other images, used only as the source of Type 3 leakage
A group with a single image goes entirely to T. Every image appears in exactly one of
train / val / calib_T / calib_P / test_T / test_P.

Pre-existing cross-group duplicates (prereg section 7): a training image whose pixel array is identical to,
or whose pHash is at distance 0 from, an image of a DIFFERENT group in test_T or test_P is given the role
"train_excluded" and never used. The list is produced by scripts/check_cross_split_duplicates.py and kept
in registers/cross_split_exclusions.csv; it uses image arrays only, never labels or predictions.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

ROLES = ("train", "val", "calib_T", "calib_P", "test_T", "test_P", "train_excluded")


def assign_groups(groups: np.ndarray, fractions: dict[str, float], seed: int) -> dict:
    """Shuffle sorted unique groups with a fixed seed and cut them into roles by fraction."""
    if not math.isclose(sum(fractions.values()), 1.0, abs_tol=1e-9):
        raise ValueError(f"group fractions must sum to 1, got {fractions}")
    g = np.sort(np.unique(groups))
    np.random.default_rng(seed).shuffle(g)
    out, start = {}, 0
    names = list(fractions)
    for i, name in enumerate(names):
        end = len(g) if i == len(names) - 1 else start + int(round(fractions[name] * len(g)))
        for x in g[start:end]:
            out[x] = name
        start = end
    return out


def split_pool(df: pd.DataFrame, pool_fraction: float, seed: int, image_col: str) -> pd.Series:
    """For each group, put floor(n * pool_fraction) images in the pool (P) and the rest in T.

    Image order within a group is a seeded permutation of the sorted image IDs, so the result does not
    depend on row order in the input.
    """
    if not 0.0 <= pool_fraction < 1.0:
        raise ValueError("pool_fraction must be in [0, 1)")
    rng = np.random.default_rng(seed)
    side = pd.Series("T", index=df.index)
    for _, g in df.sort_values(image_col).groupby("group_id", sort=True):
        n_pool = int(math.floor(len(g) * pool_fraction))
        if n_pool:
            idx = rng.permutation(g.index.to_numpy())[:n_pool]
            side.loc[idx] = "P"
    return side


def reference_split(df: pd.DataFrame, seed: int, image_col: str,
                    fractions: dict[str, float] | None = None, pool_fraction: float = 0.5) -> pd.Series:
    """Return a role per row (see ROLES). Deterministic given df content, seed and parameters."""
    fractions = fractions or {"train": 0.6, "val": 0.1, "calib": 0.1, "test": 0.2}
    gmap = assign_groups(df["group_id"].to_numpy(), fractions, seed)
    role = df["group_id"].map(gmap)
    for held in ("calib", "test"):
        m = role == held
        if m.any():
            side = split_pool(df[m], pool_fraction, seed + (1 if held == "calib" else 2), image_col)
            role.loc[m] = held + "_" + side
    return role


def check_split(df: pd.DataFrame, role: pd.Series) -> dict:
    """Invariants that must hold before any training. Raises on violation; returns counts for the log."""
    if role.isna().any():
        raise AssertionError("some rows have no role")
    bad = set(role.unique()) - set(ROLES)
    if bad:
        raise AssertionError(f"unknown roles {bad}")
    family = role.str.replace(r"_(T|P|excluded)$", "", regex=True)
    per_group = family.groupby(df["group_id"]).nunique()
    if (per_group > 1).any():
        raise AssertionError(f"{int((per_group > 1).sum())} groups span more than one of train/val/calib/test")
    counts = {r: int((role == r).sum()) for r in ROLES}
    counts["groups"] = {f: int(df.loc[family == f, "group_id"].nunique()) for f in ("train", "val", "calib", "test")}
    return counts


def apply_exclusions(role: pd.Series, image_ids: pd.Series, excluded: set[str]) -> pd.Series:
    """Move listed training images to 'train_excluded'. Raises if a listed image is not in train."""
    hit = image_ids.astype(str).isin(excluded)
    bad = hit & (role != "train")
    if bad.any():
        raise AssertionError(f"{int(bad.sum())} excluded images are not in the training split")
    if int(hit.sum()) != len(excluded):
        raise AssertionError(f"{len(excluded) - int(hit.sum())} excluded images not found in the index")
    out = role.copy()
    out[hit] = "train_excluded"
    return out
