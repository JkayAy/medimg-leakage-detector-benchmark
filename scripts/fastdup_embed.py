"""Embed requested items with fastdup 2.54's built-in model (run in a Python 3.11/3.12 environment).

Paper 3 uses fastdup's feature extractor and scores pairs with the same exact max-cosine rule as the other
embedding detectors, in place of fastdup's approximate k-nearest-neighbour table (which can miss the
nearest test image when it is not among the top k). Deviation approved by the author on 10 Nov 2026.
fastdup's licence is proprietary non-commercial (registers/detector_register.csv): research use only.

Usage: python scripts/fastdup_embed.py --cache nih_224.npy --items items.csv --work-dir DIR --out emb.npy
items.csv: columns key, cache_row, perturb (JSON or empty). DIR must be empty or absent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()

    import fastdup
    from PIL import Image

    from medimg_leakage.inject import apply_perturbation

    work = Path(a.work_dir)
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"work_dir {work} is not empty")
    img_dir, fd_dir = work / "images", work / "fastdup"
    img_dir.mkdir(parents=True)
    cache = np.load(a.cache, mmap_mode="r")
    items = pd.read_csv(a.items, keep_default_na=False)
    t0 = time.perf_counter()
    for i, (row, pert) in enumerate(zip(items["cache_row"], items["perturb"])):
        img = Image.fromarray(np.asarray(cache[int(row)]))
        if pert:
            img = apply_perturbation(img, json.loads(pert))
        img.save(img_dir / f"{i:07d}.png")  # PNG: lossless, so the only perturbation is the logged one
    t_write = time.perf_counter() - t0
    fd = fastdup.create(input_dir=str(img_dir), work_dir=str(fd_dir))
    fd.run(num_threads=a.threads, overwrite=True)
    files, feats = fastdup.load_binary_feature(str(fd_dir / "atrain_features.dat"), d=576)
    order = {Path(f).name: j for j, f in enumerate(files)}
    missing = [i for i in range(len(items)) if f"{i:07d}.png" not in order]
    if missing:
        raise SystemExit(f"fastdup produced no features for {len(missing)} items (first {missing[:5]})")
    emb = np.asarray(feats, dtype=np.float32)[[order[f"{i:07d}.png"] for i in range(len(items))]]
    np.save(a.out, emb)
    meta = {"items": int(len(items)), "dim": int(emb.shape[1]), "write_seconds": round(t_write, 1),
            "total_seconds": round(time.perf_counter() - t0, 1), "fastdup_version": fastdup.__version__,
            "keys_sha256": hashlib.sha256("\n".join(items["key"]).encode()).hexdigest()}
    Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print("FASTDUP_EMBED", json.dumps(meta))


if __name__ == "__main__":
    main()
