#!/bin/bash
# Paper 3 timing test 2: build own 224 px NIH cache, time cached training (full NIH), time SelfClean fitting. Not reportable.
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/timing $P/cache
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code.tar.gz
GOT=$(sha256sum $L/p3_code.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; nproc
pip install -q pandas pillow > $L/pip.log 2>&1; echo "P3BOOT pip exit $?"
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
echo "P3BOOT nih csv=$CSV imgroot=$IMGROOT"
timeout 5400 python scripts/build_cache.py --dataset nih --csv "$CSV" --images "$IMGROOT" --size 224 --workers 12 --out $P/cache 2>&1 | tail -3
timeout 1800 python scripts/timing_test.py --task nih --csv x --images x --cache-dir $P/cache --subset-fraction 1.0 --batches 300 --workers 8 --out $P/timing 2>&1 | tail -2
pip install -q uv >> $L/pip.log 2>&1
uv venv -q --clear -p 3.11 $P/sc311 && VIRTUAL_ENV=$P/sc311 uv pip install -q selfclean==0.0.39 torch torchvision pandas pillow >> $L/pip.log 2>&1
echo "P3BOOT selfclean env exit $?"
timeout 3600 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset nih --csv "$CSV" --images "$IMGROOT" --selfclean-sample 2000 --selfclean-epochs 1 --workers 10 --out $P/timing > $L/selfclean_nih.log 2>&1
echo "P3BOOT selfclean exit $?"; grep -E 'TIMING_RESULT|WROTE' $L/selfclean_nih.log; tail -5 $L/selfclean_nih.log
echo "P3BOOT RESULTS"; for f in $P/timing/*.json; do python -c "import json,sys; d=json.load(open(sys.argv[1])); print('P3RES', d['run_id'], json.dumps(d['used']), json.dumps(d['result']), d['hardware'].get('gpu'))" $f; done
cat $P/cache/*_cache.json 2>/dev/null
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
