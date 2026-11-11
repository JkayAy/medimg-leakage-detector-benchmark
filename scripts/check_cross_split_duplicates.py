"""Pre-existing cross-split duplicate check on the reference split (prereg section 7; protocol section 4).

For every image in the 224 px cache: SHA-256 of the pixel array and 64-bit pHash (ImageHash 4.3.2, same as
the hash baseline). Lists every pair of images from DIFFERENT groups (patients / lesions) where one is in the
training split and the other in T or P, with identical arrays or pHash Hamming distance <= --max-dist.
Same-group pairs are expected (that is Type 3 leakage) and are not listed here.

Output: <out>/<dataset>_cross_split_pairs.csv and a summary JSON. Prints P3DUP lines. Not a model run;
it reads image arrays only, and no labels or predictions are used to decide anything.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

_CACHE = None


def _init(path):
    global _CACHE
    _CACHE = np.load(path, mmap_mode="r")


def _hash(rows):
    from medimg_leakage.detectors.hashing import array_sha256, phash_bits
    out = []
    for r in rows:
        a = np.asarray(_CACHE[int(r)])
        out.append((int(r), array_sha256(a), phash_bits(a), float(a.mean()), float(a.std())))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--split", required=True, help="split.csv saved by experiment.get_split")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-dist", type=int, default=4)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()

    from medimg_leakage.detectors.hashing import _POP
    from medimg_leakage.experiment import DATASETS, load_index

    t0 = time.perf_counter()
    image_col = DATASETS[a.dataset]["image_col"]
    df = load_index(a.cache_dir, a.dataset)
    split = pd.read_csv(a.split)
    df["role"] = df[image_col].map(dict(zip(split[image_col], split["role"])))
    if df["role"].isna().any():
        raise SystemExit("split.csv does not cover the index")
    cache_path = str(Path(a.cache_dir) / f"{a.dataset}_224.npy")
    rows = df["cache_row"].to_numpy()
    chunks = [rows[i:i + 2000] for i in range(0, len(rows), 2000)]
    with Pool(a.workers, initializer=_init, initargs=(cache_path,)) as pool:
        res = [x for part in pool.map(_hash, chunks) for x in part]
    h = pd.DataFrame(res, columns=["cache_row", "sha", "phash", "pix_mean", "pix_std"])
    df = df.merge(h, on="cache_row", how="left")
    t_hash = time.perf_counter() - t0

    q = df[df["role"] == "train"].reset_index(drop=True)
    r = df[df["role"].isin(["test_T", "test_P"])].reset_index(drop=True)
    Q, R = np.stack(q["phash"]), np.stack(r["phash"])
    pairs = []
    for i in range(0, len(Q), 1024):
        d = _POP[np.bitwise_xor(Q[i:i + 1024, None, :], R[None, :, :])].sum(axis=2, dtype=np.int32)
        qi, rj = np.nonzero(d <= a.max_dist)
        for x, y in zip(qi + i, rj):
            if q.at[x, "group_id"] != r.at[y, "group_id"]:
                pairs.append((x, y, int(d[x - i, y])))
    sha_r = r.groupby("sha").indices
    for x, s in enumerate(q["sha"]):
        for y in sha_r.get(s, []):
            if q.at[x, "group_id"] != r.at[y, "group_id"]:
                pairs.append((x, int(y), 0))
    keep = ["group_id", image_col, "role", "pix_mean", "pix_std", "sha"]
    extra = [c for c in ("View Position", "dx", "label") if c in df.columns]
    out = []
    for x, y, dist in sorted(set(pairs), key=lambda t: (t[2], t[0], t[1])):
        rec = {"phash_dist": dist, "sha_equal": q.at[x, "sha"] == r.at[y, "sha"]}
        for c in keep + extra:
            rec[f"train_{c}"] = q.at[x, c]
            rec[f"test_{c}"] = r.at[y, c]
        out.append(rec)
    pf = pd.DataFrame(out).drop(columns=["train_sha", "test_sha"], errors="ignore")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    pf.to_csv(Path(a.out) / f"{a.dataset}_cross_split_pairs.csv", index=False)
    summ = {"dataset": a.dataset, "images": int(len(df)), "train": int(len(q)), "test_T_P": int(len(r)),
            "max_dist": a.max_dist, "pairs": int(len(pf)),
            "pairs_by_dist": {int(k): int(v) for k, v in pf["phash_dist"].value_counts().sort_index().items()} if len(pf) else {},
            "sha_equal_pairs": int(pf["sha_equal"].sum()) if len(pf) else 0,
            "train_images_involved": int(pf[f"train_{image_col}"].nunique()) if len(pf) else 0,
            "hash_seconds": round(t_hash, 1), "total_seconds": round(time.perf_counter() - t0, 1)}
    (Path(a.out) / f"{a.dataset}_cross_split_summary.json").write_text(json.dumps(summ, indent=2))
    print("P3DUP SUMMARY", json.dumps(summ))
    for rec in pf.head(25).to_dict("records"):
        print("P3DUP PAIR", json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in rec.items()}, default=str))


if __name__ == "__main__":
    main()
