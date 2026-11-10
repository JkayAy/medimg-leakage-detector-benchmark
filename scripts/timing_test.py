"""Timing test for Paper 3 budgeting. NOT a reportable run.

Measures, on the current GPU:
  nih:       DenseNet-121 training throughput on the 25% NIH patient subset (multi-label, 14 labels)
  ham:       ResNet-50 training throughput on HAM10000 (7 classes)
  selfclean: SelfClean DINO fitting time per epoch on a sample of images (run in its own environment)

Writes runs/timing/<run_id>.json. Example:
  python scripts/timing_test.py --task nih --csv .../Data_Entry_2017_v2020.csv --images .../images --batches 200
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def hardware() -> dict:
    info = {"python": platform.python_version(), "host": platform.node()}
    try:
        import torch
        info |= {"torch": torch.__version__, "cuda": torch.version.cuda,
                 "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"}
    except ImportError:
        pass
    try:
        info["driver"] = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                                        capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        info["driver"] = None
    return info


def git_commit() -> str | None:
    if os.environ.get("P3_COMMIT"):
        return os.environ["P3_COMMIT"]
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              cwd=Path(__file__).resolve().parents[1]).stdout.strip() or None
    except Exception:
        return None


def time_training(df, label_cols, arch, multilabel, batches, batch_size, size, workers, smoke, cache=None):
    import numpy as np
    import torch
    import torchvision
    from PIL import Image
    from torch.utils.data import DataLoader, Dataset

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tf = torchvision.transforms.Compose([
        torchvision.transforms.Resize((size, size)),
        torchvision.transforms.ToTensor(),
        torchvision.transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

    class DS(Dataset):
        def __len__(self):
            return len(df)

        def __getitem__(self, i):
            r = df.iloc[i]
            if cache is not None:
                a = torch.from_numpy(np.asarray(cache[int(r["cache_row"])])).float().div_(255)
                a = a.unsqueeze(0).expand(3, -1, -1) if a.ndim == 2 else a.permute(2, 0, 1)
                x = (a - mean) / std
            else:
                x = tf(Image.open(r["path"]).convert("RGB"))
            y = torch.tensor(r[label_cols].to_numpy(dtype="float32")) if multilabel else torch.tensor(int(r["label"]))
            return x, y

    n_out = len(label_cols) if multilabel else int(df["label"].max()) + 1
    weights = None if smoke else "DEFAULT"
    model = getattr(torchvision.models, arch)(weights=weights)
    if arch.startswith("densenet"):
        model.classifier = torch.nn.Linear(model.classifier.in_features, n_out)
    else:
        model.fc = torch.nn.Linear(model.fc.in_features, n_out)
    model = model.to(dev).train()
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    loss_fn = torch.nn.BCEWithLogitsLoss() if multilabel else torch.nn.CrossEntropyLoss()
    dl = DataLoader(DS(), batch_size=batch_size, shuffle=True, num_workers=workers, drop_last=True,
                    pin_memory=dev == "cuda", persistent_workers=workers > 0)
    amp = torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == "cuda")
    done, warm, t0 = 0, min(10, max(1, batches // 10)), None
    while done < batches + warm:
        for x, y in dl:
            if done == warm:
                if dev == "cuda":
                    torch.cuda.synchronize()
                t0 = time.perf_counter()
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            with amp:
                loss = loss_fn(model(x), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            done += 1
            if done >= batches + warm:
                break
    if dev == "cuda":
        torch.cuda.synchronize()
    secs = time.perf_counter() - t0
    ips = batches * batch_size / secs
    return {"timed_batches": batches, "batch_size": batch_size, "seconds": round(secs, 2),
            "images_per_second": round(ips, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["nih", "ham", "selfclean"], required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--images", required=True)
    ap.add_argument("--dataset", choices=["nih", "ham"], help="for --task selfclean")
    ap.add_argument("--subset-fraction", type=float, default=0.25)
    ap.add_argument("--subset-seed", type=int, default=20261108)
    ap.add_argument("--batches", type=int, default=200)
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--selfclean-sample", type=int, default=2000)
    ap.add_argument("--selfclean-epochs", type=int, default=1)
    ap.add_argument("--selfclean-keep-anomaly", action="store_true", help="keep SelfClean's autograd anomaly mode")
    ap.add_argument("--cache-dir", help="use <dataset>_<size>.npy and index from build_cache.py")
    ap.add_argument("--smoke", action="store_true", help="no pretrained weights; for local code tests only")
    ap.add_argument("--out", default="runs/timing")
    a = ap.parse_args()

    from medimg_leakage.data import NIH_LABELS, frame_hash, group_split, group_subset, ham_manifest, nih_manifest

    ds = a.dataset or a.task
    cache = None
    if a.cache_dir:
        import numpy as np
        import pandas as pd
        df = pd.read_csv(Path(a.cache_dir) / f"{ds}_{a.size}_index.csv")
        cache = np.load(Path(a.cache_dir) / f"{ds}_{a.size}.npy", mmap_mode="r")
    else:
        df = nih_manifest(a.csv, a.images) if ds == "nih" else ham_manifest(a.csv, a.images)
    full = {"images": len(df), "groups": int(df["group_id"].nunique())}
    if ds == "nih":
        df = group_subset(df, a.subset_fraction, a.subset_seed)
    df["split"] = group_split(df, seed=0)
    train = df[df["split"] == "train"].reset_index(drop=True)
    rec = {
        "run_id": f"P3-TIMING-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{a.task}",
        "reportable": False, "task": a.task, "dataset": ds, "git_commit": git_commit(), "hardware": hardware(),
        "full_dataset": full, "used": {"images": len(df), "groups": int(df["group_id"].nunique()),
                                       "train_images": len(train)},
        "manifest_hash": frame_hash(df, ["path", "group_id"]), "args": vars(a),
        "started": datetime.now(timezone.utc).isoformat(),
    }
    if a.task in ("nih", "ham"):
        arch = "densenet121" if a.task == "nih" else "resnet50"
        r = time_training(train, NIH_LABELS if a.task == "nih" else [], arch, a.task == "nih",
                          a.batches, a.batch_size, a.size, a.workers, a.smoke, cache)
        r["est_seconds_per_epoch_train"] = round(len(train) / r["images_per_second"], 1)
        rec["result"] = r
    else:
        import copy

        import numpy as np
        import torchvision
        from selfclean import SelfClean
        from torch.utils.data import Dataset

        sample = df.sample(n=min(a.selfclean_sample, len(df)), random_state=0).reset_index(drop=True)
        tf = torchvision.transforms.Compose([torchvision.transforms.Resize((a.size, a.size)),
                                             torchvision.transforms.ToTensor()])

        class DS(Dataset):
            # SelfClean 0.0.39 injects its DINO augmentations by assigning dataset.transform
            # (selfclean/utils/utils.py:_set_transform), so the dataset must expose and apply it.
            def __init__(self):
                self.transform = None

            def __len__(self):
                return len(sample)

            def __getitem__(self, i):
                from PIL import Image
                if cache is not None:  # pre-resized 224 px cache from build_cache.py
                    img = Image.fromarray(np.asarray(cache[int(sample.loc[i, "cache_row"])])).convert("RGB")
                else:
                    img = Image.open(sample.loc[i, "path"]).convert("RGB").resize((a.size, a.size))
                return (self.transform(img) if self.transform is not None else img), 0

        # SelfClean's DINO trainer silently resumes from <work_dir>/.../model_best.pth and restores the
        # *saved* config (including epochs), so a shared work_dir skips training. Use a fresh one per run.
        work_dir = Path(a.out) / "selfclean_work" / rec["run_id"]
        if work_dir.exists() and any(work_dir.iterdir()):
            raise SystemExit(f"SelfClean work_dir {work_dir} is not empty; refusing to reuse a checkpoint")
        work_dir.mkdir(parents=True, exist_ok=True)
        rec["selfclean_work_dir"] = str(work_dir)
        rec["selfclean_input"] = "cache" if cache is not None else "source files"
        rec["thread_env"] = {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS")}
        # SelfClean 0.0.39 calls torch.autograd.set_detect_anomaly(True) unconditionally in its base trainer
        # (core/src/trainers/base_trainer.py:95). Anomaly mode records a Python stack trace for every forward op;
        # timing test 8 found it took about 95% of epoch time (linecache stat calls). It is a debugging aid and
        # does not change the computation, so it is disabled here; this is logged as a deviation.
        import torch
        if not a.selfclean_keep_anomaly:
            torch.autograd.set_detect_anomaly = lambda *args, **kw: None  # noqa: E731
        rec["selfclean_anomaly_mode"] = bool(a.selfclean_keep_anomaly)
        t0 = time.perf_counter()
        sc = SelfClean()
        sc.run_on_dataset(dataset=copy.copy(DS()), epochs=a.selfclean_epochs, batch_size=a.batch_size,
                          num_workers=a.workers, work_dir=str(work_dir))
        secs = time.perf_counter() - t0
        rec["result"] = {"sample_images": len(sample), "epochs": a.selfclean_epochs, "seconds_total": round(secs, 1),
                         "note": "includes embedding and ranking; fresh work_dir"}
    rec["finished"] = datetime.now(timezone.utc).isoformat()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    out = Path(a.out) / f"{rec['run_id']}.json"
    out.write_text(json.dumps(rec, indent=2, default=str))
    print("TIMING_RESULT", json.dumps(rec["result"]))
    print("WROTE", out)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    main()
