#!/bin/bash
# Paper 3: pre-existing cross-split duplicate check on both reference splits (CPU work; not a model run).
set -u
P=/workspace/p3; L=$P/logs; O=$P/checks; mkdir -p $L $O
cd /opt/p3repo || { echo "P3BOOT_FAIL repo"; exit 1; }
pip install -q pandas pillow ImageHash==4.3.2 > $L/dup_pip.log 2>&1; echo "P3DUP pip exit $?"
for DS in ham nih; do
  S=$(date +%s)
  python scripts/check_cross_split_duplicates.py --dataset $DS --cache-dir $P/cache --split $P/dryrun/$DS/split.csv \
    --out $O --max-dist 4 --workers 24 > $L/dup_$DS.log 2>&1
  echo "P3DUP $DS exit=$? secs=$(( $(date +%s) - S ))"; grep '^P3DUP' $L/dup_$DS.log | cut -c1-900
done
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
