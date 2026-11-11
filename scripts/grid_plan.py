"""Write the Paper 3 grid task list for one dataset (prereg v0.6 sections 5.3-5.5).

Main grid (118 conditions): reference; 3 leakage types x 4 non-zero rates uncleaned; 7 detectors x 3 types
x 5 rates (0, 1, 5, 10, 25%) cleaned at the calibrated threshold. Seeds 0-4, and 0-9 for the 13 primary
H1/H2 conditions (reference; Type 3 at 1/5/10/25% with none, hash baseline, SelfClean).
Sensitivity: CleanVision and fastdup at their documented default thresholds over the same 3 x 5 cells,
seeds 0-4 (the only detectors with a documented default; prereg 5.3).

Rate-0 cells of the three types have identical training sets and are reused automatically (same training-set
hash), as are cleaned sets that a detector leaves unchanged. Tasks are ordered by tier so that the primary
analyses finish first: 0 primary seeds 0-4, 1 primary seeds 5-9, 2 rest of the main grid, 3 sensitivity.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import pandas as pd

DETECTORS = ["hash_baseline", "phash_embedding", "selfclean", "fastdup", "cleanvision", "linker", "cleanlab"]
DEFAULT_MODE_DETECTORS = ["cleanvision", "fastdup"]
TYPES = [1, 2, 3]
RATES = [0.0, 0.01, 0.05, 0.10, 0.25]
PRIMARY_DETECTORS = ["none", "hash_baseline", "selfclean"]


def conditions() -> list[dict]:
    out = [{"leak_type": 0, "rate": 0.0, "detector": "none", "threshold_mode": "calibrated"}]
    out += [{"leak_type": t, "rate": r, "detector": "none", "threshold_mode": "calibrated"}
            for t in TYPES for r in RATES if r > 0]
    out += [{"leak_type": t, "rate": r, "detector": d, "threshold_mode": "calibrated"}
            for d in DETECTORS for t in TYPES for r in RATES]
    sens = [{"leak_type": t, "rate": r, "detector": d, "threshold_mode": "default"}
            for d in DEFAULT_MODE_DETECTORS for t in TYPES for r in RATES]
    return out + sens


def is_primary(c: dict) -> bool:
    if c["threshold_mode"] != "calibrated":
        return False
    return c["leak_type"] == 0 or (c["leak_type"] == 3 and c["rate"] > 0 and c["detector"] in PRIMARY_DETECTORS)


def plan(dataset: str) -> pd.DataFrame:
    rows = []
    for c in conditions():
        prim = is_primary(c)
        for s in range(10 if prim else 5):
            if c["threshold_mode"] == "default":
                tier = 3
            elif prim:
                tier = 0 if s < 5 else 1
            else:
                tier = 2
            key = f"{dataset}|t{c['leak_type']}|r{c['rate']:g}|{c['detector']}|{c['threshold_mode']}|s{s}"
            rows.append({"task_id": hashlib.sha256(key.encode()).hexdigest()[:16], "key": key, "dataset": dataset,
                         **c, "seed": s, "primary": prim, "tier": tier})
    df = pd.DataFrame(rows)
    # within a tier: rate-0 type-1 cells first, so the identical rate-0 cells of types 2/3 can reuse them
    df["_r0"] = ~((df["rate"] == 0) & (df["leak_type"].isin([1, 0])))
    return df.sort_values(["tier", "_r0", "seed", "leak_type", "rate", "detector"], kind="stable") \
             .drop(columns="_r0").reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    df = plan(a.dataset)
    assert df["task_id"].is_unique
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    n_main = int((df["threshold_mode"] == "calibrated").sum())
    print(f"GRID_PLAN {a.dataset}: {len(df)} tasks ({n_main} main, {len(df) - n_main} sensitivity); "
          f"tiers {df['tier'].value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()
