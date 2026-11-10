"""Negative control: Cleanlab 2.9.0 (Apache-2.0) label-issue scores (prereg v0.5 sections 3 and 5.4).

Cleanlab looks for label errors, not for train/test overlap, so it should not reduce same-patient
inflation. Score = 1 - label quality, from out-of-sample probabilities of a logistic regression on frozen
ImageNet ResNet-50 embeddings (k-fold within the training set; T is never used). Higher = more likely a
label issue. Within each fold the features are standardised and reduced to at most 256 PCA components,
fitted on that fold's training part only; without this the 2,048-d logistic regression took 18 min on
HAM10000 (dry run 10) and would take hours on NIH.
The score ignores the reference set by design; that is what makes it a control.
"""
from __future__ import annotations

import numpy as np


class CleanlabControl:
    name = "cleanlab_control"
    version = "cleanlab-2.9.0+sklearn-scaler-pca256-logreg-5fold"
    licence = "Apache-2.0 (cleanlab); BSD-3-Clause (scikit-learn)"

    def __init__(self, embed=None, folds: int = 5, seed: int = 0, pca_dim: int = 256):
        self.embed, self.folds, self.seed, self.pca_dim = embed, folds, seed, pca_dim

    def _model(self, n_train: int, d: int):
        from sklearn.decomposition import PCA
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        k = min(self.pca_dim, d, n_train - 1)
        return make_pipeline(StandardScaler(), PCA(k, svd_solver="randomized", random_state=self.seed),
                             LogisticRegression(max_iter=1000))

    def oof_probs(self, X: np.ndarray, Y: np.ndarray, multilabel: bool) -> np.ndarray:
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
                    m = self._model(len(tr), X.shape[1]).fit(X[tr], y)
                    P[te, j] = m.predict_proba(X[te])[:, 1]
            else:
                m = self._model(len(tr), X.shape[1]).fit(X[tr], Y[tr])
                P[np.ix_(te, m.classes_)] = m.predict_proba(X[te])
        return P

    def score_labels(self, images: list[np.ndarray], Y: np.ndarray, multilabel: bool) -> np.ndarray:
        return self.score_features(np.asarray(self.embed(images), dtype=np.float64), Y, multilabel)

    def score_features(self, X: np.ndarray, Y: np.ndarray, multilabel: bool) -> np.ndarray:
        """Same as score_labels, from precomputed embeddings (rows aligned with Y)."""
        X = np.asarray(X, dtype=np.float64)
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
