"""Manifests, patient-level subsetting and a minimal image dataset (Paper 3 code only)."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

NIH_COLUMNS = {"Image Index", "Finding Labels", "Patient ID", "Patient Age", "View Position"}
NIH_SEX_COLUMNS = ("Patient Gender", "Patient Sex")  # 2017 vs 2020 metadata naming
NIH_LABELS = [
    "Atelectasis", "Cardiomegaly", "Effusion", "Infiltration", "Mass", "Nodule", "Pneumonia",
    "Pneumothorax", "Consolidation", "Edema", "Emphysema", "Fibrosis", "Pleural_Thickening", "Hernia",
]
HAM_COLUMNS = {"lesion_id", "image_id", "dx", "age", "sex"}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _index_images(image_root: Path, pattern: str) -> dict[str, Path]:
    return {p.name: p for p in image_root.rglob(pattern)}


def nih_manifest(csv_path: str | Path, image_root: str | Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    missing = NIH_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"NIH metadata missing columns: {sorted(missing)}; found {list(df.columns)}")
    sex_col = next((c for c in NIH_SEX_COLUMNS if c in df.columns), None)
    if sex_col is None:
        raise ValueError(f"NIH metadata has no sex column; found {list(df.columns)}")
    df = df.rename(columns={sex_col: "sex"})
    paths = _index_images(Path(image_root), "*.png")
    df["path"] = df["Image Index"].map(lambda n: str(paths.get(n, "")))
    n_missing = int((df["path"] == "").sum())
    if n_missing:
        raise FileNotFoundError(f"{n_missing} NIH images listed in metadata were not found under {image_root}")
    for lab in NIH_LABELS:
        df[lab] = df["Finding Labels"].str.split("|").map(lambda xs, lab=lab: int(lab in xs))
    return df.rename(columns={"Patient ID": "group_id"})


def ham_manifest(csv_path: str | Path, image_root: str | Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    missing = HAM_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"HAM10000 metadata missing columns: {sorted(missing)}")
    paths = _index_images(Path(image_root), "*.jpg")
    df["path"] = df["image_id"].map(lambda n: str(paths.get(f"{n}.jpg", "")))
    n_missing = int((df["path"] == "").sum())
    if n_missing:
        raise FileNotFoundError(f"{n_missing} HAM10000 images listed in metadata were not found under {image_root}")
    df["label"] = pd.Categorical(df["dx"]).codes
    return df.rename(columns={"lesion_id": "group_id"})


def group_subset(df: pd.DataFrame, fraction: float, seed: int) -> pd.DataFrame:
    """Keep a seeded random fraction of groups (patients or lesions), with all their images."""
    groups = np.sort(df["group_id"].unique())
    rng = np.random.default_rng(seed)
    keep = rng.choice(groups, size=int(round(fraction * len(groups))), replace=False)
    return df[df["group_id"].isin(set(keep))].reset_index(drop=True)


def group_split(df: pd.DataFrame, fractions=(0.7, 0.1, 0.2), seed: int = 0) -> pd.Series:
    """Assign train/val/test by group so no group crosses splits."""
    groups = np.sort(df["group_id"].unique())
    rng = np.random.default_rng(seed)
    rng.shuffle(groups)
    n = len(groups)
    a, b = int(fractions[0] * n), int((fractions[0] + fractions[1]) * n)
    assign = {g: "train" for g in groups[:a]} | {g: "val" for g in groups[a:b]} | {g: "test" for g in groups[b:]}
    return df["group_id"].map(assign)


def frame_hash(df: pd.DataFrame, cols: list[str]) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(df[cols], index=False).values.tobytes()).hexdigest()


def _load_resized(args):
    path, size, mode = args
    from PIL import Image
    raw = Path(path).read_bytes()
    img = Image.open(__import__("io").BytesIO(raw)).convert(mode).resize((size, size), Image.BILINEAR)
    return np.asarray(img, dtype=np.uint8), hashlib.sha256(raw).hexdigest()


def build_cache(paths: list[str], size: int, out_path: str | Path, mode: str = "L", workers: int = 8) -> list[str]:
    """Resize every image once into a uint8 .npy memmap (N, size, size[, 3]). Returns source-file SHA-256s.

    The cache changes only resolution; models see identical inputs on every run. Source hashes are kept for
    provenance and for the exact-duplicate detector.
    """
    from multiprocessing import Pool

    shape = (len(paths), size, size) if mode == "L" else (len(paths), size, size, 3)
    arr = np.lib.format.open_memmap(str(out_path), mode="w+", dtype=np.uint8, shape=shape)
    hashes = [""] * len(paths)
    with Pool(workers) as pool:
        for i, (img, h) in enumerate(pool.imap(_load_resized, [(p, size, mode) for p in paths], chunksize=64)):
            arr[i] = img
            hashes[i] = h
    arr.flush()
    return hashes
