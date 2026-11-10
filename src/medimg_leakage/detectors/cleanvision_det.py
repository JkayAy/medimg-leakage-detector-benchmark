"""CleanVision 0.3.7 (Apache-2.0) duplicate detector.

CleanVision reports exact-duplicate sets (MD5 of pixels) and near-duplicate sets (perceptual-hash equality,
library defaults); it gives no continuous similarity. Score for a query: 1.0 if it shares an exact set with
a T image, 0.9 if it shares only a near-duplicate set, else 0.0. The calibration rule then chooses between
the two non-zero levels. Images are written as lossless PNGs, so only logged perturbations differ.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

from .base import Detector


class CleanVisionDetector(Detector):
    name = "cleanvision"
    version = "cleanvision-0.3.7-defaults"
    licence = "Apache-2.0"

    def __init__(self, n_jobs: int = 1):
        self.n_jobs = n_jobs

    def score(self, queries, references):
        from cleanvision import Imagelab
        from PIL import Image

        if not references:
            return np.zeros(len(queries))
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for i, a in enumerate(list(queries) + list(references)):
                p = Path(d) / f"{i:07d}.png"
                Image.fromarray(np.asarray(a)).save(p)
                paths.append(str(p))
            lab = Imagelab(filepaths=paths)
            lab.find_issues({"exact_duplicates": {}, "near_duplicates": {}}, n_jobs=self.n_jobs, verbose=False)
            nq = len(queries)
            idx = {p: i for i, p in enumerate(paths)}
            score = np.zeros(nq)
            for kind, level in (("near_duplicates", 0.9), ("exact_duplicates", 1.0)):
                for s in lab.info[kind]["sets"]:
                    members = [idx[str(Path(p))] for p in s if str(Path(p)) in idx]
                    if any(m >= nq for m in members):  # set contains a T image
                        for m in members:
                            if m < nq:
                                score[m] = max(score[m], level)
        return score
