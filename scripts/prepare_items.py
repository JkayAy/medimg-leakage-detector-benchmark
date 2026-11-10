"""List every image key an embedding detector must embed for a dataset (Paper 3).

Keys: every image in the dataset (unperturbed), plus the type 2 perturbed copies used by any condition
(test seeds at the largest rate, whose draws are a prefix-superset of the lower rates) and by calibration.
Output: <out>/items.csv (key, cache_row, perturb) and <out>/fit_rows.csv (all cache rows: the fixed pool).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--work", required=True, help="per-dataset work dir (holds split.csv)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", default="0,1,2,3,4")
    a = ap.parse_args()
    import pandas as pd

    from medimg_leakage.detectors.precomputed import items_frame
    from medimg_leakage.experiment import DATASETS, SPLIT_SEED, get_split, load_index
    from medimg_leakage.inject import RATES, inject

    df = load_index(a.cache_dir, a.dataset)
    image_col = DATASETS[a.dataset]["image_col"]
    parts, split_hash = get_split(df, a.dataset, Path(a.work))
    frames = [df.assign(perturb="")]
    for s in [int(x) for x in a.seeds.split(",")]:
        frames.append(inject(parts["train"], parts["test_T"], parts["test_P"], 2, max(RATES), s, image_col))
    frames.append(inject(parts["train"], parts["calib_T"], parts["calib_P"], 2, 0.10, SPLIT_SEED, image_col))
    items = items_frame(frames, image_col)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    items.to_csv(out / "items.csv", index=False)
    pd.DataFrame({"cache_row": df["cache_row"]}).to_csv(out / "fit_rows.csv", index=False)
    print(f"ITEMS {len(items)} keys ({int((items['perturb'] != '').sum())} perturbed); split {split_hash[:12]}")


if __name__ == "__main__":
    main()
