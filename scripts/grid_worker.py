"""Paper 3 grid worker: claim tasks from a shared queue on the network volume and run them one at a time.

Several pods can run this against the same plan. A task is claimed by creating queue/<ds>/claims/<task_id>
(atomic mkdir); the claim holds a heartbeat file touched every 60 s. A claim whose heartbeat is older than
--stale-min (a pod that died) is retired and the task becomes claimable again. A finished task gets
queue/<ds>/done/<task_id>.json with its run ID; a failed attempt is recorded under queue/<ds>/failed/ and
retried at most --max-attempts times in total. Every run is logged by run_condition.py, failures included.

--stage grid is refused unless docs/prereg/FROZEN.md exists in this commit: grid runs are reportable only
after the pre-registration is frozen. Use --stage gridtest for pre-freeze checks (marked NOT REPORTABLE).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from medimg_leakage.volume_lock import atomic_write_text  # noqa: E402


def say(*a):
    print("P3GRID", datetime.now(timezone.utc).strftime("%H:%M:%S"), *a, flush=True)


class Queue:
    def __init__(self, root: Path, stale_min: float, max_attempts: int):
        self.claims, self.done, self.failed = root / "claims", root / "done", root / "failed"
        for d in (self.claims, self.done, self.failed):
            d.mkdir(parents=True, exist_ok=True)
        self.stale_s, self.max_attempts = stale_min * 60, max_attempts
        self.me = f"{os.environ.get('RUNPOD_POD_ID', socket.gethostname())}:{os.getpid()}"

    def is_done(self, tid):
        return (self.done / f"{tid}.json").is_file()

    def attempts(self, tid):
        return len(list(self.failed.glob(f"{tid}.*.json")))

    def try_claim(self, tid) -> bool:
        c = self.claims / tid
        try:
            c.mkdir()
        except FileExistsError:
            hb = c / "heartbeat"
            try:
                age = time.time() - (hb if hb.exists() else c).stat().st_mtime
            except FileNotFoundError:
                return False
            if age < self.stale_s:
                return False
            try:  # retire the stale claim atomically; only one worker wins the rename
                c.rename(self.claims / f"{tid}.stale.{int(time.time())}")
            except (FileNotFoundError, OSError):
                return False
            say("retired stale claim", tid)
            return self.try_claim(tid)
        (c / "owner").write_text(self.me)
        (c / "heartbeat").touch()
        if self.is_done(tid):  # finished by someone between our check and the claim
            shutil.rmtree(c, ignore_errors=True)
            return False
        return True

    def release(self, tid):
        shutil.rmtree(self.claims / tid, ignore_errors=True)


def heartbeat(path: Path, stop: threading.Event):
    while not stop.wait(60):
        try:
            path.touch()
        except FileNotFoundError:
            return


def command(t, a) -> list[str]:
    return [sys.executable, str(REPO / "scripts" / "run_condition.py"), "--dataset", t.dataset,
            "--cache-dir", a.cache_dir, "--out", a.out, "--leak-type", str(int(t.leak_type)),
            "--rate", f"{float(t.rate):g}", "--detector", t.detector, "--seed", str(int(t.seed)),
            "--threshold-mode", t.threshold_mode, "--stage", a.stage, "--workers", str(a.workers),
            "--n-boot", str(a.n_boot)] + (["--smoke", "--allow-dirty"] if a.smoke else []) \
        + ([f"--budget-mult={float(t.budget_mult):g}"] if t.threshold_mode == "budget" else []) \
        + ([f"--matched={t.matched}"] if t.detector == "random_removal" else [])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True, help="grid output root (shared by all pods)")
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--stage", choices=["grid", "gridtest"], required=True)
    ap.add_argument("--tiers", default="0,1,2,3")
    ap.add_argument("--max-tasks", type=int, default=0, help="stop after this many tasks (0 = no limit)")
    ap.add_argument("--max-attempts", type=int, default=2)
    ap.add_argument("--stale-min", type=float, default=20)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--smoke", action="store_true", help="code tests only (random-weight tiny model)")
    ap.add_argument("--sample-modes", action="store_true",
                    help="gridtest only: one seed-0 task per (type, cleaning mode, scorer), highest rate first")
    ap.add_argument("--wait-setup-min", type=float, default=240, help="wait this long for <out>/<ds>/SETUP_DONE")
    a = ap.parse_args()

    if a.smoke and a.stage == "grid":
        raise SystemExit("--smoke is for gridtest only")
    if a.stage == "grid" and not (REPO / "docs" / "prereg" / "FROZEN.md").is_file():
        raise SystemExit("refusing --stage grid: docs/prereg/FROZEN.md is not in this commit (prereg not frozen)")
    plan = pd.read_csv(a.plan, keep_default_na=False, na_values={"budget_mult": [""]})
    plan = plan[plan["tier"].isin([int(x) for x in a.tiers.split(",")])]
    if a.sample_modes:
        if a.stage == "grid":
            raise SystemExit("--sample-modes is for gridtest only")
        plan = plan[plan["seed"] == 0].sort_values("rate", ascending=False, kind="stable") \
            .drop_duplicates(["leak_type", "threshold_mode", "detector", "matched"]).sort_values("tier", kind="stable")
    ds = plan["dataset"].iloc[0]
    setup = Path(a.out) / ds / "SETUP_DONE"
    t0 = time.monotonic()
    while not setup.is_file():
        if time.monotonic() - t0 > a.wait_setup_min * 60:
            raise SystemExit(f"{setup} not found after {a.wait_setup_min} min")
        time.sleep(30)
    q = Queue(Path(a.out) / "queue" / ds, a.stale_min, a.max_attempts)
    say("start", q.me, ds, a.stage, f"{len(plan)} tasks in tiers {a.tiers}")
    n_run = 0
    while True:
        progressed = False
        for t in plan.itertuples():
            if a.max_tasks and n_run >= a.max_tasks:
                break
            if q.is_done(t.task_id) or q.attempts(t.task_id) >= a.max_attempts or not q.try_claim(t.task_id):
                continue
            progressed, n_run = True, n_run + 1
            stop = threading.Event()
            threading.Thread(target=heartbeat, args=(q.claims / t.task_id / "heartbeat", stop), daemon=True).start()
            log = Path(a.out) / "logs" / "worker" / f"{t.task_id}.{int(time.time())}.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            s0 = time.time()
            with log.open("w") as f:
                rc = subprocess.run(command(t, a), stdout=f, stderr=subprocess.STDOUT, cwd=REPO).returncode
            stop.set()
            text = log.read_text(errors="replace").replace("\r", "\n")
            m = re.findall(r"^P3RUN (P3-\d{8}-\d+) .*$", text, flags=re.M)
            rec = {"task_id": t.task_id, "key": t.key, "returncode": rc, "run_id": m[-1] if m else "",
                   "seconds": round(time.time() - s0, 1), "worker": q.me, "log": str(log),
                   "finished": datetime.now(timezone.utc).isoformat()}
            if rc == 0 and m:
                atomic_write_text(q.done / f"{t.task_id}.json", json.dumps(rec))
                say("done", t.key, rec["run_id"], f"{rec['seconds']}s")
            else:
                n = q.attempts(t.task_id) + 1
                atomic_write_text(q.failed / f"{t.task_id}.{n}.json", json.dumps(rec))
                tail = " | ".join(text.strip().splitlines()[-3:])[-400:]
                say("FAILED", t.key, f"rc={rc} attempt={n}", tail)
            q.release(t.task_id)
            break  # rescan from the top so higher tiers freed by stale claims come first
        if a.max_tasks and n_run >= a.max_tasks:
            break
        if not progressed:
            break
    left = sum(1 for t in plan.itertuples() if not q.is_done(t.task_id) and q.attempts(t.task_id) < a.max_attempts)
    say("exit", q.me, f"ran {n_run}", f"{left} not done in these tiers (claimed elsewhere, or failed)")


if __name__ == "__main__":
    main()
