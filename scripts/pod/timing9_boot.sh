#!/bin/bash
# Paper 3 timing test 9: verify the SelfClean fix (anomaly mode off; environment on local disk).
# NIH 1 and 3 epochs and HAM10000 1 epoch, 2,000-image samples, 224 px cache, 24 workers, fresh work_dir.
# Not reportable.
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code9.tar.gz
GOT=$(sha256sum $L/p3_code9.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
R=/opt/p3repo; rm -rf $R && mkdir -p $R && tar -xzf $L/p3_code9.tar.gz -C $R && cd $R || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
T0=$(date +%s); cp -a $P/sc311 /opt/sc311; echo "P3BOOT venv copied to local disk in $(( $(date +%s) - T0 ))s ($(du -sh /opt/sc311 | cut -f1))"
PY=/opt/sc311/bin/python; $PY -c "import selfclean, torch; print('P3BOOT import ok', torch.__version__)"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for SPEC in nih:1 nih:3 ham:1; do
  DS=${SPEC%:*}; E=${SPEC#*:}
  S=$(date +%s)
  timeout 2400 $PY scripts/timing_test.py --task selfclean --dataset $DS --csv x --images x --cache-dir $P/cache \
    --selfclean-sample 2000 --selfclean-epochs $E --workers 24 --out $P/timing > $L/t9_${DS}_$E.log 2>&1
  echo "P3T9 $DS epochs=$E exit=$? wall=$(( $(date +%s) - S ))s $(grep TIMING_RESULT $L/t9_${DS}_$E.log | tail -1) $(grep -o 'Epoch: [0-9]*[^|]*|[^]]*]' $L/t9_${DS}_$E.log | tail -1 | cut -c1-140)"
done
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
