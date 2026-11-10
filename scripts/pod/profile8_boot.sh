#!/bin/bash
# Paper 3 timing test 8: where does SelfClean's training epoch spend its time? NIH, 600 images, 1 epoch,
# 224 px cache, 1 thread/worker, 24 workers, fresh work_dir. cProfile of the main process plus py-spy
# stack dumps (main and workers) during the epoch. Not reportable.
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code8.tar.gz
GOT=$(sha256sum $L/p3_code8.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code8.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
$P/sc311/bin/python -m pip --version >/dev/null 2>&1 || true
VIRTUAL_ENV=$P/sc311 uv pip install -q py-spy >> $L/pip8.log 2>&1 || (pip install -q uv >> $L/pip8.log 2>&1 && VIRTUAL_ENV=$P/sc311 uv pip install -q py-spy >> $L/pip8.log 2>&1)
SPY=$P/sc311/bin/py-spy; [ -x $SPY ] && echo "P3BOOT py-spy ok" || echo "P3BOOT py-spy missing"
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
$P/sc311/bin/python -m cProfile -o $L/p8.prof scripts/timing_test.py --task selfclean --dataset nih --csv "$CSV" \
  --images "$IMGROOT" --cache-dir $P/cache --selfclean-sample 600 --selfclean-epochs 1 --workers 24 --out $P/timing > $L/p8.log 2>&1 &
PID=$!
for T in 60 110 160; do
  sleep $(( T - ${LAST:-0} )); LAST=$T
  echo "P3SPY t=${T}s gpu=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits)% progress=$(grep -o 'Epoch: 1[^|]*|[^]]*]' $L/p8.log | tail -1 | cut -c1-120)"
  if [ -x $SPY ]; then
    timeout 60 $SPY dump --pid $PID --subprocesses --nonblocking 2>&1 | grep -vE '^\s*$' | head -120 | sed "s/^/P3SPY  /"
  fi
done
wait $PID; echo "P3BOOT run exit $?"; grep TIMING_RESULT $L/p8.log | tail -1
$P/sc311/bin/python - <<'PY'
import pstats
s = pstats.Stats("/workspace/p3/logs/p8.prof")
s.sort_stats("cumulative").print_stats(35)
s.sort_stats("tottime").print_stats(20)
PY
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
