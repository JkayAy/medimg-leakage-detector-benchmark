"""External-set manifests (CheXpert, PAD-UFES-20) and external evaluation, on synthetic files."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medimg_leakage.data import (CHEXPERT_TO_NIH, HAM_DX, NIH_LABELS, chexpert_manifest,  # noqa: E402
                                 pad_manifest)
from medimg_leakage.experiment import evaluate_external  # noqa: E402


def _png(path, mode="L"):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new(mode, (8, 8)).save(path)


def test_chexpert_manifest_frontal_only_and_label_mapping(tmp_path):
    rows = []
    for i in range(6):
        rel = f"CheXpert-v1.0/valid/patient{60000 + i // 2}/study1/view{i % 2 + 1}_{'frontal' if i % 2 == 0 else 'lateral'}.jpg"
        _png(tmp_path / "img" / Path(rel))
        r = {"Path": rel, "Sex": "Male", "Age": 50, "Frontal/Lateral": "Frontal" if i % 2 == 0 else "Lateral"}
        r |= {k: (-1.0 if k == "Edema" and i == 0 else float(i % 2)) for k in CHEXPERT_TO_NIH}
        rows.append(r)
    pd.DataFrame(rows).to_csv(tmp_path / "valid.csv", index=False)
    df = chexpert_manifest([tmp_path / "valid.csv"], tmp_path / "img")
    assert len(df) == 3 and df["group_id"].nunique() == 3
    assert np.isnan(df.loc[0, "Edema"]) and df.loc[0, "Edema__uncertain"] == 1     # U-Ignore
    assert df["Effusion"].notna().all() and df["Mass"].isna().all()                # mapped vs unmapped
    # test-set style CSV: no Sex/Age/Frontal columns, frontal read from the file name, different folder name
    trow = {"Path": "test/patient65100/study1/view1_frontal.jpg"} | {k: 1.0 for k in CHEXPERT_TO_NIH}
    lrow = {"Path": "test/patient65100/study1/view2_lateral.jpg"} | {k: 1.0 for k in CHEXPERT_TO_NIH}
    for r in (trow, lrow):
        _png(tmp_path / "img" / "CheXpert" / r["Path"])
    pd.DataFrame([trow, lrow]).to_csv(tmp_path / "test_labels.csv", index=False)
    both = chexpert_manifest([tmp_path / "valid.csv", tmp_path / "test_labels.csv"], tmp_path / "img")
    assert len(both) == 4 and both["age"].isna().sum() == 1 and (both["sex"] == "unknown").sum() == 1
    pd.DataFrame({"Path": ["x"]}).to_csv(tmp_path / "bad.csv", index=False)
    with pytest.raises(ValueError):
        chexpert_manifest([tmp_path / "bad.csv"], tmp_path / "img")


def test_pad_manifest_maps_to_ham_and_handles_scc(tmp_path):
    dx = ["ACK", "BCC", "MEL", "NEV", "SEK", "SCC"]
    rows = [{"patient_id": f"PAT_{i}", "lesion_id": i, "img_id": f"PAT_{i}_{i}.png", "diagnostic": d,
             "age": 60, "gender": "FEMALE"} for i, d in enumerate(dx)]
    for r in rows:
        _png(tmp_path / "imgs" / r["img_id"], "RGB")
    pd.DataFrame(rows).to_csv(tmp_path / "metadata.csv", index=False)
    df = pad_manifest(tmp_path / "metadata.csv", tmp_path / "imgs")
    got = dict(zip(df["diagnostic"], df["label"]))
    assert got == {"ACK": HAM_DX.index("akiec"), "BCC": HAM_DX.index("bcc"), "MEL": HAM_DX.index("mel"),
                   "NEV": HAM_DX.index("nv"), "SEK": HAM_DX.index("bkl"), "SCC": -1}
    assert df.loc[df["diagnostic"] == "SCC", "label_scc_as_akiec"].item() == HAM_DX.index("akiec")


def test_evaluate_external_chest_and_skin():
    rng = np.random.default_rng(0)
    n = 300
    f = pd.DataFrame({"group_id": [f"p{i // 2}" for i in range(n)], "image_id": [f"i{i}" for i in range(n)]})
    labs = list(CHEXPERT_TO_NIH.values())
    for lab in labs:
        f[lab] = rng.integers(0, 2, n).astype(float)
        f[f"{lab}__uncertain"] = 0
    f.loc[:9, "Edema"] = np.nan
    f.loc[:9, "Edema__uncertain"] = 1
    probs = rng.random((n, len(NIH_LABELS)))
    for lab in labs:  # informative scores for the mapped labels
        j = NIH_LABELS.index(lab)
        probs[:, j] = np.nan_to_num(f[lab].to_numpy(), nan=0.5) * 0.6 + rng.random(n) * 0.4
    r = evaluate_external(f, probs, "nih", n_boot=50)
    assert r["u_ignore"]["macro_auroc"]["point"] > 0.9
    assert r["per_label"]["Edema"]["n_labelled"] == n - 10
    s = pd.DataFrame({"group_id": [f"p{i}" for i in range(n)], "image_id": [f"i{i}" for i in range(n)],
                      "label": rng.choice([0, 1, 2, 4, 5, -1], n)})
    s["label_scc_as_akiec"] = s["label"].replace(-1, 0)
    sp = rng.random((n, 7))
    sp[np.arange(n), s["label_scc_as_akiec"]] += 2
    r2 = evaluate_external(s, sp, "ham", n_boot=50)
    assert r2["primary"]["n_images_used"] == int((s["label"] >= 0).sum())
    assert r2["primary"]["macro_auroc"]["point"] > 0.9 and set(r2["primary"]["per_class"]) == {
        "akiec", "bcc", "bkl", "mel", "nv"}
