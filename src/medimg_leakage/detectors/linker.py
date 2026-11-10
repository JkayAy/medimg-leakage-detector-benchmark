"""Siamese patient/lesion linker (own re-implementation; prereg v0.5 section 5.4).

A ResNet-18 (ImageNet weights) with a 128-d projection head is trained to map images of the same patient
(NIH) or lesion (HAM10000) close together, using an NT-Xent contrastive loss over batches of P groups x 2
images. It is trained on the reference training split only: no validation, calibration or test group is
ever seen. Augmentation is generic (random resized crop, scale 0.8-1.0, horizontal flip) and deliberately
does not use the type 2 perturbation family, so the linker is not tuned to the injected leakage.
Score = max cosine similarity of a query embedding to the T embeddings (same rule as other detectors).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .base import Detector
from .embedding import max_cosine


@dataclass(frozen=True)
class LinkerConfig:
    epochs: int = 5
    groups_per_batch: int = 32     # batch = 2 x groups_per_batch images
    lr: float = 1e-4
    weight_decay: float = 1e-4
    temperature: float = 0.1
    dim: int = 128
    pretrained: bool = True
    workers: int = 8
    seed: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


def _model(cfg: LinkerConfig):
    import torch
    import torchvision

    m = torchvision.models.resnet18(weights="DEFAULT" if cfg.pretrained else None)
    feat = m.fc.in_features
    m.fc = torch.nn.Sequential(torch.nn.Linear(feat, 512), torch.nn.ReLU(), torch.nn.Linear(512, cfg.dim))
    return m


def _to_tensor(a: np.ndarray):
    import torch

    x = torch.from_numpy(np.ascontiguousarray(a)).float().div_(255)
    x = x.unsqueeze(0).expand(3, -1, -1) if x.ndim == 2 else x.permute(2, 0, 1)
    mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)
    return (x - mean) / std


def nt_xent(z, temperature: float):
    """z: (2B, d) with rows 2i and 2i+1 from the same group."""
    import torch

    z = torch.nn.functional.normalize(z, dim=1)
    sim = z @ z.t() / temperature
    n = z.shape[0]
    sim = sim.masked_fill(torch.eye(n, dtype=torch.bool, device=z.device), float("-inf"))
    target = torch.arange(n, device=z.device) ^ 1  # partner index
    return torch.nn.functional.cross_entropy(sim, target)


def train_linker(groups: list[np.ndarray], cache, cfg: LinkerConfig, log=print):
    """groups: list of arrays of cache rows, one array per training group with >= 2 images.
    Returns (model, history)."""
    import torch
    import torchvision.transforms.v2 as T

    if len(groups) < 2:
        raise ValueError("need at least two training groups with two or more images each")
    torch.manual_seed(cfg.seed)
    rng = np.random.default_rng(cfg.seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = _model(cfg).to(dev).train()
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    aug = T.Compose([T.RandomResizedCrop(cache.shape[1], scale=(0.8, 1.0), antialias=True), T.RandomHorizontalFlip()])
    history = []
    gpb = min(cfg.groups_per_batch, len(groups))
    for epoch in range(1, cfg.epochs + 1):
        order = rng.permutation(len(groups))
        tot, nb = 0.0, 0
        for s in range(0, len(order) - gpb + 1, gpb):
            xs = []
            for gi in order[s:s + gpb]:
                a, b = rng.choice(groups[gi], size=2, replace=False)
                xs += [aug(_to_tensor(np.asarray(cache[int(a)]))), aug(_to_tensor(np.asarray(cache[int(b)])))]
            x = torch.stack(xs).to(dev)
            with torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == "cuda"):
                z = model(x)
            loss = nt_xent(z.float(), cfg.temperature)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            tot, nb = tot + float(loss.detach()), nb + 1
        history.append({"epoch": epoch, "loss": tot / max(nb, 1)})
        log(f"linker epoch {epoch} loss {tot / max(nb, 1):.4f}")
    return model.eval(), history


def linker_embedder(model, batch: int = 256):
    import torch

    dev = next(model.parameters()).device

    def embed(arrs):
        out = []
        with torch.no_grad():
            for i in range(0, len(arrs), batch):
                x = torch.stack([_to_tensor(np.asarray(a)) for a in arrs[i:i + batch]]).to(dev)
                out.append(model(x).float().cpu().numpy())
        return np.concatenate(out) if out else np.zeros((0, 1), np.float32)

    return embed


def training_groups(frame, min_images: int = 2) -> list[np.ndarray]:
    g = frame.groupby("group_id")["cache_row"].apply(lambda s: np.sort(s.to_numpy()))
    return [v for _, v in sorted(g.items()) if len(v) >= min_images]


class SiameseLinker(Detector):
    name = "siamese_linker"
    version = "own-resnet18-ntxent"
    licence = "own code (Apache-2.0); torchvision ResNet-18 ImageNet weights, terms UNVERIFIED"

    def __init__(self, model):
        self.embed = linker_embedder(model)

    def score(self, queries, references):
        if not references:
            return np.zeros(len(queries))
        return max_cosine(self.embed(queries), self.embed(references)).astype(float)
