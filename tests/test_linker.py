"""CPU smoke test: the linker learns to link images of the same synthetic 'patient'."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.detectors.linker import LinkerConfig, SiameseLinker, train_linker, training_groups  # noqa: E402


def make_cache(n_groups=24, per=3, size=32, seed=0):
    rng = np.random.default_rng(seed)
    imgs, rows = [], []
    for g in range(n_groups):
        base = rng.integers(0, 256, (6, 6), dtype=np.uint8)  # patient "anatomy"
        for j in range(per):
            noisy = np.clip(base.astype(int) + rng.integers(-25, 26, base.shape), 0, 255).astype(np.uint8)
            imgs.append(np.asarray(Image.fromarray(noisy).resize((size, size), Image.BICUBIC)))
            rows.append({"group_id": f"G{g}", "cache_row": len(imgs) - 1})
    return np.stack(imgs), pd.DataFrame(rows)


def test_linker_trains_and_links_same_group():
    cache, df = make_cache()
    groups = training_groups(df)
    assert len(groups) == 24
    cfg = LinkerConfig(epochs=12, groups_per_batch=8, pretrained=False, workers=0, lr=1e-3)
    model, hist = train_linker(groups, cache, cfg, log=lambda *_: None)
    assert hist[-1]["loss"] < hist[0]["loss"]
    det = SiameseLinker(model)
    refs = [cache[g[0]] for g in groups]                   # one image per group as "T"
    same = [cache[g[1]] for g in groups]                   # another image of the same group
    s_same = det.score(same, refs)
    # rank of the true partner should usually be first: compare to similarity with the best other group
    emb_q, emb_r = det.embed(same), det.embed(refs)
    emb_q /= np.linalg.norm(emb_q, axis=1, keepdims=True)
    emb_r /= np.linalg.norm(emb_r, axis=1, keepdims=True)
    top1 = (np.argmax(emb_q @ emb_r.T, axis=1) == np.arange(len(groups))).mean()
    assert top1 >= 0.5 and s_same.shape == (len(groups),)


def test_linker_selects_epoch_on_validation_pairs():
    cache, df = make_cache(n_groups=30)
    groups = training_groups(df)
    tr, va = groups[:22], groups[22:]
    cfg = LinkerConfig(epochs=4, patience=2, groups_per_batch=8, pretrained=False, workers=0, lr=1e-3)
    model, hist = train_linker(tr, cache, cfg, log=lambda *_: None, val_groups=va)
    epochs = [h for h in hist if "epoch" in h]
    assert all("val_verification_auroc" in h for h in epochs)
    sel = hist[-1]
    assert sel["val_verification_auroc"] == max(h["val_verification_auroc"] for h in epochs)
