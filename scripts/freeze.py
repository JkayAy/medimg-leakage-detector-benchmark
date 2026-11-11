"""Write docs/prereg/FROZEN.md (prereg section 6). Run only on the author's instruction to freeze.

  python scripts/freeze.py --prereg docs/prereg/prereg_v0.8.md --author "Ayodele Kolawole"

Records the date, the commit the hashes were taken from (HEAD, which must be clean), and SHA-256 of the
pre-registration note, analysis/analyze.py, and every file under src/medimg_leakage/ and scripts/.
Commit FROZEN.md on its own afterwards; grid runs are refused by the code until it exists.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--author", required=True)
    a = ap.parse_args()
    out = REPO / "docs" / "prereg" / "FROZEN.md"
    if out.exists():
        raise SystemExit("already frozen; changes after freezing go in deviations_log.md")
    if subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout.strip():
        raise SystemExit("working tree is not clean; commit first")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    files = [Path(a.prereg), Path("analysis/analyze.py")]
    files += sorted(p.relative_to(REPO) for d in ("src/medimg_leakage", "scripts") for p in (REPO / d).rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts)
    lines = [f"# Pre-registration frozen ({datetime.now(timezone.utc).date().isoformat()})", "",
             f"Frozen by: {a.author}. Note: `{a.prereg}`. Hashes taken at commit `{head}`.",
             "Any later change to a file below is a deviation and is recorded in `deviations_log.md` first.", "",
             "| File | SHA-256 |", "| --- | --- |"]
    lines += [f"| `{f}` | `{sha(REPO / f)}` |" for f in files]
    out.write_text("\n".join(lines) + "\n")
    print(f"FROZEN.md written: {len(files)} files at {head[:12]}")


if __name__ == "__main__":
    main()
