"""Train the siamese linker on the reference training split only, then embed requested items.

Usage: python scripts/linker_embed.py --dataset nih --cache-dir DIR --work WORK --items items.csv --out emb.npy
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
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=10, help="maximum; epoch chosen on validation pairs")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    from medimg_leakage.detectors.linker import LinkerConfig, linker_embedder, train_linker, training_groups
    from medimg_leakage.experiment import get_split, load_index
    from medimg_leakage.train import load_image

    df = load_index(a.cache_dir, a.dataset)
    parts, split_hash = get_split(df, a.dataset, Path(a.work))
    cache = np.load(Path(a.cache_dir) / f"{a.dataset}_224.npy", mmap_mode="r")
    groups = training_groups(parts["train"])
    cfg = LinkerConfig(epochs=a.epochs, seed=a.seed)
    t0 = time.perf_counter()
    model, hist = train_linker(groups, cache, cfg, val_groups=training_groups(parts["val"]))
    t_fit = time.perf_counter() - t0
    items = pd.read_csv(a.items, keep_default_na=False)
    embed = linker_embedder(model)
    emb = np.concatenate([embed([load_image(cache, int(r), p) for r, p in zip(sub["cache_row"], sub["perturb"])])
                          for sub in (items.iloc[s:s + 4096] for s in range(0, len(items), 4096))]).astype(np.float32)
    np.save(a.out, emb)
    meta = {"items": int(len(items)), "dim": int(emb.shape[1]), "train_groups": len(groups), "config": cfg.as_dict(),
            "history": hist, "split_hash": split_hash, "fit_seconds": round(t_fit, 1),
            "keys_sha256": hashlib.sha256("\n".join(items["key"]).encode()).hexdigest()}
    Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print("LINKER_EMBED", json.dumps({k: v for k, v in meta.items() if k != "history"}))


if __name__ == "__main__":
    main()
