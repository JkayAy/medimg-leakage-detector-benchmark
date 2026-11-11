"""Classifier training and prediction with one fixed recipe for every condition (prereg v0.5 section 5.5).

Inputs come from the Paper 3 224 px uint8 cache (build_cache.py). Type 2 rows are perturbed on the fly
from their logged spec, deterministically, so every seed sees the same perturbed image.
Early stopping and checkpoint choice use the validation split only; T is touched once, at prediction.
"""
from __future__ import annotations

import json
import os
import random
from dataclasses import asdict, dataclass

import numpy as np

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class Recipe:
    arch: str                 # densenet121 (NIH) or resnet50 (HAM10000)
    multilabel: bool          # True for NIH (14 labels, BCE), False for HAM10000 (7 classes, CE)
    n_out: int
    pretrained: bool = True   # torchvision ImageNet weights ("DEFAULT"); source logged per run
    lr: float = 1e-4
    weight_decay: float = 1e-4
    batch_size: int = 64
    max_epochs: int = 20
    patience: int = 3         # early stopping on validation macro AUROC
    workers: int = 8
    hflip: bool = True        # the only augmentation; identical for all conditions

    def as_dict(self) -> dict:
        return asdict(self)


def seed_everything(seed: int) -> None:
    import torch

    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def load_image(cache, row: int, perturb: str):
    """uint8 array (H, W) or (H, W, 3) from the cache, with the type 2 perturbation applied if present."""
    a = np.asarray(cache[row])
    if perturb:
        from PIL import Image

        from .inject import apply_perturbation

        a = np.asarray(apply_perturbation(Image.fromarray(a), json.loads(perturb)))
    return a


def make_dataset(frame, cache, label_cols, multilabel: bool, train: bool, hflip: bool):
    import torch
    from torch.utils.data import Dataset

    mean = torch.tensor(MEAN).view(3, 1, 1)
    std = torch.tensor(STD).view(3, 1, 1)
    rows = frame["cache_row"].to_numpy()
    perturb = frame["perturb"].fillna("").to_numpy() if "perturb" in frame else np.array([""] * len(frame))
    targets = frame[label_cols].to_numpy(dtype="float32") if multilabel else frame["label"].to_numpy()

    class DS(Dataset):
        def __len__(self):
            return len(rows)

        def __getitem__(self, i):
            a = torch.from_numpy(load_image(cache, int(rows[i]), perturb[i]).copy()).float().div_(255)
            a = a.unsqueeze(0).expand(3, -1, -1) if a.ndim == 2 else a.permute(2, 0, 1)
            if train and hflip and torch.rand(1).item() < 0.5:
                a = torch.flip(a, dims=[2])
            x = (a - mean) / std
            y = torch.tensor(targets[i]) if multilabel else torch.tensor(int(targets[i]))
            return x, y

    return DS()


def build_model(r: Recipe):
    import torch
    import torchvision

    m = getattr(torchvision.models, r.arch)(weights="DEFAULT" if r.pretrained else None)
    if r.arch.startswith("densenet"):
        m.classifier = torch.nn.Linear(m.classifier.in_features, r.n_out)
    else:
        m.fc = torch.nn.Linear(m.fc.in_features, r.n_out)
    return m


def predict(model, loader, multilabel: bool, device: str) -> np.ndarray:
    import torch

    model.eval()
    out = []
    with torch.no_grad(), torch.autocast(device, dtype=torch.bfloat16, enabled=device == "cuda"):
        for x, _ in loader:
            z = model(x.to(device, non_blocking=True)).float()
            out.append((torch.sigmoid(z) if multilabel else torch.softmax(z, 1)).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, 0))


def val_score(probs: np.ndarray, frame, label_cols, multilabel: bool, n_out: int) -> float:
    from .metrics import macro_auroc, one_hot

    Y = frame[label_cols].to_numpy() if multilabel else one_hot(frame["label"].to_numpy(), n_out)
    return macro_auroc(Y, probs)[0]


def train_and_predict(r: Recipe, seed: int, train_df, val_df, test_df, cache, label_cols, ckpt_path,
                      log=print, extra: dict | None = None) -> dict:
    """Train with early stopping on validation, reload the best checkpoint, predict validation and T.
    extra: {name: (frame, cache)} external sets, predicted with the same best checkpoint (inference only)."""
    import torch
    from torch.utils.data import DataLoader

    seed_everything(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    g = torch.Generator().manual_seed(seed)
    mk = lambda f, tr: make_dataset(f, cache, label_cols, r.multilabel, tr, r.hflip)  # noqa: E731
    dl_kw = {"batch_size": r.batch_size, "num_workers": r.workers, "pin_memory": dev == "cuda",
             "persistent_workers": r.workers > 0}
    train_dl = DataLoader(mk(train_df, True), shuffle=True, drop_last=True, generator=g,
                          worker_init_fn=lambda w: np.random.seed(seed * 1000 + w), **dl_kw)
    val_dl = DataLoader(mk(val_df, False), shuffle=False, **dl_kw)
    model = build_model(r).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=r.lr, weight_decay=r.weight_decay)
    loss_fn = torch.nn.BCEWithLogitsLoss() if r.multilabel else torch.nn.CrossEntropyLoss()
    best, best_epoch, history, bad = -1.0, -1, [], 0
    for epoch in range(1, r.max_epochs + 1):
        model.train()
        tot, nb = 0.0, 0
        for x, y in train_dl:
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            with torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == "cuda"):
                loss = loss_fn(model(x), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            tot, nb = tot + float(loss.detach()), nb + 1
        v = val_score(predict(model, val_dl, r.multilabel, dev), val_df, label_cols, r.multilabel, r.n_out)
        history.append({"epoch": epoch, "train_loss": tot / max(nb, 1), "val_macro_auroc": v})
        log(f"epoch {epoch} loss {tot / max(nb, 1):.4f} val_macro_auroc {v:.4f}")
        if v > best:
            best, best_epoch, bad = v, epoch, 0
            torch.save(model.state_dict(), ckpt_path)
        else:
            bad += 1
            if bad >= r.patience:
                break
    model.load_state_dict(torch.load(ckpt_path, map_location=dev))
    test_dl = DataLoader(mk(test_df, False), shuffle=False, **dl_kw)
    extra_probs = {}
    for name, (frame, ext_cache) in (extra or {}).items():
        ds = make_dataset(frame, ext_cache, label_cols, r.multilabel, False, r.hflip)
        extra_probs[name] = predict(model, DataLoader(ds, shuffle=False, **dl_kw), r.multilabel, dev)
    return {"best_epoch": best_epoch, "best_val_macro_auroc": best, "history": history,
            "val_probs": predict(model, val_dl, r.multilabel, dev),
            "test_probs": predict(model, test_dl, r.multilabel, dev), "extra_probs": extra_probs, "device": dev}
