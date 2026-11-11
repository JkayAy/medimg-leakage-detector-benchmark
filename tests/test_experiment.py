"""End-to-end smoke test of one-condition runs on a synthetic NIH-like dataset (CPU, random weights)."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.condition import Condition  # noqa: E402
from medimg_leakage.data import NIH_LABELS  # noqa: E402
from medimg_leakage.detectors.hashing import HashBaseline  # noqa: E402
from medimg_leakage.experiment import (ScoreStore, calibrate_detector, get_split, live_score_fn,  # noqa: E402
                                       lookup_for, run_condition)
from medimg_leakage.inject import inject  # noqa: E402
from medimg_leakage.train import Recipe  # noqa: E402


@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    rng = np.random.default_rng(0)
    rows, imgs = [], []
    for g in range(160):
        base = rng.integers(0, 256, (6, 6), dtype=np.uint8)
        for j in range(int(rng.integers(1, 5))):
            noisy = np.clip(base.astype(int) + rng.integers(-20, 21, base.shape), 0, 255).astype(np.uint8)
            imgs.append(np.asarray(Image.fromarray(noisy).resize((32, 32), Image.BICUBIC)))
            r = {"Image Index": f"{g:05d}_{j:03d}.png", "group_id": g, "cache_row": len(imgs) - 1,
                 "sex": "M" if g % 2 else "F", "Patient Age": int(rng.integers(5, 90))}
            r |= {lab: int(rng.random() < 0.3) for lab in NIH_LABELS}
            rows.append(r)
    df = pd.DataFrame(rows)
    df["age_band"] = pd.cut(df["Patient Age"], [0, 18, 40, 60, 80, 200], right=False).astype(str)
    return df, np.stack(imgs), tmp_path_factory.mktemp("exp")


def test_one_condition_end_to_end_with_reuse(synth, monkeypatch):
    df, cache, tmp = synth
    monkeypatch.setenv("P3_COMMIT", "testcommit")
    import medimg_leakage.experiment as ex
    monkeypatch.setattr(ex, "EXCLUSIONS", tmp / "no_exclusions.csv")  # the real list names real NIH images
    monkeypatch.setattr(ex, "MIN_POS", 2)  # synthetic T is tiny; the real rule is 50 positives
    monkeypatch.setattr(ex, "SUB_MIN_POS", 1)
    work, logs = tmp / "nih", tmp / "runs"
    recipe = Recipe(arch="resnet18", multilabel=True, n_out=14, pretrained=False, batch_size=16,
                    max_epochs=1, patience=1, workers=0)
    parts, _ = get_split(df, "nih", work)
    # threshold for the hash baseline from the calibration split only
    cal_frames = [inject(parts["train"], parts["calib_T"], parts["calib_P"], t, 0.10, 20261108, "Image Index")
                  for t in (1, 2, 3)]
    cal_fn = live_score_fn(HashBaseline(), cache, lookup_for(cal_frames, "Image Index"), parts["calib_T"])
    thr = calibrate_detector("hash_baseline", df, "nih", work, cal_fn)["threshold"]
    test_frames = [inject(parts["train"], parts["test_T"], parts["test_P"], 3, 0.10, 0, "Image Index")]
    fn = live_score_fn(HashBaseline(), cache, lookup_for(test_frames, "Image Index"), parts["test_T"])
    kw = dict(df=df, cache=cache, work=work, run_log_dir=logs, recipe=recipe, n_boot=50,
              require_clean=True, log=lambda *_: None)
    ref = run_condition(Condition("nih", 0, 0.0, "none", 0), **kw)
    leak = run_condition(Condition("nih", 3, 0.10, "none", 0), **kw)
    clean = run_condition(Condition("nih", 3, 0.10, "hash_baseline", 0), score_fns={"hash_baseline": fn},
                          thresholds={"hash_baseline": thr},
                          score_stores={"hash_baseline": ScoreStore(work / "scores" / "hash_baseline_T.json")}, **kw)
    again = run_condition(Condition("nih", 1, 0.0, "none", 0), **kw)  # same training set as reference
    assert "reused_from" in again["metrics"] and again["metrics"]["reused_from"] == ref["run_id"]
    assert leak["metrics"]["condition_record"]["injected"] > 0
    det = clean["metrics"]["condition_record"]["detector"]
    assert 0 <= det["recall"] <= 1 and "test" in clean["metrics"]
    t = ref["metrics"]["test"]
    assert t["macro_auroc"]["lo"] <= t["macro_auroc"]["point"] <= t["macro_auroc"]["hi"]
    assert any(k.startswith("sex=") for k in t["subgroups"])
    rows = list(csv.DictReader((logs / "run_log.csv").open()))
    assert [r["status"] for r in rows] == ["success"] * 4 and len({r["run_id"] for r in rows}) == 4
    assert (work / "scores" / "hash_baseline_T.json").is_file()
    cl = json.loads((Path(leak["metrics"]["test_probs_path"]).parent / "cleaning.json").read_text())
    assert len(cl["leak_groups"]) == leak["metrics"]["condition_record"]["n_leak_groups"] > 0
