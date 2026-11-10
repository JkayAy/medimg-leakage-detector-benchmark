"""Fit SelfClean 0.0.39's DINO backbone once on a dataset's fixed image pool, then embed requested items.

Runs in the SelfClean environment (Python 3.11). Paper 3 uses SelfClean's learned representation and scores
pairs with the same max-cosine rule as the other embedding detectors; SelfClean's own all-pairs ranking is
not run (it builds an N x N matrix, infeasible for NIH). Deviation approved by the author on 10 Nov 2026.

Settings fixed here and logged in the output JSON:
- SelfClean defaults (DINO_STANDARD_HYPERPARAMETERS, pretrained ImageNet DINO ViT start), epochs as given
  (default 10 = run_on_dataset default), batch 64.
- Autograd anomaly mode disabled (debug-only; see deviations log 2026-11-10).
- Fresh, empty work_dir required (SelfClean silently resumes from checkpoints and restores their config).
- Inputs come from the 224 px cache; embedding uses SelfClean's own base transform and embed_dataset.

Usage:
  python scripts/selfclean_embed.py --cache nih_224.npy --fit-rows fit.csv --items items.csv \
      --work-dir /opt/sc_work/<id> --out emb.npy [--epochs 10] [--base-model pretrained_imagenet_dino]
fit.csv: column cache_row. items.csv: columns key, cache_row, perturb (JSON or empty).
"""
from __future__ import annotations

import argparse
import copy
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
    ap.add_argument("--fit-rows", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--base-model", default="pretrained_imagenet_dino",
                    help="SelfClean default; tests use vit_tiny (no download)")
    a = ap.parse_args()

    import torch

    torch.autograd.set_detect_anomaly = lambda *args, **kw: None  # noqa: E731  (see module docstring)
    from PIL import Image
    from selfclean import SelfClean
    from selfclean.cleaner.selfclean import DINO_STANDARD_HYPERPARAMETERS
    from selfclean.core.src.pkg.helper import embed_dataset
    from selfclean.core.src.utils.utils import fix_random_seeds
    from torch.utils.data import DataLoader, Dataset

    from medimg_leakage.inject import apply_perturbation

    work = Path(a.work_dir)
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"work_dir {work} is not empty; refusing to reuse a SelfClean checkpoint")
    work.mkdir(parents=True, exist_ok=True)
    fix_random_seeds(a.seed)

    cache = np.load(a.cache, mmap_mode="r")
    fit_rows = pd.read_csv(a.fit_rows)["cache_row"].to_numpy()
    items = pd.read_csv(a.items, keep_default_na=False)

    class CacheDS(Dataset):
        def __init__(self, rows, perturbs=None):
            self.rows, self.perturbs, self.transform = rows, perturbs, None

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, i):
            img = Image.fromarray(np.asarray(cache[int(self.rows[i])]))
            if self.perturbs is not None and self.perturbs[i]:
                img = apply_perturbation(img, json.loads(self.perturbs[i]))
            img = img.convert("RGB")
            return (self.transform(img) if self.transform is not None else img), 0

    hp = copy.deepcopy(DINO_STANDARD_HYPERPARAMETERS)
    hp["model"]["base_model"] = a.base_model
    sc = SelfClean()
    t0 = time.perf_counter()
    model = sc.train_dino(dataset=CacheDS(fit_rows), epochs=a.epochs, batch_size=a.batch_size,
                          save_every_n_epochs=a.epochs, work_dir=str(work), hyperparameters=hp,
                          num_workers=a.workers, additional_run_info="p3")
    t_fit = time.perf_counter() - t0
    ds = CacheDS(items["cache_row"].to_numpy(), items["perturb"].tolist())
    ds.transform = sc.base_transform
    t1 = time.perf_counter()
    emb, _ = embed_dataset(torch_dataset=DataLoader(ds, batch_size=a.batch_size, shuffle=False, drop_last=False,
                                                    num_workers=a.workers),
                           model=model, n_layers=1, normalize=True, memmap=False,
                           return_only_embedding_and_labels=True)
    emb = np.asarray(emb, dtype=np.float32)
    np.save(a.out, emb)
    meta = {"items": int(len(items)), "fit_images": int(len(fit_rows)), "dim": int(emb.shape[1]),
            "epochs": a.epochs, "base_model": a.base_model, "seed": a.seed, "anomaly_mode": False,
            "fit_seconds": round(t_fit, 1), "embed_seconds": round(time.perf_counter() - t1, 1),
            "keys_sha256": hashlib.sha256("\n".join(items["key"]).encode()).hexdigest(),
            "anomaly_enabled_now": bool(torch.is_anomaly_enabled()),
            "cudnn_benchmark": bool(torch.backends.cudnn.benchmark),
            "selfclean_version": __import__("importlib.metadata").metadata.version("selfclean")}
    Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print("SELFCLEAN_EMBED", json.dumps(meta))


if __name__ == "__main__":
    main()
