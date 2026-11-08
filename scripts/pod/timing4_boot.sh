#!/bin/bash
# Paper 3 timing test 4: SelfClean fit timing (HAM and NIH) after the dataset.transform fix,
# plus a listing of byte-identical HAM10000 source files with their lesion IDs. Not reportable.
set -u
P=/workspace/p3; L=$P/logs; H=$P/data/ham10000; mkdir -p $L $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code4.tar.gz
GOT=$(sha256sum $L/p3_code4.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code4.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
echo "P3BOOT COMMIT $P3_COMMIT"; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
pip install -q pandas > $L/pip4.log 2>&1
# byte-identical HAM10000 source files: image IDs, lesion IDs and diagnosis only
python - <<'PY'
import pandas as pd
d = pd.read_csv("/workspace/p3/cache/ham_224_index.csv")
dup = d[d["source_sha256"].duplicated(keep=False)].sort_values("source_sha256")
for h, g in dup.groupby("source_sha256"):
    print("P3DUP", h[:12], "images=" + ",".join(g["image_id"]), "lesions=" + ",".join(g["group_id"]),
          "same_lesion=" + str(g["group_id"].nunique() == 1), "dx=" + ",".join(g["dx"]))
print("P3DUP groups", dup["source_sha256"].nunique())
PY
echo "P3BOOT selfclean import $($P/sc311/bin/python -c 'import selfclean; print(1)' 2>&1 | tail -1)"
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
for DS in ham nih; do
  if [ $DS = ham ]; then C=$H/HAM10000_metadata; I=$H/images; else C=$CSV; I=$IMGROOT; fi
  timeout 3600 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset $DS --csv "$C" --images "$I" --selfclean-sample 2000 --selfclean-epochs 1 --workers 10 --out $P/timing > $L/selfclean4_$DS.log 2>&1
  echo "P3BOOT selfclean $DS exit $?"; grep -E 'TIMING_RESULT|WROTE' $L/selfclean4_$DS.log; tail -3 $L/selfclean4_$DS.log
done
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
