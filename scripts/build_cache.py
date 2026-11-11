"""Build Paper 3's own resized image cache (uint8 .npy) plus an index with source SHA-256. Not a model run."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["nih", "ham", "chexpert", "pad"], required=True)
    ap.add_argument("--csv", required=True, help="metadata CSV; for chexpert a comma-separated list (valid, test)")
    ap.add_argument("--images", required=True)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", required=True, help="directory for <dataset>_<size>.npy and index parquet/csv")
    a = ap.parse_args()
    from medimg_leakage.data import (build_cache, chexpert_manifest, frame_hash, ham_manifest, nih_manifest,
                                     pad_manifest)

    df = {"nih": lambda: nih_manifest(a.csv, a.images), "ham": lambda: ham_manifest(a.csv, a.images),
          "chexpert": lambda: chexpert_manifest(a.csv.split(","), a.images),
          "pad": lambda: pad_manifest(a.csv, a.images)}[a.dataset]()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    npy = out / f"{a.dataset}_{a.size}.npy"
    t0 = time.perf_counter()
    df["source_sha256"] = build_cache(df["path"].tolist(), a.size, npy, "L" if a.dataset in ("nih", "chexpert") else "RGB", a.workers)
    secs = time.perf_counter() - t0
    df["cache_row"] = range(len(df))
    df.to_csv(out / f"{a.dataset}_{a.size}_index.csv", index=False)
    rec = {"dataset": a.dataset, "size": a.size, "images": len(df), "groups": int(df["group_id"].nunique()),
           "seconds": round(secs, 1), "manifest_hash": frame_hash(df, ["path", "group_id", "source_sha256"]),
           "exact_duplicate_files": int(df["source_sha256"].duplicated().sum()),
           "created": datetime.now(timezone.utc).isoformat()}
    (out / f"{a.dataset}_{a.size}_cache.json").write_text(json.dumps(rec, indent=2))
    print("CACHE_RESULT", json.dumps(rec))


if __name__ == "__main__":
    main()
