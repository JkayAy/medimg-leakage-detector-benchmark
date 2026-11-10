"""Embed requested items with an ImageNet-pretrained torchvision backbone (penultimate features).

Used by the pHash+embedding detector and the Cleanlab control. Weights: torchvision "DEFAULT" for the arch;
their terms are UNVERIFIED and must be checked before any reportable run.
Usage: python scripts/torchvision_embed.py --cache nih_224.npy --items items.csv --out emb.npy [--arch resnet50]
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
    ap.add_argument("--out", required=True)
    ap.add_argument("--arch", default="resnet50")
    ap.add_argument("--chunk", type=int, default=4096)
    a = ap.parse_args()
    from medimg_leakage.detectors.embedding import torchvision_embedder
    from medimg_leakage.train import load_image

    cache = np.load(a.cache, mmap_mode="r")
    items = pd.read_csv(a.items, keep_default_na=False)
    embed = torchvision_embedder(a.arch)
    t0 = time.perf_counter()
    parts = []
    for s in range(0, len(items), a.chunk):
        sub = items.iloc[s:s + a.chunk]
        parts.append(embed([load_image(cache, int(r), p) for r, p in zip(sub["cache_row"], sub["perturb"])]))
    emb = np.concatenate(parts).astype(np.float32)
    np.save(a.out, emb)
    meta = {"items": int(len(items)), "dim": int(emb.shape[1]), "arch": a.arch, "weights": "torchvision DEFAULT",
            "seconds": round(time.perf_counter() - t0, 1),
            "keys_sha256": hashlib.sha256("\n".join(items["key"]).encode()).hexdigest()}
    Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print("TV_EMBED", json.dumps(meta))


if __name__ == "__main__":
    main()
