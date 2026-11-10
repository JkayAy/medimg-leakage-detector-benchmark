#!/bin/bash
# Paper 3 dry run (pre-freeze, NOT REPORTABLE): real split, every detector's embeddings, and a handful of
# conditions per dataset, to check timings and outputs end to end. HAM10000 first (small), then NIH.
set -u
P=/workspace/p3; L=$P/logs; D=$P/dryrun; mkdir -p $L $D
say() { echo "P3DRY $(date -u +%H:%M:%S) $*"; }
say "start pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code10.tar.gz
GOT=$(sha256sum $L/p3_code10.tar.gz | cut -c1-64); say "code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
R=/opt/p3repo; rm -rf $R && mkdir -p $R && tar -xzf $L/p3_code10.tar.gz -C $R && cd $R || { echo "P3BOOT_FAIL extract"; exit 1; }
say "COMMIT $P3_COMMIT $(nvidia-smi --query-gpu=name --format=csv,noheader)"
# environments on local disk (copying from the network volume is too slow)
pip install -q uv pandas pillow ImageHash==4.3.2 cleanvision==0.3.7 cleanlab==2.9.0 scikit-learn > $L/dry_pip.log 2>&1; say "main env exit $?"
uv venv -q -p 3.11 /opt/sc311 && VIRTUAL_ENV=/opt/sc311 uv pip install -q selfclean==0.0.39 torch torchvision pandas pillow >> $L/dry_pip.log 2>&1; say "selfclean env exit $?"
uv venv -q -p 3.11 /opt/fd311 && VIRTUAL_ENV=/opt/fd311 uv pip install -q fastdup==2.54 numpy pandas pillow >> $L/dry_pip.log 2>&1; say "fastdup env exit $?"
step() { local name=$1; shift; local S=$(date +%s); "$@" > $L/dry_${name}.log 2>&1; local rc=$?
         say "$name exit=$rc secs=$(( $(date +%s) - S )) $(grep -E 'ITEMS|_EMBED|P3RUN' $L/dry_${name}.log | tail -1 | cut -c1-400)"; return $rc; }
for DS in ham nih; do
  W=$D/$DS; E=$W/emb; mkdir -p $E/selfclean $E/fastdup $E/imagenet $E/linker
  step ${DS}_items python scripts/prepare_items.py --dataset $DS --cache-dir $P/cache --work $W --out $E/items || continue
  for X in selfclean fastdup imagenet linker; do cp $E/items/items.csv $E/$X/items.csv; done
  step ${DS}_selfclean /opt/sc311/bin/python scripts/selfclean_embed.py --cache $P/cache/${DS}_224.npy --fit-rows $E/items/fit_rows.csv \
       --items $E/selfclean/items.csv --work-dir /opt/scwork_$DS --out $E/selfclean/emb.npy --epochs 10 --workers 10
  step ${DS}_fastdup /opt/fd311/bin/python scripts/fastdup_embed.py --cache $P/cache/${DS}_224.npy --items $E/fastdup/items.csv \
       --work-dir /opt/fdwork_$DS --out $E/fastdup/emb.npy --threads 10
  rm -rf /opt/fdwork_$DS/images
  step ${DS}_imagenet python scripts/torchvision_embed.py --cache $P/cache/${DS}_224.npy --items $E/imagenet/items.csv --out $E/imagenet/emb.npy
  step ${DS}_linker python scripts/linker_embed.py --dataset $DS --cache-dir $P/cache --work $W --items $E/linker/items.csv --out $E/linker/emb.npy
  if [ $DS = ham ]; then DETS="none hash_baseline phash_embedding selfclean fastdup cleanvision linker cleanlab"; else DETS="none hash_baseline selfclean cleanlab"; fi
  step ${DS}_ref python scripts/run_condition.py --dataset $DS --cache-dir $P/cache --out $D --leak-type 0 --rate 0 --detector none --seed 0 --stage dryrun --workers 10
  for DET in $DETS; do
    step ${DS}_t3_${DET} python scripts/run_condition.py --dataset $DS --cache-dir $P/cache --out $D --leak-type 3 --rate 0.10 --detector $DET --seed 0 --stage dryrun --workers 10
  done
done
say "ALL_DONE"; echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
