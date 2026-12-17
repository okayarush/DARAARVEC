"""2D PCA for the Confusion Zone (PRD Module 4). numpy SVD only — no sklearn/UMAP."""
from __future__ import annotations

import numpy as np


def pca_2d(X: np.ndarray, fit_on: np.ndarray | None = None) -> tuple[np.ndarray, dict]:
    """Project X onto the top-2 principal axes of `fit_on` (default: X itself).

    Returns (n, 2) coords and {"components": (2, D) list, "mean": (D,) list,
    "explained_variance_ratio": [a, b]} (ratios of total variance of `fit_on`).
    Signs are fixed so each component's largest-|loading| entry is positive (deterministic).
    """
    X = np.asarray(X, dtype=np.float64)
    F = X if fit_on is None else np.asarray(fit_on, dtype=np.float64)
    if F.ndim != 2 or F.shape[0] < 2 or X.ndim != 2 or X.shape[1] != F.shape[1]:
        raise ValueError(f"need 2-D arrays with matching width and ≥2 fit rows, got {X.shape}, {F.shape}")
    mean = F.mean(axis=0)
    _, s, Vt = np.linalg.svd(F - mean, full_matrices=False)
    comps = Vt[:2].copy()
    if comps.shape[0] < 2:  # D == 1
        comps = np.vstack([comps, np.zeros_like(comps)])
    for k in range(2):
        j = int(np.argmax(np.abs(comps[k])))
        if comps[k, j] < 0:
            comps[k] = -comps[k]
    var = s ** 2
    total = float(var.sum())
    evr = [float(var[k] / total) if total > 0 and k < var.size else 0.0 for k in range(2)]
    coords = (X - mean) @ comps.T
    return coords, {"components": comps.tolist(), "mean": mean.tolist(), "explained_variance_ratio": evr}
