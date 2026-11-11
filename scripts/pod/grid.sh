#!/bin/bash
# Paper 3 grid pod. Several pods share one queue on the network volume.
# Env (set at pod creation):
#   P3_STAGE      grid (reportable; needs docs/prereg/FROZEN.md) or gridtest (pre-freeze check)
#   P3_OUT        output root on the volume, e.g. /workspace/p3/grid  (gridtest: /workspace/p3/gridtest)
#   P3_SETUP      datasets this pod prepares if not yet prepared, e.g. "ham" or "nih" or "" (none)
#   P3_DATASETS   datasets this pod then works on, in order, e.g. "ham nih"
#   P3_TIERS      tiers to work on (default 0,1,2,3,4);  P3_MAXTASKS  stop after N tasks per dataset (0 = all)
#   P3_SMOKE      1 = gridtest code check: tiny random-weight classifier, one task per cleaning mode
set -u
P=/workspace/p3; L=$P/logs; OUT=${P3_OUT:?}; STAGE=${P3_STAGE:?}; mkdir -p $L $OUT
POD=${RUNPOD_POD_ID:-pod}
say() { echo "P3GRIDPOD $(date -u +%H:%M:%S) $*"; }
cd /opt/p3repo || { echo "P3BOOT_FAIL repo"; exit 1; }
say "start pod=$POD stage=$STAGE setup='${P3_SETUP:-}' datasets='${P3_DATASETS:-}' commit=$P3_COMMIT $(nvidia-smi --query-gpu=name --format=csv,noheader)"
if [ "$STAGE" = grid ] && [ ! -f docs/prereg/FROZEN.md ]; then say "REFUSED: prereg not frozen in this commit"; exit 1; fi
SMOKE=""; [ "${P3_SMOKE:-0}" = 1 ] && { [ "$STAGE" = gridtest ] || { say "REFUSED: smoke is gridtest only"; exit 1; }; SMOKE="--smoke --sample-modes --n-boot 20"; }
pip install -q uv pandas pillow ImageHash==4.3.2 cleanvision==0.3.7 cleanlab==2.9.0 scikit-learn > $L/grid_pip_$POD.log 2>&1; say "main env exit $?"
step() { local name=$1; shift; local S=$(date +%s); "$@" > $L/grid_${name}_$POD.log 2>&1; local rc=$?
         say "$name exit=$rc secs=$(( $(date +%s) - S )) $(tr '\r' '\n' < $L/grid_${name}_$POD.log | grep -E '^(ITEMS|[A-Z]+_EMBED|P3CALIB)' | tail -1 | cut -c1-500)"; return $rc; }

for DS in ${P3_SETUP:-}; do
  W=$OUT/$DS; E=$W/emb
  [ -f $W/SETUP_DONE ] && { say "$DS setup already done"; continue; }
  mkdir -p $W && mkdir $W/SETUP_CLAIM 2>/dev/null || { say "$DS setup claimed by another pod"; continue; }
  echo $POD > $W/SETUP_CLAIM/owner
  if [ ! -x /opt/sc311/bin/python ]; then
    uv venv -q -p 3.11 /opt/sc311 && VIRTUAL_ENV=/opt/sc311 uv pip install -q selfclean==0.0.39 torch torchvision pandas pillow >> $L/grid_pip_$POD.log 2>&1; say "selfclean env exit $?"
    uv venv -q -p 3.11 /opt/fd311 && VIRTUAL_ENV=/opt/fd311 uv pip install -q fastdup==2.54 numpy pandas pillow >> $L/grid_pip_$POD.log 2>&1; say "fastdup env exit $?"
  fi
  mkdir -p $E/selfclean $E/fastdup $E/imagenet $E/linker
  ok=1
  step ${DS}_items python scripts/prepare_items.py --dataset $DS --cache-dir $P/cache --work $W --out $E/items || ok=0
  for X in selfclean fastdup imagenet linker; do cp $E/items/items.csv $E/$X/items.csv; done
  rm -rf /opt/scwork_$DS /opt/fdwork_$DS
  step ${DS}_selfclean /opt/sc311/bin/python scripts/selfclean_embed.py --cache $P/cache/${DS}_224.npy --fit-rows $E/items/fit_rows.csv \
       --items $E/selfclean/items.csv --work-dir /opt/scwork_$DS --out $E/selfclean/emb.npy --epochs 10 --workers 10 || ok=0
  step ${DS}_fastdup /opt/fd311/bin/python scripts/fastdup_embed.py --cache $P/cache/${DS}_224.npy --items $E/fastdup/items.csv \
       --work-dir /opt/fdwork_$DS --out $E/fastdup/emb.npy --threads 10 || ok=0
  rm -rf /opt/fdwork_$DS/images
  step ${DS}_imagenet python scripts/torchvision_embed.py --cache $P/cache/${DS}_224.npy --items $E/imagenet/items.csv --out $E/imagenet/emb.npy || ok=0
  step ${DS}_linker python scripts/linker_embed.py --dataset $DS --cache-dir $P/cache --work $W --items $E/linker/items.csv --out $E/linker/emb.npy || ok=0
  for DET in hash_baseline phash_embedding selfclean fastdup cleanvision linker; do
    step ${DS}_calib_${DET} python scripts/run_condition.py --dataset $DS --cache-dir $P/cache --out $OUT --leak-type 1 --rate 0 \
         --detector $DET --seed 0 --stage $STAGE --calibrate-only || ok=0
  done
  python scripts/grid_plan.py --dataset $DS --out $W/plan.csv > $L/grid_${DS}_plan_$POD.log 2>&1 || ok=0
  if [ $ok = 1 ]; then date -u +%FT%TZ > $W/SETUP_DONE; say "$DS SETUP_DONE"; else say "$DS SETUP_FAILED (claim kept; see logs)"; fi
done

for DS in ${P3_DATASETS:-}; do
  python scripts/grid_worker.py --plan $OUT/$DS/plan.csv --out $OUT --cache-dir $P/cache --stage $STAGE \
       --tiers ${P3_TIERS:-0,1,2,3,4} --max-tasks ${P3_MAXTASKS:-0} --workers 10 $SMOKE 2>&1 \
    | tee -a $L/grid_${DS}_worker_$POD.log | grep --line-buffered '^P3GRID'
  say "$DS worker exit=${PIPESTATUS[0]}"
done
say "ALL_DONE"; echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
# best effort: stop this pod so it stops billing GPU time (terminate is done from outside)
command -v runpodctl >/dev/null && runpodctl stop pod "$POD" >/dev/null 2>&1 && say "self-stop requested"
