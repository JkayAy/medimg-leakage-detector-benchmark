"""Baseline detector: SHA-256 exact match plus perceptual hash (pHash) Hamming similarity.

Score = 1.0 for a byte-identical pixel array, otherwise 1 - (min Hamming distance to T) / 64.
ImageHash 4.3.2 (BSD-2-Clause) computes the 64-bit pHash.
"""
from __future__ import annotations

import hashlib

import numpy as np

from .base import Detector

_POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def array_sha256(a: np.ndarray) -> str:
    a = np.ascontiguousarray(a)
    return hashlib.sha256(str(a.shape).encode() + str(a.dtype).encode() + a.tobytes()).hexdigest()


def phash_bits(a: np.ndarray) -> np.ndarray:
    """64-bit pHash as 8 bytes (uint8)."""
    import imagehash
    from PIL import Image

    h = imagehash.phash(Image.fromarray(a))
    return np.packbits(h.hash.flatten().astype(np.uint8))


def min_hamming(q: np.ndarray, r: np.ndarray, chunk: int = 2048) -> np.ndarray:
    """q: (n, 8) uint8, r: (m, 8) uint8 -> (n,) minimum Hamming distance to any row of r."""
    out = np.empty(len(q), dtype=np.int32)
    for i in range(0, len(q), chunk):
        x = np.bitwise_xor(q[i:i + chunk, None, :], r[None, :, :])  # (c, m, 8)
        out[i:i + chunk] = _POP[x].sum(axis=2, dtype=np.int32).min(axis=1)
    return out


class HashBaseline(Detector):
    name = "hash_baseline"
    version = "sha256+ImageHash-4.3.2-phash"
    licence = "own code; ImageHash BSD-2-Clause"

    def score(self, queries, references):
        if not references:
            return np.zeros(len(queries))
        ref_sha = {array_sha256(r) for r in references}
        exact = np.array([array_sha256(q) in ref_sha for q in queries])
        qh = np.stack([phash_bits(q) for q in queries]) if queries else np.zeros((0, 8), np.uint8)
        rh = np.stack([phash_bits(r) for r in references])
        sim = 1.0 - min_hamming(qh, rh) / 64.0
        return np.where(exact, 1.0, sim)
