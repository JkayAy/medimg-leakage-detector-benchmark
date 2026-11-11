"""Controlled leakage injection (prereg v0.7 section 5.2).

A leaky training set is the reference training set with k = round(rate * |T|) of its rows REPLACED by k
injected rows, so every leaky set has exactly the size of the reference set (v0.7: replacement design, so
that training-set size is not confounded with leakage). The replaced reference rows are a seeded random
draw, nested across rates like the injected rows, and are logged. Injected rows:
  type 1  exact duplicates of images in T
  type 2  perturbed copies of images in T (perturbation drawn per row from fixed ranges, logged)
  type 3  images from the pool P: different images of the same test patients / lesions

Draws are nested across rates within a seed: for a fixed (type, seed) the images injected at a lower
rate are a prefix of those injected at a higher rate. This reduces between-rate noise and is stated in
the methods. T is never modified.

Donor control (v0.8, leak_type 4): the same number of rows as type 3 at that rate replaces reference rows,
but the replacements are images of calibration-split groups (calib_T and calib_P), which share no group
with T. They are NOT leakage (is_leak = 0, donor = 1). The contrast type 3 - donor separates patient identity
from the change in training-data composition that adding test-side images causes.

Type 3 is limited by the pool: if round(rate * |T|) exceeds |P|, all of P is injected and the realised
rate (k / |T|) is logged and reported (HAM10000 at 25%: 400 of 402 requested). This is a fixed rule.

Every injected row carries ground truth for detector scoring:
  is_leak = 1, leak_type, leak_target_group (the test group it leaks), leak_target_image (T image for
  types 1-2; empty for type 3, where every T image of the group is a true partner).
"""
from __future__ import annotations

import io
import json

import numpy as np
import pandas as pd

RATES = (0.0, 0.01, 0.05, 0.10, 0.25)
TYPES = (1, 2, 3)
DONOR = 4  # composition control (v0.8): same count as type 3, images of calibration-split groups (not in T)

# Fixed perturbation ranges for type 2 (prereg: re-encoding, resize, small crop, brightness/contrast).
PERTURB_RANGES = {
    "jpeg_quality": (60, 95),     # re-encode as JPEG at this quality
    "resize_scale": (0.75, 1.0),  # downscale then restore original size
    "crop_frac": (0.0, 0.08),     # crop up to this fraction from each side, then restore size
    "brightness": (0.85, 1.15),
    "contrast": (0.85, 1.15),
}


def n_inject(rate: float, n_test: int) -> int:
    return int(round(rate * n_test))


def draw_perturbation(rng: np.random.Generator) -> dict:
    lo, hi = PERTURB_RANGES["jpeg_quality"]
    spec = {"jpeg_quality": int(rng.integers(lo, hi + 1))}
    for k in ("resize_scale", "crop_frac", "brightness", "contrast"):
        lo, hi = PERTURB_RANGES[k]
        spec[k] = round(float(rng.uniform(lo, hi)), 4)
    return spec


def apply_perturbation(img, spec: dict):
    """Apply a type 2 perturbation to a PIL image. Output has the input's size and mode."""
    from PIL import Image, ImageEnhance

    mode, (w, h) = img.mode, img.size
    x = img.convert("RGB") if mode not in ("RGB", "L") else img
    c = spec["crop_frac"]
    dx, dy = int(round(c * w)), int(round(c * h))
    if dx or dy:
        x = x.crop((dx, dy, w - dx, h - dy)).resize((w, h), Image.BILINEAR)
    s = spec["resize_scale"]
    if s < 1.0:
        x = x.resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR).resize((w, h), Image.BILINEAR)
    x = ImageEnhance.Brightness(x).enhance(spec["brightness"])
    x = ImageEnhance.Contrast(x).enhance(spec["contrast"])
    buf = io.BytesIO()
    x.save(buf, format="JPEG", quality=spec["jpeg_quality"])
    buf.seek(0)
    return Image.open(buf).convert(mode)


def _order(frame: pd.DataFrame, image_col: str, seed: int) -> pd.DataFrame:
    """Seeded permutation of rows, independent of input row order."""
    f = frame.sort_values(image_col).reset_index(drop=True)
    return f.iloc[np.random.default_rng(seed).permutation(len(f))].reset_index(drop=True)


def n_realised(leak_type: int, rate: float, n_test: int, n_pool: int) -> int:
    """Rows actually injected: rate * |T|, capped at |P| for type 3 (logged as the realised rate)."""
    k = n_inject(rate, n_test)
    return min(k, n_pool) if leak_type == 3 else k


def inject(train: pd.DataFrame, test_T: pd.DataFrame, test_P: pd.DataFrame, leak_type: int, rate: float,
           seed: int, image_col: str, donor: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return the leaky training set for (type, rate, seed): the reference set with k rows replaced by k
    injected rows. Reference rows keep is_leak = 0. leak_type 4 (donor control) needs `donor`."""
    if leak_type == DONOR:
        return _inject_donor(train, test_T, test_P, rate, seed, image_col, donor)
    if leak_type not in TYPES:
        raise ValueError(f"leak_type must be one of {TYPES} or {DONOR}")
    if rate not in RATES:
        raise ValueError(f"rate {rate} is not a pre-registered rate {RATES}")
    base = train.copy()
    base["is_leak"], base["leak_type"] = 0, 0
    base["leak_target_group"], base["leak_target_image"], base["perturb"] = "", "", ""
    k = n_realised(leak_type, rate, len(test_T), len(test_P))
    if k == 0:
        return base.reset_index(drop=True)
    if k > len(base):
        raise ValueError(f"cannot replace {k} rows of a {len(base)}-row training set")
    # one ordering per (type, seed), so lower rates are prefixes of higher ones
    src_seed = seed * 10 + leak_type
    src = _order(test_T if leak_type in (1, 2) else test_P, image_col, src_seed)
    inj = src.iloc[:k].copy()
    inj["is_leak"], inj["leak_type"] = 1, leak_type
    inj["leak_target_group"] = inj["group_id"].astype(str)
    inj["leak_target_image"] = inj[image_col].astype(str) if leak_type in (1, 2) else ""
    if leak_type == 2:
        prng = np.random.default_rng(src_seed + 1)
        specs = [draw_perturbation(prng) for _ in range(len(src))][:k]  # prefix-stable across rates
        inj["perturb"] = [json.dumps(s, sort_keys=True) for s in specs]
    else:
        inj["perturb"] = ""
    # replaced reference rows: nested across rates within (type, seed), independent of the injected draw
    drop = set(_order(base, image_col, src_seed + 7)[image_col].iloc[:k])
    kept = base[~base[image_col].isin(drop)]
    # injected rows keep their true (test) group_id: sharing a group with T is what makes them leakage
    return pd.concat([kept, inj], ignore_index=True)


def _base(train: pd.DataFrame) -> pd.DataFrame:
    base = train.copy()
    base["is_leak"], base["leak_type"] = 0, 0
    base["leak_target_group"], base["leak_target_image"], base["perturb"] = "", "", ""
    return base


def _inject_donor(train, test_T, test_P, rate, seed, image_col, donor):
    if donor is None:
        raise ValueError("the donor control needs the donor frame (calibration-split images)")
    if rate not in RATES:
        raise ValueError(f"rate {rate} is not a pre-registered rate {RATES}")
    if set(donor["group_id"]) & set(test_T["group_id"]):
        raise ValueError("donor images must not share a group with T")
    base = _base(train)
    k = n_realised(3, rate, len(test_T), len(test_P))  # matched to type 3 at this rate
    if k == 0:
        return base.reset_index(drop=True)
    if k > len(donor):
        raise ValueError(f"donor pool has {len(donor)} images, {k} needed")
    src_seed = seed * 10 + DONOR
    inj = _order(donor, image_col, src_seed).iloc[:k].copy()
    inj["is_leak"], inj["leak_type"], inj["donor"] = 0, DONOR, 1
    inj["leak_target_group"], inj["leak_target_image"], inj["perturb"] = "", "", ""
    drop = set(_order(base, image_col, seed * 10 + 3 + 7)[image_col].iloc[:k])  # same rows type 3 replaces
    kept = base[~base[image_col].isin(drop)]
    return pd.concat([kept, inj], ignore_index=True)


def replaced_rows(train: pd.DataFrame, leaky: pd.DataFrame, image_col: str) -> list[str]:
    return sorted(set(train[image_col].astype(str)) - set(leaky.loc[leaky["is_leak"] == 0, image_col].astype(str)))


def check_injection(leaky: pd.DataFrame, train: pd.DataFrame, test_T: pd.DataFrame, rate: float,
                    leak_type: int, image_col: str, test_P: pd.DataFrame | None = None) -> dict:
    """Invariants for a leaky set. Raises on violation; returns counts for the run log."""
    k = n_realised(leak_type, rate, len(test_T), len(test_P) if test_P is not None else 10**12)
    if int(leaky["is_leak"].sum()) != k:
        raise AssertionError("wrong number of injected rows")
    if len(leaky) != len(train):
        raise AssertionError("leaky set size differs from the reference set (replacement design)")
    ref = leaky[leaky["is_leak"] == 0]
    if len(ref) != len(train) - k or not set(ref[image_col]) <= set(train[image_col]):
        raise AssertionError("reference training rows were altered")
    inj = leaky[leaky["is_leak"] == 1]
    test_groups = set(test_T["group_id"])
    if not set(inj["group_id"]).issubset(test_groups):
        raise AssertionError("an injected row does not belong to a test group")
    if leak_type == 3 and set(inj[image_col]) & set(test_T[image_col]):
        raise AssertionError("type 3 injected an image that is in T")
    if leak_type in (1, 2) and not set(inj[image_col]).issubset(set(test_T[image_col])):
        raise AssertionError("type 1/2 injected an image that is not in T")
    if set(train["group_id"]) & test_groups:
        raise AssertionError("reference training set already shares groups with test")
    return {"injected": k, "requested": n_inject(rate, len(test_T)), "realised_rate": k / len(test_T),
            "train_rows": int(len(leaky)), "leak_groups": int(inj["group_id"].nunique()),
            "exposure_fraction": inj["group_id"].nunique() / test_T["group_id"].nunique()}
