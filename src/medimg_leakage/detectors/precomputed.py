"""Score functions over embeddings computed in another environment (SelfClean, fastdup, linker).

Each external embedder writes emb.npy aligned with an items.csv (key, cache_row, perturb). This module
loads them and returns a score_fn(keys) -> max cosine similarity to the T keys, which is what
condition.build_condition expects. Keys are condition.row_key(image_id, perturb).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .embedding import l2n, max_cosine


def items_frame(frames: list[pd.DataFrame], image_col: str) -> pd.DataFrame:
    """Unique (key, cache_row, perturb) rows needed by a set of conditions, in a fixed order."""
    from ..condition import row_key

    rows = []
    for f in frames:
        pert = f["perturb"].fillna("") if "perturb" in f else pd.Series("", index=f.index)
        for img, row, p in zip(f[image_col], f["cache_row"], pert):
            rows.append((row_key(img, p), int(row), p))
    out = pd.DataFrame(rows, columns=["key", "cache_row", "perturb"]).drop_duplicates("key")
    return out.sort_values("key").reset_index(drop=True)


def load_embeddings(items_csv: str | Path, emb_npy: str | Path) -> dict[str, np.ndarray]:
    items = pd.read_csv(items_csv, keep_default_na=False)
    emb = l2n(np.load(emb_npy))
    if len(items) != len(emb):
        raise ValueError(f"{len(items)} items but {len(emb)} embeddings")
    meta = Path(emb_npy).with_suffix(".json")
    if meta.is_file():
        import hashlib
        want = json.loads(meta.read_text()).get("keys_sha256")
        got = hashlib.sha256("\n".join(items["key"]).encode()).hexdigest()
        if want and want != got:
            raise ValueError("embedding file does not belong to this items list (keys hash mismatch)")
    return dict(zip(items["key"], emb))


def score_fn_from_embeddings(emb: dict[str, np.ndarray], reference_keys: list[str]):
    missing = [k for k in reference_keys if k not in emb]
    if missing:
        raise KeyError(f"{len(missing)} reference keys have no embedding (first {missing[:3]})")
    R = np.stack([emb[k] for k in reference_keys])

    def fn(keys):
        miss = [k for k in keys if k not in emb]
        if miss:
            raise KeyError(f"{len(miss)} query keys have no embedding (first {miss[:3]})")
        return max_cosine(np.stack([emb[k] for k in keys]), R).astype(float)

    return fn
