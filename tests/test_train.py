"""Smoke tests for the training recipe on a tiny synthetic cache (CPU, random weights)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.train import Recipe, train_and_predict  # noqa: E402


def tiny(n, rgb, rng, offset=0):
    shape = (n, 32, 32, 3) if rgb else (n, 32, 32)
    return rng.integers(0, 256, size=shape, dtype=np.uint8)


def frames(multilabel, rng):
    rows = []
    for i in range(60):
        r = {"cache_row": i, "group_id": f"G{i}", "perturb": ""}
        if multilabel:
            r |= {"A": int(rng.integers(0, 2)), "B": int(rng.integers(0, 2))}
        else:
            r["label"] = int(rng.integers(0, 3))
        rows.append(r)
    df = pd.DataFrame(rows)
    df.loc[5, "perturb"] = '{"brightness": 1.1, "contrast": 0.9, "crop_frac": 0.05, "jpeg_quality": 70, "resize_scale": 0.8}'
    return df.iloc[:36], df.iloc[36:48], df.iloc[48:]


def run(multilabel, tmp_path, seed=0):
    rng = np.random.default_rng(0)
    cache = tiny(60, not multilabel, rng)
    tr, va, te = frames(multilabel, rng)
    r = Recipe(arch="resnet18", multilabel=multilabel, n_out=2 if multilabel else 3, pretrained=False,
               batch_size=8, max_epochs=2, patience=1, workers=0)
    return train_and_predict(r, seed, tr, va, te, cache, ["A", "B"], tmp_path / "ck.pt", log=lambda *_: None), te


def test_multilabel_shapes_and_probabilities(tmp_path):
    out, te = run(True, tmp_path)
    assert out["test_probs"].shape == (len(te), 2)
    assert ((out["test_probs"] >= 0) & (out["test_probs"] <= 1)).all()


def test_multiclass_probabilities_sum_to_one(tmp_path):
    out, te = run(False, tmp_path)
    assert np.allclose(out["test_probs"].sum(1), 1, atol=1e-2)


def test_same_seed_is_reproducible_on_cpu(tmp_path):
    a, _ = run(True, tmp_path / "a" if (tmp_path / "a").mkdir() is None else tmp_path, seed=3)
    (tmp_path / "b").mkdir()
    b, _ = run(True, tmp_path / "b", seed=3)
    assert np.allclose(a["test_probs"], b["test_probs"], atol=1e-5)
