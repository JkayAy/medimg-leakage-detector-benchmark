#!/bin/bash
# Paper 3 pod bootstrap: clone the exact commit with a read-only GitHub token from a RunPod secret,
# verify it, then run the task script from that commit. The token is never printed or written to disk.
# Env: P3_GH_TOKEN (RunPod secret p3_github_ro), P3_COMMIT (full SHA), P3_TASK (script under scripts/pod/).
set -u
mkdir -p /workspace/p3/logs
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?} task=${P3_TASK:-?}"
[ -n "${P3_GH_TOKEN:-}" ] || { echo "P3BOOT_FAIL no token (RunPod secret p3_github_ro missing)"; exit 1; }
R=/opt/p3repo; rm -rf $R
H="Authorization: Basic $(printf 'x-access-token:%s' "$P3_GH_TOKEN" | base64 -w0)"
git -c http.extraheader="$H" clone -q https://github.com/JkayAy/medimg-leakage-detector-benchmark.git $R \
  || { echo "P3BOOT_FAIL clone"; exit 1; }
unset H P3_GH_TOKEN
cd $R && git checkout -q "$P3_COMMIT" || { echo "P3BOOT_FAIL checkout $P3_COMMIT"; exit 1; }
[ "$(git rev-parse HEAD)" = "$P3_COMMIT" ] || { echo "P3BOOT_FAIL commit mismatch"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "P3BOOT_FAIL dirty tree"; exit 1; }
echo "P3BOOT verified commit $(git rev-parse HEAD)"
exec bash scripts/pod/${P3_TASK}.sh
