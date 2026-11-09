import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.runlog import FIELDS, Run, config_hash, next_run_id  # noqa: E402


def make(tmp_path, monkeypatch, **kw):
    monkeypatch.setenv("P3_COMMIT", "abc123 extra")
    return Run(tmp_path, "nih", {"lr": 1e-4, "b": [1, 2]}, seed=0, model="densenet121", manifest_hash="m",
               split_hash="s", **kw)


def test_ids_increment_and_rows_logged(tmp_path, monkeypatch):
    with make(tmp_path, monkeypatch) as r1:
        r1.write_metrics({"auroc": 0.5})
    with make(tmp_path, monkeypatch) as r2:
        pass
    assert r1.run_id.endswith("-001") and r2.run_id.endswith("-002")
    rows = list(csv.DictReader((tmp_path / "run_log.csv").open()))
    assert [r["status"] for r in rows] == ["success", "success"]
    assert list(rows[0].keys()) == FIELDS and rows[0]["git_commit"] == "abc123"


def test_failed_run_is_logged_not_dropped(tmp_path, monkeypatch):
    with pytest.raises(ZeroDivisionError):
        with make(tmp_path, monkeypatch):
            1 / 0
    row = next(csv.DictReader((tmp_path / "run_log.csv").open()))
    assert row["status"] == "failed" and "ZeroDivisionError" in row["notes"]


def test_config_hash_order_independent():
    assert config_hash({"a": 1, "b": 2}) == config_hash({"b": 2, "a": 1})


def test_next_run_id_format(tmp_path):
    rid = next_run_id(tmp_path / "none.csv", datetime(2026, 11, 9, tzinfo=timezone.utc))
    assert rid == "P3-20261109-001"
