"""Run IDs and log rows stay unique and complete when several processes log into one directory."""
import csv
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def _log_runs(args):
    log_dir, n = args
    import os
    os.environ["P3_COMMIT"] = "testcommit"
    from medimg_leakage.runlog import Run
    ids = []
    for i in range(n):
        with Run(log_dir, "ham", {"i": i}, 0, "m", "mh", "sh") as r:
            ids.append(r.run_id)
    return ids


def test_parallel_run_ids_unique_and_logged(tmp_path):
    with get_context("spawn").Pool(4) as pool:
        out = pool.map(_log_runs, [(str(tmp_path), 6)] * 4)
    ids = [i for part in out for i in part]
    assert len(ids) == 24 and len(set(ids)) == 24
    with (tmp_path / "run_log.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert sorted(r["run_id"] for r in rows) == sorted(ids)
    assert all(r["status"] == "success" for r in rows)


def _bump(args):
    path, n = args
    from medimg_leakage.experiment import ScoreStore
    import os
    for i in range(n):
        s = ScoreStore(Path(path))
        s.d[f"{os.getpid()}-{i}"] = float(i)
        s.save()


def test_score_store_merges_parallel_saves(tmp_path):
    p = tmp_path / "scores.json"
    with get_context("spawn").Pool(4) as pool:
        pool.map(_bump, [(str(p), 10)] * 4)
    import json
    assert len(json.loads(p.read_text())) == 40
