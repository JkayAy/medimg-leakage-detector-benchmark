"""Run logging per the programme evaluation protocol, section 9 (fields in registers/run_log_schema.csv).

Run IDs are P3-YYYYMMDD-NNN, NNN counting up within a UTC day in the given log. Every run, including
failed and aborted ones, is appended to the log; nothing is silently dropped (protocol section 3).

Several pods may log into the same directory on the network volume. An ID is claimed by creating its run
directory (atomic mkdir), so two processes never get the same ID; CSV appends are made under a lock.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .volume_lock import locked

FIELDS = ["run_id", "paper", "dataset", "manifest_hash", "split_hash", "git_commit", "config_hash", "config",
          "seed", "model", "hardware", "lockfile_hash", "started", "finished", "metrics_path", "status", "notes"]
STATUSES = ("running", "success", "failed", "aborted")


def config_hash(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, default=str).encode()).hexdigest()


def file_sha256(path: str | Path | None) -> str:
    if not path or not Path(path).is_file():
        return ""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_state(repo: str | Path) -> tuple[str, bool]:
    """(commit, clean). On a pod the code arrives as an archive: P3_COMMIT is used and treated as clean,
    because the boot script has already verified the archive's SHA-256."""
    if os.environ.get("P3_COMMIT"):
        return os.environ["P3_COMMIT"].split()[0], True
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout
        return c, dirty.strip() == ""
    except FileNotFoundError:
        return "", False


def hardware() -> str:
    info = {"python": platform.python_version()}
    try:
        import torch
        info |= {"torch": torch.__version__, "cuda": torch.version.cuda,
                 "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"}
    except ImportError:
        pass
    try:
        info["driver"] = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                                        capture_output=True, text=True, timeout=10).stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        info["driver"] = ""
    return json.dumps(info, sort_keys=True)


def next_run_id(log_csv: str | Path, now: datetime | None = None) -> str:
    """Next free ID for the UTC day, counting IDs in the CSV log and run directories beside it."""
    day = (now or datetime.now(timezone.utc)).strftime("%Y%m%d")
    n = 0
    p = Path(log_csv)
    pat = re.compile(rf"^P3-{day}-(\d{{3,}})$")
    if p.is_file():
        with p.open() as f:
            for row in csv.DictReader(f):
                m = pat.match(row.get("run_id", ""))
                if m:
                    n = max(n, int(m.group(1)))
    if p.parent.is_dir():
        for d in p.parent.iterdir():
            m = pat.match(d.name)
            if m and d.is_dir():
                n = max(n, int(m.group(1)))
    return f"P3-{day}-{n + 1:03d}"


def claim_run_dir(log_dir: Path, attempts: int = 1000) -> tuple[str, Path]:
    """Allocate an ID by creating its directory; retries if another process got there first."""
    log_dir.mkdir(parents=True, exist_ok=True)
    for _ in range(attempts):
        rid = next_run_id(log_dir / "run_log.csv")
        d = log_dir / rid
        try:
            d.mkdir()
            return rid, d
        except FileExistsError:
            continue
    raise RuntimeError("could not allocate a run ID")


class Run:
    """Context manager: allocates an ID, writes runs/<id>/run.json, appends the final row to the CSV log."""

    def __init__(self, log_dir: str | Path, dataset: str, config: dict, seed: int, model: str,
                 manifest_hash: str, split_hash: str, repo: str | Path = ".", lockfile: str | Path | None = None,
                 require_clean: bool = True):
        self.log_dir = Path(log_dir)
        self.log_csv = self.log_dir / "run_log.csv"
        commit, clean = git_state(repo)
        if require_clean and not clean:
            raise RuntimeError("working tree is not clean; commit before a logged run (protocol section 9)")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.row = {k: "" for k in FIELDS}
        self.row |= {"run_id": "", "paper": "P3", "dataset": dataset,
                     "manifest_hash": manifest_hash, "split_hash": split_hash, "git_commit": commit,
                     "config_hash": config_hash(config), "config": json.dumps(config, sort_keys=True, default=str),
                     "seed": seed, "model": model, "hardware": hardware(), "lockfile_hash": file_sha256(lockfile),
                     "status": "running"}
        self.row["run_id"], self.dir = claim_run_dir(self.log_dir)
        self.metrics_path = self.dir / "metrics.json"

    @property
    def run_id(self) -> str:
        return self.row["run_id"]

    def __enter__(self) -> "Run":
        self.row["started"] = datetime.now(timezone.utc).isoformat()
        self._write_json()
        return self

    def write_metrics(self, metrics: dict) -> None:
        self.metrics_path.write_text(json.dumps(metrics, indent=2, sort_keys=True, default=str))
        self.row["metrics_path"] = str(self.metrics_path)

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.row["finished"] = datetime.now(timezone.utc).isoformat()
        if exc_type is None:
            self.row["status"] = "success"
        else:
            self.row["status"] = "aborted" if exc_type is KeyboardInterrupt else "failed"
            self.row["notes"] = (self.row["notes"] + f" {exc_type.__name__}: {exc}").strip()[:500]
        self._write_json()
        with locked(self.log_csv):
            new = not self.log_csv.is_file()
            with self.log_csv.open("a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                if new:
                    w.writeheader()
                w.writerow(self.row)
                f.flush()
                os.fsync(f.fileno())
        return False  # never swallow the exception

    def _write_json(self) -> None:
        (self.dir / "run.json").write_text(json.dumps(self.row, indent=2, sort_keys=True))
