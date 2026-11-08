#!/bin/bash
# Paper 3 timing test on a RunPod pod. Not reportable. Logs go to /workspace/p3/logs and the container log.
set -u
P=/workspace/p3; L=$P/logs; mkdir -p $L $P/data $P/timing
echo "P3BOOT start $(date -u +%FT%TZ) pod=${RUNPOD_POD_ID:-?}"
echo "$P3_CODE_B64" | base64 -d > $L/p3_code.tar.gz
GOT=$(sha256sum $L/p3_code.tar.gz | cut -c1-64); echo "P3BOOT code sha256 $GOT expected $P3_CODE_SHA256"
[ "$GOT" = "$P3_CODE_SHA256" ] || { echo "P3BOOT_FAIL code hash"; exit 1; }
# code is `git archive <commit> src scripts` of the pushed GitHub commit P3_COMMIT
rm -rf $P/repo && mkdir -p $P/repo && tar -xzf $L/p3_code.tar.gz -C $P/repo && cd $P/repo || { echo "P3BOOT_FAIL extract"; exit 1; }
git init -q . 2>/dev/null; echo "$P3_COMMIT" > COMMIT
echo "P3BOOT COMMIT $P3_COMMIT (git archive of src/ and scripts/)"
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
pip install -q pandas pillow > $L/pip.log 2>&1; echo "P3BOOT pip exit $?"

# NIH (raw PNGs already on the shared data volume; Paper 3 reads raw images only, no other paper's artefacts)
CSV=$(find /workspace -maxdepth 5 -name Data_Entry_2017_v2020.csv -not -path "$P/*" -print -quit)
F=$(find /workspace -maxdepth 6 -name 00000001_000.png -not -path "$P/*" -print -quit)
IMGROOT=$(dirname "$(dirname "$(dirname "$F")")")
echo "P3BOOT nih csv=$CSV imgroot=$IMGROOT"
timeout 1800 python scripts/timing_test.py --task nih --csv "$CSV" --images "$IMGROOT" --batches 200 --workers 10 --out $P/timing 2>&1 | tail -3

# HAM10000 from Harvard Dataverse (CC BY-NC 4.0), via the Dataverse access API
timeout 1800 python - <<'PY' 2>&1 | tail -8
import hashlib, json, urllib.request, zipfile, pathlib
d = pathlib.Path("/workspace/p3/data/ham10000"); d.mkdir(parents=True, exist_ok=True)
base = "https://dataverse.harvard.edu/api"
meta = json.load(urllib.request.urlopen(f"{base}/datasets/:persistentId/?persistentId=doi:10.7910/DVN/DBW86T"))
v = meta["data"]["latestVersion"]; print("P3BOOT ham dataverse version", v.get("versionNumber"), v.get("versionMinorNumber"))
rec = {}
for f in v["files"]:
    df = f["dataFile"]; name = df.get("originalFileName") or df["filename"]
    if not (name.startswith("HAM10000_images") or name.startswith("HAM10000_metadata")):
        continue
    out = d / name
    if not out.exists():
        urllib.request.urlretrieve(f"{base}/access/datafile/{df['id']}?format=original", out)
    rec[name] = hashlib.sha256(out.read_bytes()).hexdigest()
    if name.endswith(".zip"):
        zipfile.ZipFile(out).extractall(d / "images")
(d / "download_record.json").write_text(json.dumps(rec, indent=2)); print("P3BOOT ham files", rec)
PY
HCSV=$(find $P/data/ham10000 -maxdepth 1 -name 'HAM10000_metadata*' -print -quit)
echo "P3BOOT ham csv=$HCSV"
[ -n "$HCSV" ] && timeout 1800 python scripts/timing_test.py --task ham --csv "$HCSV" --images $P/data/ham10000/images --batches 100 --workers 10 --out $P/timing 2>&1 | tail -3

# SelfClean in its own Python 3.11 environment (pins transformers 4.27.4)
pip install -q uv >> $L/pip.log 2>&1
uv venv -q --clear -p 3.11 $P/sc311 && VIRTUAL_ENV=$P/sc311 uv pip install -q selfclean==0.0.39 torch torchvision pandas pillow >> $L/pip.log 2>&1
echo "P3BOOT selfclean env exit $?"
timeout 2400 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset nih --csv "$CSV" --images "$IMGROOT" --selfclean-sample 2000 --selfclean-epochs 1 --workers 10 --out $P/timing 2>&1 | grep -E 'TIMING_RESULT|WROTE|Error|error' | tail -4
[ -n "$HCSV" ] && timeout 2400 $P/sc311/bin/python scripts/timing_test.py --task selfclean --dataset ham --csv "$HCSV" --images $P/data/ham10000/images --selfclean-sample 2000 --selfclean-epochs 1 --workers 10 --out $P/timing 2>&1 | grep -E 'TIMING_RESULT|WROTE|Error|error' | tail -4

echo "P3BOOT RESULTS"; for f in $P/timing/*.json; do python -c "import json,sys; d=json.load(open(sys.argv[1])); print('P3RES', d['run_id'], json.dumps(d['used']), json.dumps(d['result']), d['hardware'].get('gpu'))" $f; done
echo "P3BOOT ALL_DONE $(date -u +%FT%TZ)"
command -v runpodctl >/dev/null && [ -n "${RUNPOD_POD_ID:-}" ] && runpodctl stop pod "$RUNPOD_POD_ID" && echo "P3BOOT STOP requested"
