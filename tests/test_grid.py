import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from grid_plan import plan  # noqa: E402
from grid_worker import Queue  # noqa: E402


def test_plan_matches_prereg_v06():
    d = plan("nih")
    main = d[d["threshold_mode"] == "calibrated"]
    conds = main.drop_duplicates(["leak_type", "rate", "detector"])
    assert len(conds) == 118                          # 1 + 12 uncleaned + 7 x 3 x 5
    prim = main[main["primary"]].drop_duplicates(["leak_type", "rate", "detector"])
    assert len(prim) == 13
    assert set(main.loc[main["primary"], "seed"]) == set(range(10))
    assert set(main.loc[~main["primary"], "seed"]) == set(range(5))
    assert len(main) == 118 * 5 + 13 * 5 == 655
    sens = d[d["threshold_mode"] == "default"]
    assert set(sens["detector"]) == {"cleanvision", "fastdup"} and len(sens) == 150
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
