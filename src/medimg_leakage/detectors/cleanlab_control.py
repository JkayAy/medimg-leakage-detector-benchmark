"""Negative control: Cleanlab 2.9.0 (Apache-2.0) label-issue scores (prereg v0.5 sections 3 and 5.4).

Cleanlab looks for label errors, not for train/test overlap, so it should not reduce same-patient
inflation. Score = 1 - label quality, from out-of-sample probabilities of a logistic regression on frozen
image embeddings (k-fold within the training set; T is never used). Higher = more likely a label issue.
The score ignores the reference set by design; that is what makes it a control.
"""
from __future__ import annotations

import numpy as np


class CleanlabControl:
    name = "cleanlab_control"
    version = "cleanlab-2.9.0+sklearn-logreg-5fold"
    licence = "Apache-2.0 (cleanlab); BSD-3-Clause (scikit-learn)"

    def __init__(self, embed, folds: int = 5, seed: int = 0):
        self.embed, self.folds, self.seed = embed, folds, seed

    def oof_probs(self, X: np.ndarray, Y: np.ndarray, multilabel: bool) -> np.ndarray:
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import KFold

        n_out = Y.shape[1] if multilabel else int(Y.max()) + 1
        P = np.zeros((len(X), n_out))
        for tr, te in KFold(self.folds, shuffle=True, random_state=self.seed).split(X):
            if multilabel:
                for j in range(n_out):
                    y = Y[tr, j]
                    if y.min() == y.max():
                        P[te, j] = float(y[0])
                        continue
                    m = LogisticRegression(max_iter=1000).fit(X[tr], y)
                    P[te, j] = m.predict_proba(X[te])[:, 1]
            else:
                m = LogisticRegression(max_iter=1000).fit(X[tr], Y[tr])
                P[np.ix_(te, m.classes_)] = m.predict_proba(X[te])
        return P

    def score_labels(self, images: list[np.ndarray], Y: np.ndarray, multilabel: bool) -> np.ndarray:
        X = np.asarray(self.embed(images), dtype=np.float64)
        P = self.oof_probs(X, Y, multilabel)
        if multilabel:
            from cleanlab.multilabel_classification.rank import get_label_quality_scores
            labels = [list(np.nonzero(r)[0]) for r in Y]
            q = get_label_quality_scores(labels, np.clip(P, 1e-6, 1 - 1e-6))
        else:
            from cleanlab.rank import get_label_quality_scores
            P = np.clip(P, 1e-9, None)
            q = get_label_quality_scores(Y.astype(int), P / P.sum(1, keepdims=True))
        return 1.0 - np.asarray(q, float)
