"""Common detector interface.

A detector scores each training-side image for how likely it is to leak the test set T. The score is
the maximum similarity to any image in T (higher = more likely a leak). Cleaning removes training rows
whose score is at or above the detector's threshold, which is chosen on the calibration split only
(see thresholds.py). Detectors never see labels of T and never see which rows were injected.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class Detector(ABC):
    name: str = "base"
    version: str = ""
    licence: str = ""

    def fit(self, pool: list[np.ndarray]) -> "Detector":
        """Optional one-off fitting on the fixed image pool for the dataset (prereg: fit once)."""
        return self

    @abstractmethod
    def score(self, queries: list[np.ndarray], references: list[np.ndarray]) -> np.ndarray:
        """Return one float per query: max similarity to any reference image."""

    def describe(self) -> dict:
        return {"name": self.name, "version": self.version, "licence": self.licence}
