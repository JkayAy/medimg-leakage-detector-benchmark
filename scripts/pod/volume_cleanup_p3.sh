#!/bin/bash
# Paper 3: free space on the shared volume by removing only Paper 3's own obsolete files (11 Nov 2026):
#  - /workspace/p3/sc311: SelfClean venv from timing tests (environments now live on local disk)
#  - /workspace/p3/timing/selfclean_work: SelfClean work dirs from timing tests (timing JSONs are kept)
set -u
say() { echo "P3CLEAN $(date -u +%H:%M:%S) $*"; }
for d in /workspace/p3/sc311 /workspace/p3/timing/selfclean_work; do
  [ -e "$d" ] || { say "absent $d"; continue; }
  s=$(du -s --block-size=1M "$d" | cut -f1); rm -rf "$d" && say "removed $d (${s} MB)"
done
exec bash /opt/p3repo/scripts/pod/external_setup.sh
