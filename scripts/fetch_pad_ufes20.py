"""Download PAD-UFES-20 (Mendeley Data zr7vgbcyr2, version 1; CC BY 4.0) into --out. Not a model run.

Walks the public Mendeley Data API from the dataset root, downloads every file, verifies sizes, and unzips
image archives. Logs each file's name, size and SHA-256 (provenance). Prints FETCH lines.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

API = "https://data.mendeley.com/public-api/datasets/{ds}/{what}"


def get_json(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "p3-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def list_files(ds: str, version: int, folder: str) -> list[dict]:
    return get_json(API.format(ds=ds, what=f"files?folder_id={folder}&version={version}"))


def list_folders(ds: str, version: int) -> list[dict]:
    for what in (f"folders?version={version}", f"folders/root?version={version}"):
        try:
            out = get_json(API.format(ds=ds, what=what))
            print("FETCH folders via", what, json.dumps(out)[:400], flush=True)
            return out if isinstance(out, list) else out.get("folders", [])
        except Exception as e:  # noqa: BLE001
            print("FETCH folders failed", what, repr(e)[:200], flush=True)
    return []


def download(url: str, dest: Path) -> str:
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "p3-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r, dest.open("wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-id", default="zr7vgbcyr2")
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    files = [(f, "") for f in list_files(a.dataset_id, a.version, "root")]
    for fo in list_folders(a.dataset_id, a.version):
        fid, name = fo.get("id"), fo.get("name", "")
        if fid:
            files += [(f, name) for f in list_files(a.dataset_id, a.version, fid)]
    if not files:
        sys.exit("FETCH no files listed")
    manifest = []
    for f, folder in files:
        d = f.get("content_details", {})
        url, size, name = d.get("download_url"), d.get("size"), f.get("filename")
        dest = out / folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        sha = download(url, dest)
        ok = size is None or dest.stat().st_size == size
        manifest.append({"file": str(dest.relative_to(out)), "bytes": dest.stat().st_size, "sha256": sha, "size_ok": ok})
        print(f"FETCH {dest.relative_to(out)} {dest.stat().st_size} bytes size_ok={ok} {time.time() - t0:.0f}s", flush=True)
        if not ok:
            sys.exit(f"FETCH size mismatch for {name}")
        if dest.suffix == ".zip":
            with zipfile.ZipFile(dest) as z:
                z.extractall(dest.parent)
            print(f"FETCH unzipped {name}", flush=True)
    if not any(out.rglob("*.png")):  # images sit in sub-folders the public file API does not list: use "Download All"
        for url in (f"https://data.mendeley.com/public-api/zip/{a.dataset_id}/download/{a.version}",
                    f"https://data.mendeley.com/api/datasets-v2/datasets/{a.dataset_id}/zip/download?version={a.version}"):
            dest = out / "download_all.zip"
            try:
                t0 = time.time()
                sha = download(url, dest)
            except Exception as e:  # noqa: BLE001
                print("FETCH download-all failed", url, repr(e)[:200], flush=True)
                continue
            if not zipfile.is_zipfile(dest):
                print("FETCH download-all not a zip", url, dest.stat().st_size, flush=True)
                continue
            manifest.append({"file": "download_all.zip", "bytes": dest.stat().st_size, "sha256": sha, "url": url})
            print(f"FETCH download_all.zip {dest.stat().st_size} bytes {time.time() - t0:.0f}s", flush=True)
            with zipfile.ZipFile(dest) as z:
                z.extractall(out / "all")
            for inner in list((out / "all").rglob("*.zip")):  # image parts are zipped again inside
                with zipfile.ZipFile(inner) as z:
                    z.extractall(inner.parent)
                print(f"FETCH unzipped {inner.name}", flush=True)
            break
    (out / "fetch_manifest.json").write_text(json.dumps({"dataset": a.dataset_id, "version": a.version,
                                                         "licence": "CC BY 4.0", "files": manifest}, indent=2))
    n_png = sum(1 for _ in out.rglob("*.png"))
    print(f"FETCH_DONE files={len(manifest)} png={n_png}", flush=True)


if __name__ == "__main__":
    main()
