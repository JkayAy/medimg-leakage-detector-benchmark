"""analysis/analyze.py on a synthetic grid with known inflation."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "analysis"))
import analyze as an  # noqa: E402
from medimg_leakage.metrics import auroc  # noqa: E402


def test_weighted_auroc_matches_replication():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300).astype(float)
    s = np.round(rng.random(300) + 0.3 * y, 1)  # many ties
    ss = an.SortedScores(y, s)
    assert ss.auroc(np.ones((1, 300)))[0] == pytest.approx(auroc(y, s))
    w = rng.integers(0, 3, 300)
    rep = np.repeat(np.arange(300), w)
    assert ss.auroc(w[None, :].astype(float))[0] == pytest.approx(auroc(y[rep], s[rep]))


def test_holm():
    adj = an.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)


def _grid(tmp: Path, n_groups=400, per=2, seeds=10):
    rng = np.random.default_rng(1)
    n = n_groups * per
    T = pd.DataFrame({"image_id": [f"i{i}" for i in range(n)], "group_id": [f"g{i // per}" for i in range(n)],
                      "label": rng.integers(0, 7, n), "sex": rng.choice(["M", "F"], n),
                      "age_band": rng.choice(["18-39", "40-59"], n), "dataset": rng.choice(["a", "b"], n)})
    T.loc[:350, "label"] = np.arange(351) % 5  # every class gets >= 50 positives
    onehot = np.eye(7)[T["label"]]
    logs = tmp / "logs"
    logs.mkdir(parents=True)
    rows, k = [], 0
    groups = T["group_id"].unique()

    def add(t, r, det, s, bump, leak_groups, rec_extra=None):
        nonlocal k
        k += 1
        d = logs / f"run{k}"
        d.mkdir()
        noise = np.random.default_rng(1000 * s).normal(0, 1.0, onehot.shape)  # paired by seed
        exposed = T["group_id"].isin(leak_groups).to_numpy()[:, None]
        probs = 1 / (1 + np.exp(-(onehot * (1.0 + bump * exposed) + noise)))
        np.save(d / "test_probs.npy", probs)
        (d / "cleaning.json").write_text(json.dumps({"flagged_keys": [], "leak_groups": sorted(leak_groups),
                                                     "retained_leak_groups": sorted(leak_groups)}))
        rec = {"realised_rate": r, "exposure_fraction": len(leak_groups) / len(groups),
               "detector": {"recall": 0.0, "precision": float("nan"), "ap": 0.1, "flagged": 0}} | (rec_extra or {})
        (d / "metrics.json").write_text(json.dumps({"test_probs_path": str(d / "test_probs.npy"),
                                                    "condition_record": rec, "test_T_hash": ""}))
        cfg = {"stage": "grid", "condition": {"dataset": "ham", "leak_type": t, "rate": r, "detector": det, "seed": s}}
        rows.append({"run_id": f"P3-20270101-{k:03d}", "dataset": "ham", "status": "success", "config": json.dumps(cfg),
                     "metrics_path": str(d / "metrics.json")})

    for s in range(seeds):
        add(0, 0.0, "none", s, 0.0, [])
        for r in an.RATES:
            lg = list(np.random.default_rng(s).choice(groups, int(r * len(groups)) or 1, replace=False))
            add(3, r, "none", s, 3.0, lg)
            add(3, r, "hash_baseline", s, 3.0, lg)
            add(3, r, "selfclean", s, 0.0, lg, {"detector": {"recall": 1.0, "precision": 1.0, "ap": 0.9, "flagged": 1}})
        if s < 5:
            for d in an.CAL_DETECTORS:
                add(3, 0.0, d, s, 0.0, [])
            for r in (0.10, 0.25):
                lg = list(np.random.default_rng(s).choice(groups, int(r * len(groups)), replace=False))
                for m in (0.5, 1.0, 2.0):
                    rec = min(m, 1.0)
                    for d in ("selfclean", "random"):
                        rr = rec if d == "selfclean" else 0.1 * m
                        add(3, r, f"{d}@budget{m:g}", s, 3.0 * (1 - rr), lg,
                            {"detector": {"recall": rr, "precision": 1.0, "ap": 0.5, "flagged": 1}})
    pd.DataFrame(rows).to_csv(logs / "run_log.csv", index=False)
    return T


def test_analysis_detects_known_inflation_and_equivalence(tmp_path, monkeypatch):
    import medimg_leakage.experiment as ex
    monkeypatch.setattr(an, "SUB_MIN_POS", 5)  # synthetic subsets are small
    T = _grid(tmp_path)
    res = an.analyse(tmp_path, tmp_path, "ham", n_boot=200, T=T, jobs=2)
    h1 = res["H1"]
    assert h1["complete"] and h1["p_iut"] < 0.05
    assert all(v["estimate"] > 0 for v in h1["per_rate"].values())
    assert res["H2"]["estimate"] < 0 and res["H2"]["p_one_sided"] < 0.05
    assert res["exposed"]["t3|r0.1|none"]["estimate"] > res["cells"]["t3|r0.1|none"]["vs_reference"]["estimate"]
    assert all(v["equivalent"] for v in res["controls"]["rate0"].values())
    assert "sub:sex=M" in res["subgroups"]["t3|r0.1|none"]
    assert set(res["calibration"]["t3|r0.1|none"]) == {"ece", "brier"}
    assert res["H3"]["slope"]["estimate"] > 0 and res["H3"]["p_one_sided"] < 0.05
    holm = an.combine_holm([res])
    assert set(holm["raw"]) == {"ham:H1", "ham:H2", "ham:H3"}
