"""Tests for the hash baseline and the pre-registered threshold rule (synthetic images only)."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.detectors.hashing import HashBaseline, min_hamming  # noqa: E402
from medimg_leakage.inject import apply_perturbation  # noqa: E402
from medimg_leakage.thresholds import average_precision, choose_threshold, pr_at  # noqa: E402


def smooth_image(seed, size=96):
    """Low-frequency random image so pHash is meaningful (pure noise has unstable hashes)."""
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 256, size=(8, 8), dtype=np.uint8)
    return np.asarray(Image.fromarray(small).resize((size, size), Image.BICUBIC))


def test_min_hamming_matches_bruteforce():
    rng = np.random.default_rng(0)
    q = rng.integers(0, 256, size=(37, 8), dtype=np.uint8)
    r = rng.integers(0, 256, size=(11, 8), dtype=np.uint8)
    brute = np.array([min(int(np.unpackbits(a ^ b).sum()) for b in r) for a in q])
    assert (min_hamming(q, r, chunk=5) == brute).all()


def test_hash_baseline_ranks_duplicates_above_unrelated():
    T = [smooth_image(i) for i in range(20)]
    exact = [T[i].copy() for i in range(5)]
    spec = {"jpeg_quality": 75, "resize_scale": 0.85, "crop_frac": 0.02, "brightness": 1.05, "contrast": 0.95}
    near = [np.asarray(apply_perturbation(Image.fromarray(T[i]), spec)) for i in range(5, 10)]
    clean = [smooth_image(1000 + i) for i in range(30)]
    s = HashBaseline().score(exact + near + clean, T)
    assert (s[:5] == 1.0).all()
    assert np.median(s[5:10]) > np.median(s[10:])


def test_threshold_rule_picks_max_recall_at_precision():
    scores = np.array([0.99, 0.98, 0.97, 0.96, 0.95, 0.90, 0.80, 0.70])
    leak = np.array([1, 1, 1, 0, 1, 1, 0, 0])
    r = choose_threshold(scores, leak, 0.8)
    p, rec, _ = pr_at(scores, leak, r["threshold"])
    assert not r["flag"] and p >= 0.8 and r["threshold"] == 0.90 and rec == 1.0


def test_threshold_rule_flags_when_unreachable():
    scores = np.array([0.9, 0.8, 0.7, 0.6])
    leak = np.array([0, 1, 0, 0])
    r = choose_threshold(scores, leak, 0.9)
    assert r["flag"] and r["precision"] == 0.5


def test_threshold_rule_handles_ties_as_one_cut():
    scores = np.array([1.0, 1.0, 1.0, 0.5])
    leak = np.array([1, 1, 0, 0])
    r = choose_threshold(scores, leak, 0.9)
    assert r["flag"]  # the tie block at 1.0 cannot be split, so precision 2/3 is the best available


def test_threshold_requires_leakage():
    with pytest.raises(ValueError):
        choose_threshold(np.array([0.1, 0.2]), np.array([0, 0]))


def test_average_precision_known_value():
    assert average_precision(np.array([0.9, 0.8, 0.7]), np.array([1, 0, 1])) == pytest.approx((1 + 2 / 3) / 2)


def test_max_cosine_and_phash_embedding():
    from medimg_leakage.detectors.embedding import PhashEmbedding, max_cosine

    rng = np.random.default_rng(0)
    r = rng.normal(size=(10, 16))
    q = np.vstack([r[:3] * 2.0, rng.normal(size=(5, 16))])
    s = max_cosine(q, r)
    assert np.allclose(s[:3], 1.0, atol=1e-5) and (s[3:] < 0.99).all()

    T = [smooth_image(i) for i in range(10)]
    fake = lambda arrs: np.stack([np.r_[a.mean(), a.std(), a[::8, ::8].ravel()[:6]] for a in arrs])  # noqa: E731
    d = PhashEmbedding(fake)
    sc = d.score([T[0].copy(), smooth_image(500)], T)
    assert sc[0] == 1.0 and sc[1] < 1.0


def test_cleanlab_control_flags_flipped_labels():
    from medimg_leakage.detectors.cleanlab_control import CleanlabControl

    rng = np.random.default_rng(0)
    n = 300
    y = rng.integers(0, 2, n)
    X = rng.normal(size=(n, 5)) + 3.0 * y[:, None]
    flipped = y.copy()
    flipped[:15] = 1 - flipped[:15]
    c = CleanlabControl(embed=lambda a: np.asarray(a), folds=5)
    s = c.score_labels(list(X), flipped, multilabel=False)
    assert s[:15].mean() > s[15:].mean() + 0.3
    Ym = np.stack([flipped, y], 1)
    sm = c.score_labels(list(X), Ym, multilabel=True)
    assert sm.shape == (n,) and sm[:15].mean() > sm[15:].mean()


def test_precomputed_score_fn_and_items(tmp_path):
    import json as _json

    import pandas as pd

    from medimg_leakage.detectors.precomputed import items_frame, load_embeddings, score_fn_from_embeddings

    f = pd.DataFrame({"image_id": ["a", "b", "b"], "cache_row": [0, 1, 1],
                      "perturb": ["", "", '{"x": 1}']})
    items = items_frame([f], "image_id")
    assert list(items["key"]) == ["a", "b", 'b|{"x": 1}']
    items.to_csv(tmp_path / "items.csv", index=False)
    emb = np.array([[1, 0], [0, 1], [0.1, 1]], dtype=np.float32)
    np.save(tmp_path / "e.npy", emb)
    E = load_embeddings(tmp_path / "items.csv", tmp_path / "e.npy")
    fn = score_fn_from_embeddings(E, ["b"])
    s = fn(["a", 'b|{"x": 1}'])
    assert s[0] < 0.1 and s[1] > 0.99
    (tmp_path / "e.json").write_text(_json.dumps({"keys_sha256": "wrong"}))
    with pytest.raises(ValueError):
        load_embeddings(tmp_path / "items.csv", tmp_path / "e.npy")


def test_cleanvision_detector_levels():
    pytest.importorskip("cleanvision")
    from medimg_leakage.detectors.cleanvision_det import CleanVisionDetector

    T = [smooth_image(i) for i in range(8)]
    exact = T[0].copy()
    clean = smooth_image(900)
    s = CleanVisionDetector().score([exact, clean], T)
    assert s[0] == 1.0 and s[1] == 0.0
