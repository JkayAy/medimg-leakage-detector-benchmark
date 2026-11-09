#!/bin/bash
# Paper 3 timing test 7: profile SelfClean throughput (CPU vs GPU bound). NIH, 600-image sample, 1 epoch,
# fresh work_dir per run. Variants: baseline; 1 thread per worker; + 224 px cache; + 24 workers (RTX PRO 4500, 28 vCPU). Not reportable.
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?} nproc=$(nproc)"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code7.tar.gz
GOT=$(sha256sum $L/p3_code7.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code7.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
run() { # name workers threads cacheflag
  local N=$1 W=$2 T=$3 CF=$4
  nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 2 > $L/p7_${N}_gpu.txt &
  local G=$!
  vmstat 2 > $L/p7_${N}_cpu.txt &
  local V=$!
  if [ "$T" = default ]; then unset OMP_NUM_THREADS MKL_NUM_THREADS; else export OMP_NUM_THREADS=$T MKL_NUM_THREADS=$T; fi
  timeout 1800 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset nih --csv "$CSV" --images "$IMGROOT" $CF \
    --selfclean-sample 600 --selfclean-epochs 1 --workers $W --out $P/timing > $L/p7_$N.log 2>&1
  local RC=$?; kill $G $V 2>/dev/null
  GPU=$(awk '{s+=$1;n++} END{if(n) printf "%.0f", s/n}' $L/p7_${N}_gpu.txt)
  CPU=$(awk 'NR>2{us+=$13;sy+=$14;id+=$15;n++} END{if(n) printf "us=%.0f sy=%.0f idle=%.0f", us/n, sy/n, id/n}' $L/p7_${N}_cpu.txt)
  EP=$(grep -o '[0-9.]*s/it' $L/p7_$N.log | tail -1)
  echo "P3PROF $N workers=$W threads=$T $CF exit=$RC gpu_util_mean=$GPU cpu[$CPU] epoch_rate=$EP $(grep TIMING_RESULT $L/p7_$N.log | tail -1)"
}
run A_baseline 10 default ""
run B_1thread 10 1 ""
run C_1thread_cache 10 1 "--cache-dir $P/cache"
run D_1thread_cache_w24 24 1 "--cache-dir $P/cache"
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
