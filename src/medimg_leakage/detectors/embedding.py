"""Embedding-similarity detectors.

EmbeddingDetector: score = max cosine similarity between the query's embedding and any T embedding.
PhashEmbedding:    the pre-registered "pHash + pretrained-embedding" detector; score = max(pHash
                   similarity, cosine similarity), so either signal can flag a pair.

The embedding model is passed in as a callable (list of uint8 arrays -> (n, d) float array), so the same
code serves ImageNet features, SelfClean's DINO backbone or the siamese linker. The default model and the
licence of its weights must be recorded in registers/detector_register.csv before use (UNVERIFIED now).
"""
from __future__ import annotations

import numpy as np

from .base import Detector
from .hashing import HashBaseline


def l2n(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def max_cosine(q: np.ndarray, r: np.ndarray, chunk: int = 4096) -> np.ndarray:
    q, r = l2n(q), l2n(r)
    out = np.empty(len(q), dtype=np.float32)
    for i in range(0, len(q), chunk):
        out[i:i + chunk] = np.clip((q[i:i + chunk] @ r.T).max(axis=1), -1.0, 1.0)
    return out


class EmbeddingDetector(Detector):
    def __init__(self, embed, name="embedding", version="", licence=""):
        self.embed, self.name, self.version, self.licence = embed, name, version, licence

    def score(self, queries, references):
        if not references:
            return np.zeros(len(queries))
        return max_cosine(self.embed(queries), self.embed(references)).astype(float)


class PhashEmbedding(Detector):
    name = "phash_embedding"

    def __init__(self, embed, version="", licence=""):
        self.hash = HashBaseline()
        self.emb = EmbeddingDetector(embed)
        self.version, self.licence = version, licence

    def score(self, queries, references):
        return np.maximum(self.hash.score(queries, references), self.emb.score(queries, references))


def torchvision_embedder(arch: str = "resnet50", batch: int = 128, device: str | None = None):
    """ImageNet-pretrained torchvision backbone, penultimate features, 224 px input. Weights: torchvision
    "DEFAULT" for the arch; their terms are UNVERIFIED and must be checked before use."""
    import torch
    import torchvision

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    m = getattr(torchvision.models, arch)(weights="DEFAULT")
    if hasattr(m, "fc"):
        m.fc = torch.nn.Identity()
    else:
        m.classifier = torch.nn.Identity()
    m = m.to(dev).eval()
    mean = torch.tensor([0.485, 0.456, 0.406], device=dev).view(1, 3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225], device=dev).view(1, 3, 1, 1)

    def embed(arrs):
        outs = []
        with torch.no_grad():
            for i in range(0, len(arrs), batch):
                x = torch.from_numpy(np.stack(arrs[i:i + batch])).to(dev).float().div_(255)
                x = x.unsqueeze(1).expand(-1, 3, -1, -1) if x.ndim == 3 else x.permute(0, 3, 1, 2)
                outs.append(m((x - mean) / std).float().cpu().numpy())
        return np.concatenate(outs) if outs else np.zeros((0, 1), np.float32)

    return embed
