import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from grid_plan import plan  # noqa: E402
from grid_worker import Queue  # noqa: E402


def test_plan_matches_prereg_v07():
    d = plan("nih")
    conds = d.drop_duplicates(["leak_type", "rate", "label"])
    assert len(conds) == 1 + 12 + 30 + 16 + 8 + 48 + 10 == 125
    prim = d[d["primary"]].drop_duplicates(["leak_type", "rate", "label"])
    assert len(prim) == 1 + 4 * 5                      # reference + Type 3 x 4 rates x (none, 2 detectors, 2 controls)
    assert set(d.loc[d["primary"], "seed"]) == set(range(10))
    assert set(d.loc[~d["primary"], "seed"]) == set(range(5))
    assert len(d) == 125 * 5 + 21 * 5 == 730
    assert set(d.loc[d["leak_type"] == 2, "seed"]) == set(range(5))
    bud = d[d["threshold_mode"] == "budget"]
    assert set(bud["detector"]) >= {"random", "cleanlab", "selfclean"} and set(bud["leak_type"]) == {3}
    assert set(d.loc[d["detector"].isin(["random", "cleanlab"]), "threshold_mode"]) == {"budget"}
    sens = d[d["threshold_mode"] == "default"]
    assert set(sens["detector"]) == {"cleanvision", "fastdup"} and len(sens) == 50
    t12 = d[d["leak_type"].isin([1, 2]) & (d["detector"] != "none")]
    assert set(t12["detector"]) == {"hash_baseline", "selfclean"}
    assert d["task_id"].is_unique
    assert list(d["tier"]) == sorted(d["tier"])        # primary work first


def test_queue_claim_is_exclusive_and_stale_claims_are_retired(tmp_path):
    q1, q2 = Queue(tmp_path, stale_min=0.01, max_attempts=2), Queue(tmp_path, stale_min=0.01, max_attempts=2)
    assert q1.try_claim("t1")
    q2.stale_s = 3600
    assert not q2.try_claim("t1")                      # fresh claim held by q1
    old = time.time() - 120
    os.utime(tmp_path / "claims" / "t1" / "heartbeat", (old, old))
    q2.stale_s = 1
    assert q2.try_claim("t1")                          # stale claim retired and re-claimed
    (tmp_path / "done" / "t2.json").write_text("{}")
    assert not q1.try_claim("t2") and not (tmp_path / "claims" / "t2").exists()


def test_worker_command_carries_mode_arguments(tmp_path):
    import argparse
    from grid_worker import command
    d = plan("ham")
    d.to_csv(tmp_path / "p.csv", index=False)
    import pandas as pd
    d = pd.read_csv(tmp_path / "p.csv", keep_default_na=False, na_values={"budget_mult": [""]})
    a = argparse.Namespace(cache_dir="c", out="o", stage="gridtest", workers=0, n_boot=10, smoke=False)
    rows = {t.label: t for t in d.itertuples()}
    assert "--budget-mult=0.5" in command(rows["random@budget0.5"], a)
    assert "--matched=selfclean" in command(rows["random_removal@selfclean"], a)
    c = command(rows["none"], a)
    assert not any(x.startswith("--budget") or x.startswith("--matched") for x in c)
