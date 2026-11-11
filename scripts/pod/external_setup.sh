#!/bin/bash
# Paper 3: build the external evaluation caches (inference only; prereg v0.6 section 4). CPU is enough.
#  - CheXpert radiologist-labelled frontal validation + test images (CheXlocalize release, already on the
#    volume under /workspace/private, downloaded by the author under the Stanford research use agreement)
#  - PAD-UFES-20 v1 (Mendeley Data, CC BY 4.0), downloaded here
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/cache $P/external
say() { echo "P3EXT $(date -u +%H:%M:%S) $*"; }
cd /opt/p3repo || { echo "P3BOOT_FAIL repo"; exit 1; }
pip install -q pandas pillow > $L/ext_pip.log 2>&1; say "env exit $?"
CX=/workspace/private/chexlocalize_dl/chexlocalize/CheXpert
python scripts/build_cache.py --dataset chexpert --csv $CX/val_labels.csv,$CX/test_labels.csv --images $CX \
   --out $P/cache --workers 8 > $L/ext_chexpert.log 2>&1; say "chexpert cache exit $? $(grep CACHE_RESULT $L/ext_chexpert.log | cut -c1-400)"
D=$P/external/pad
if [ "$(find $D -name '*.png' 2>/dev/null | wc -l)" -lt 2298 ] && [ ! -s $D/download_all.zip ]; then
  python scripts/fetch_pad_ufes20.py --out $D > $L/ext_pad_fetch.log 2>&1; fi
say "pad fetch: $(grep -E 'FETCH_DONE|download_all|size mismatch|no files|Error' $L/ext_pad_fetch.log | tail -3)"
N=$(find $D -name '*.png' | wc -l)
if [ "$N" -lt 2298 ] && [ -s $D/download_all.zip ]; then   # (re-)extract: a previous pod stopped mid-unzip
  python - "$D" <<'PY' >> $L/ext_pad_fetch.log 2>&1
import sys, zipfile
from pathlib import Path
d = Path(sys.argv[1])
with zipfile.ZipFile(d / "download_all.zip") as z:
    z.extractall(d / "all")
for inner in sorted((d / "all").rglob("*.zip")):
    with zipfile.ZipFile(inner) as z:
        z.extractall(inner.parent)
    print("FETCH re-extracted", inner.name, flush=True)
PY
fi
if [ -s $D/download_all.zip ]; then
  echo "$(sha256sum $D/download_all.zip | cut -c1-64) $(stat -c %s $D/download_all.zip)" > $D/download_all.sha256_bytes
fi
say "pad png=$(find $D -name '*.png' | wc -l) download_all sha256+bytes: $(cat $D/download_all.sha256_bytes 2>/dev/null)"
# the volume is shared and nearly full: keep the extracted images, drop the archives once all 2,298 are present
if [ "$(find $D -name '*.png' | wc -l)" -eq 2298 ]; then rm -f $D/download_all.zip $D/all/images/*.zip; say "pad archives removed"; fi
grep '^FETCH' $L/ext_pad_fetch.log | head -12
META=$D/all/metadata.csv
python scripts/build_cache.py --dataset pad --csv "$META" --images $P/external/pad --out $P/cache --workers 8 \
   > $L/ext_pad.log 2>&1; say "pad cache exit $? $(grep -E 'CACHE_RESULT|Error' $L/ext_pad.log | cut -c1-400)"
python - <<'PY'
import pandas as pd
for d in ("chexpert", "pad"):
    try:
        f = pd.read_csv(f"/workspace/p3/cache/{d}_224_index.csv")
        cols = [c for c in ["Atelectasis","Cardiomegaly","Consolidation","Edema","Effusion","Pneumonia","Pneumothorax"] if c in f]
        info = {c: int(f[c].sum()) for c in cols} if cols else f["diagnostic"].value_counts().to_dict()
        print("P3EXT SUMMARY", d, len(f), "images", f["group_id"].nunique(), "patients", info, flush=True)
    except Exception as e:
        print("P3EXT SUMMARY", d, "ERROR", e, flush=True)
PY
say "ALL_DONE"; echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
command -v runpodctl >/dev/null && runpodctl stop pod "${RUNPOD_POD_ID:-x}" >/dev/null 2>&1
