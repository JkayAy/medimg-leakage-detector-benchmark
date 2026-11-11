"""Write the Paper 3 grid task list for one dataset (prereg v0.8 sections 5.3-5.5).

Conditions (per dataset):
  reference                                    1
  uncleaned: 3 types x 4 non-zero rates        12
  calibrated threshold, Type 3, rates 0-25%:   6 detectors x 5 rates = 30
  calibrated threshold, Types 1-2, rates >0:   hash baseline and SelfClean only, 2 x 2 x 4 = 16
  size control random_removal@<det>:           hash baseline and SelfClean, Type 3, 4 rates = 8
  operating curve (budget = 0.5, 1, 2 x k):    6 detectors + Cleanlab + random, Type 3 at 10% and 25% = 48
  default-threshold sensitivity:               CleanVision and fastdup, Type 3, 5 rates = 10
  donor composition control (v0.8):            leak type 4 at 10% and 25%, uncleaned = 2
Seeds 0-4; seeds 0-9 for the primary conditions (reference; Type 3 at 1/5/10/25% uncleaned, hash
baseline, SelfClean, and the two size controls; the donor control; and the H2 cells SelfClean@budget1 and
hash_baseline@budget1 at Type 3, 10%). Type 2 runs only use seeds 0-4: perturbed copies are
embedded for seeds 0-4 only (prepare_items.py).

Rate-0 cells and cleaned sets that a detector leaves unchanged have the same training-set hash as another
run and are reused automatically. Tiers: 0 primary H1/H2 seeds 0-4; 1 operating curve (H3) seeds 0-4;
2 primary seeds 5-9; 3 rest of the main grid; 4 default-threshold sensitivity. (v0.8: primary operating-curve
cells are in tier 0 for seeds 0-4.)
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import pandas as pd

DETECTORS = ["hash_baseline", "phash_embedding", "selfclean", "fastdup", "cleanvision", "linker"]
TYPE12_DETECTORS = ["hash_baseline", "selfclean"]
BUDGET_SCORERS = DETECTORS + ["cleanlab", "random"]
BUDGET_RATES = [0.10, 0.25]
BUDGET_MULTS = [0.5, 1.0, 2.0]
DEFAULT_MODE_DETECTORS = ["cleanvision", "fastdup"]
TYPES = [1, 2, 3]
RATES = [0.0, 0.01, 0.05, 0.10, 0.25]
PRIMARY_DETECTORS = ["none", "hash_baseline", "selfclean", "random_removal@hash_baseline",
                     "random_removal@selfclean"]
TYPE2_SEEDS = range(5)
DONOR_RATES = [0.10, 0.25]
H2_CELLS = [(3, 0.10, "selfclean@budget1"), (3, 0.10, "hash_baseline@budget1")]


def _c(t, r, d, mode="calibrated", mult=None, matched=""):
    return {"leak_type": t, "rate": r, "detector": d, "threshold_mode": mode,
            "budget_mult": mult if mult is not None else float("nan"), "matched": matched}


def conditions() -> list[dict]:
    out = [_c(0, 0.0, "none")]
    out += [_c(t, r, "none") for t in TYPES for r in RATES if r > 0]
    out += [_c(3, r, d) for d in DETECTORS for r in RATES]
    out += [_c(t, r, d) for d in TYPE12_DETECTORS for t in (1, 2) for r in RATES if r > 0]
    out += [_c(3, r, "random_removal", matched=m) for m in TYPE12_DETECTORS for r in RATES if r > 0]
    out += [_c(3, r, d, "budget", m) for d in BUDGET_SCORERS for r in BUDGET_RATES for m in BUDGET_MULTS]
    out += [_c(3, r, d, "default") for d in DEFAULT_MODE_DETECTORS for r in RATES]
    out += [_c(4, r, "none") for r in DONOR_RATES]
    return out


def label(c: dict) -> str:
    if c["detector"] == "random_removal":
        return f"random_removal@{c['matched']}"
    if c["threshold_mode"] == "budget":
        return f"{c['detector']}@budget{c['budget_mult']:g}"
    return c["detector"] + ("@default" if c["threshold_mode"] == "default" else "")


def is_primary(c: dict) -> bool:
    if (c["leak_type"], c["rate"], label(c)) in H2_CELLS:
        return True
    if c["threshold_mode"] != "calibrated":
        return False
    return c["leak_type"] in (0, 4) or (c["leak_type"] == 3 and c["rate"] > 0 and label(c) in PRIMARY_DETECTORS)


def plan(dataset: str) -> pd.DataFrame:
    rows = []
    for c in conditions():
        prim = is_primary(c)
        for s in range(10 if prim else 5):
            if c["threshold_mode"] == "default":
                tier = 4
            elif prim:
                tier = 0 if s < 5 else 2
            elif c["threshold_mode"] == "budget":
                tier = 1
            else:
                tier = 3
            key = f"{dataset}|t{c['leak_type']}|r{c['rate']:g}|{label(c)}|s{s}"
            rows.append({"task_id": hashlib.sha256(key.encode()).hexdigest()[:16], "key": key, "dataset": dataset,
                         **c, "label": label(c), "seed": s, "primary": prim, "tier": tier})
    df = pd.DataFrame(rows)
    assert df["task_id"].is_unique
    assert set(df.loc[df["leak_type"] == 2, "seed"]) <= set(TYPE2_SEEDS), "type 2 needs embedded perturbed copies"
    # within a tier: reference-like cells first, so identical training sets later are reused, not retrained
    df["_r0"] = ~((df["rate"] == 0) | (df["leak_type"] == 0))
    assert not ((df["leak_type"] == 4) & (df["detector"] != "none")).any(), "donor control is never cleaned"
    return df.sort_values(["tier", "_r0", "seed", "leak_type", "rate", "label"], kind="stable") \
             .drop(columns="_r0").reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    df = plan(a.dataset)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    n_cond = df["label"].astype(str).add(df["key"].str.rsplit("|", n=1).str[0]).nunique()
    print(f"GRID_PLAN {a.dataset}: {len(df)} tasks, {n_cond} conditions; "
          f"tiers {df['tier'].value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()
