#!/bin/bash
# Paper 3 timing test 5: separate SelfClean per-epoch cost from fixed cost (1 vs 3 epochs, NIH and HAM, warm env).
# Also prints the slow HAM run's log from test 4. Not reportable.
set -u
P=/workspace/p3; L=$P/logs; H=$P/data/ham10000; mkdir -p $L $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code5.tar.gz
GOT=$(sha256sum $L/p3_code5.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code5.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
echo "P3BOOT ham4 log (filtered):"; grep -iE "download|epoch|time|http|warn" $L/selfclean4_ham.log | grep -v "^\s*$" | cut -c1-200 | tail -25
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
for SPEC in nih:1 nih:3 ham:1 ham:3; do
  DS=${SPEC%:*}; E=${SPEC#*:}
  if [ $DS = ham ]; then C=$H/HAM10000_metadata; I=$H/images; else C=$CSV; I=$IMGROOT; fi
  timeout 3600 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset $DS --csv "$C" --images "$I" --selfclean-sample 2000 --selfclean-epochs $E --workers 10 --out $P/timing > $L/selfclean5_${DS}_$E.log 2>&1
  echo "P3BOOT selfclean $DS epochs=$E exit $?"; grep -E 'TIMING_RESULT' $L/selfclean5_${DS}_$E.log | tail -1
done
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
