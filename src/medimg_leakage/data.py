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


# ---------------------------------------------------------------------------------------------------------
# External evaluation sets (prereg v0.6 section 4). Never trained on; inference only.
# Label mappings below were approved by the author on 11 Nov 2026 (prereg v0.6 section 4). Column names of the source CSVs are checked at load time.
# ---------------------------------------------------------------------------------------------------------
# CheXpert observation -> NIH label. The seven findings named in both label sets.
CHEXPERT_TO_NIH = {"Atelectasis": "Atelectasis", "Cardiomegaly": "Cardiomegaly", "Consolidation": "Consolidation",
                   "Edema": "Edema", "Pleural Effusion": "Effusion", "Pneumonia": "Pneumonia",
                   "Pneumothorax": "Pneumothorax"}
CHEXPERT_COLUMNS = {"Path"} | set(CHEXPERT_TO_NIH)  # Sex, Age, Frontal/Lateral used when present (test CSV lacks them)
# PAD-UFES-20 diagnostic -> HAM10000 dx. SCC has no HAM10000 class (HAM's akiec covers actinic keratosis and
# intraepithelial carcinoma/Bowen's disease, not invasive SCC): excluded in the primary analysis and mapped
# to akiec in a sensitivity analysis.
PAD_TO_HAM = {"ACK": "akiec", "BCC": "bcc", "MEL": "mel", "NEV": "nv", "SEK": "bkl"}
PAD_SCC_SENSITIVITY = {"SCC": "akiec"}
PAD_COLUMNS = {"patient_id", "lesion_id", "img_id", "diagnostic", "age", "gender"}
HAM_DX = ["akiec", "bcc", "bkl", "df", "mel", "nv", "vasc"]  # = pd.Categorical(dx).codes order in ham_manifest


def chexpert_manifest(csv_paths: list[str | Path], image_root: str | Path) -> pd.DataFrame:
    """Frontal images from CheXpert's radiologist-labelled CSVs (valid.csv, test labels). NIH-named label
    columns hold 1/0, NaN where CheXpert has no label; '<label>__uncertain' marks -1 (U-Ignore primary)."""
    frames = []
    for p in csv_paths:
        f = pd.read_csv(p)
        missing = CHEXPERT_COLUMNS - set(f.columns)
        if missing:
            raise ValueError(f"{p}: CheXpert CSV missing columns {sorted(missing)}")
        f["source_csv"] = Path(p).name
        frames.append(f)
    df = pd.concat(frames, ignore_index=True)
    view = (df["Frontal/Lateral"].fillna("").astype(str).str.lower() if "Frontal/Lateral" in df
            else pd.Series("", index=df.index))
    frontal = (view == "frontal") | ((view == "") & df["Path"].str.contains("frontal", case=False))
    df = df[frontal].reset_index(drop=True)
    # Files are matched on patient/study/view, which is unique across CheXpert's validation and test sets
    # (CSV paths say 'CheXpert-v1.0/valid/...' or 'test/...'; folder names on disk may differ).
    on_disk = {"/".join(f.parts[-3:]): f for f in Path(image_root).rglob("*.jpg")}
    df["path"] = df["Path"].map(lambda rel: str(on_disk.get("/".join(Path(rel).parts[-3:]), "")))
    n_missing = int((df["path"] == "").sum())
    if n_missing:
        raise FileNotFoundError(f"{n_missing} CheXpert frontal images not found under {image_root}")
    df["group_id"] = df["Path"].str.extract(r"(patient\d+)", expand=False)
    if df["group_id"].isna().any():
        raise ValueError("could not parse a patient ID from every CheXpert path")
    for cx, nih in CHEXPERT_TO_NIH.items():
        v = pd.to_numeric(df[cx], errors="coerce")
        df[f"{nih}__uncertain"] = (v == -1).astype(int)
        df[nih] = v.where(v.isin([0, 1]))
    for lab in NIH_LABELS:
        if lab not in df:
            df[lab] = np.nan
    df["sex"] = df["Sex"].fillna("unknown").astype(str) if "Sex" in df else "unknown"
    df["age"] = pd.to_numeric(df["Age"], errors="coerce") if "Age" in df else np.nan
    df["image_id"] = df["Path"]
    return df


def pad_manifest(csv_path: str | Path, image_root: str | Path) -> pd.DataFrame:
    """PAD-UFES-20 images with HAM10000 class codes: 'label' (primary; SCC = -1, excluded) and
    'label_scc_as_akiec' (sensitivity)."""
    df = pd.read_csv(csv_path)
    missing = PAD_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"PAD-UFES-20 metadata missing columns {sorted(missing)}; found {list(df.columns)}")
    unknown = set(df["diagnostic"]) - set(PAD_TO_HAM) - set(PAD_SCC_SENSITIVITY)
    if unknown:
        raise ValueError(f"unmapped PAD-UFES-20 diagnoses {sorted(unknown)}")
    paths = _index_images(Path(image_root), "*.png")
    df["path"] = df["img_id"].map(lambda n: str(paths.get(n, "")))
    n_missing = int((df["path"] == "").sum())
    if n_missing:
        raise FileNotFoundError(f"{n_missing} PAD-UFES-20 images not found under {image_root}")
    code = {dx: i for i, dx in enumerate(HAM_DX)}
    df["label"] = df["diagnostic"].map(lambda d: code[PAD_TO_HAM[d]] if d in PAD_TO_HAM else -1)
    df["label_scc_as_akiec"] = df["diagnostic"].map(
        lambda d: code[(PAD_TO_HAM | PAD_SCC_SENSITIVITY)[d]])
    df["group_id"] = df["patient_id"].astype(str)
    df["sex"] = df["gender"].astype(str)
    df["image_id"] = df["img_id"]
    return df
