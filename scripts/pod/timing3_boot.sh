#!/bin/bash
# Paper 3 timing test 3: HAM10000 extract + cache, ResNet-50 cached timing, SelfClean fit timing (NIH and HAM). Not reportable.
set -u
P=/workspace/p3; L=$P/logs; H=$P/data/ham10000; mkdir -p $L $P/timing $P/cache
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code.tar.gz
GOT=$(sha256sum $L/p3_code.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
pip install -q pandas pillow > $L/pip.log 2>&1; echo "P3BOOT pip exit $?"
# verify HAM10000 files against the provenance log before use
cd $H && sha256sum -c - <<'SUMS' || { echo "P3BOOT_FAIL ham checksum"; exit 1; }
6202a599129c2efe81c25aea8586d422eeda8a4fae5df49dd7b7bbf956d419db  HAM10000_images_part_1.zip
9677f30118c21ecc667a147de369d89acb25efab046fd32f6b13ad677ce2d6d0  HAM10000_images_part_2.zip
de17ec44cb25ea9c3f6378ba18d69224c740afd62e86ec2edc6a894d6aa663d3  HAM10000_metadata
SUMS
[ -d $H/images ] || { mkdir -p $H/images && unzip -q -o HAM10000_images_part_1.zip -d images && unzip -q -o HAM10000_images_part_2.zip -d images; }
echo "P3BOOT ham images $(find $H/images -name '*.jpg' | wc -l)"
cd $P/repo
timeout 3600 python scripts/build_cache.py --dataset ham --csv $H/HAM10000_metadata --images $H/images --size 224 --workers 12 --out $P/cache 2>&1 | tail -2
timeout 1800 python scripts/timing_test.py --task ham --csv x --images x --cache-dir $P/cache --batches 100 --workers 8 --out $P/timing 2>&1 | tail -2
if ! $P/sc311/bin/python -c "import selfclean" 2>/dev/null; then
  pip install -q uv >> $L/pip.log 2>&1
  uv venv -q --clear -p 3.11 $P/sc311 && VIRTUAL_ENV=$P/sc311 uv pip install -q selfclean==0.0.39 torch torchvision pandas pillow >> $L/pip.log 2>&1
fi
echo "P3BOOT selfclean import $($P/sc311/bin/python -c 'import selfclean; print(\"ok\")' 2>&1 | tail -1)"
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
for DS in ham nih; do
  if [ $DS = ham ]; then C=$H/HAM10000_metadata; I=$H/images; else C=$CSV; I=$IMGROOT; fi
  timeout 3600 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset $DS --csv "$C" --images "$I" --selfclean-sample 2000 --selfclean-epochs 1 --workers 10 --out $P/timing > $L/selfclean_$DS.log 2>&1
  echo "P3BOOT selfclean $DS exit $?"; grep -E 'TIMING_RESULT|WROTE' $L/selfclean_$DS.log; tail -3 $L/selfclean_$DS.log
done
echo "P3BOOT RESULTS"; for f in $P/timing/*.json; do python -c "import json,sys; d=json.load(open(sys.argv[1])); print('P3RES', d['run_id'], json.dumps(d['used']), json.dumps(d['result']), d['hardware'].get('gpu'))" $f; done
cat $P/cache/ham_224_cache.json 2>/dev/null
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
