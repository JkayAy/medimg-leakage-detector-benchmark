"""Cross-process, cross-pod locking on the shared network volume.

Several grid pods write the same run log, reuse index and score caches. os.mkdir is atomic on POSIX file
systems including the network volume, so a lock is a directory: whoever creates it holds it. A lock older
than `stale_s` (a crashed holder) is broken. Writes go to a per-process temporary file and are renamed
into place, so a reader never sees a half-written file.
"""
from __future__ import annotations

import os
import socket
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def locked(path: str | Path, stale_s: float = 300.0, poll_s: float = 0.05, timeout_s: float = 600.0):
    lock = Path(str(path) + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale_s:
                    lock.rmdir()  # holder crashed; break the lock
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() - t0 > timeout_s:
                raise TimeoutError(f"could not acquire {lock} within {timeout_s} s")
            time.sleep(poll_s)
    try:
        yield
    finally:
        try:
            lock.rmdir()
        except FileNotFoundError:
            pass


def atomic_write_text(path: str | Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{socket.gethostname()}.{os.getpid()}.tmp")
    tmp.write_text(text)
    tmp.replace(path)
