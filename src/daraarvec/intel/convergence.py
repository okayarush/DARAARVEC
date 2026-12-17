"""Language Convergence Index (LCI): do independent people, writing in different languages, describe the
same mechanism on the same asset at about the same time?

For one (asset, failure mode) and a trailing window, over the structural reports assigned to that mode:

  clusters c   = mode-gated incident clusters (same observation retold → one cluster)
  n_eff        = Σ_c √|c|                       echo-discounted witnesses (same discount as Collapse Pressure)
  V            = 1 − exp(−n_eff / 3)            volume saturation: 1 witness 0.28, 3 → 0.63, 6 → 0.86
  D            = 1 − Σ_s p_s²                   Gini–Simpson diversity of the ORIGINATING script of each
                                                cluster (its earliest report) — retelling one observation in
                                                four languages does not raise D
  A            = mean cosine of each cluster centroid to the mode anchor (lens space), clipped to [0, 1]
                 — how clearly the independent observations describe THIS mechanism. (A pairwise-centroid
                 definition was rejected: it is undefined for one cluster and on a different scale, which made
                 a lone report outscore four corroborating ones.)
  T            = exp(−IQR(first-seen times of clusters) / 24 h)    temporal compactness
  LCI          = V · (0.5 + 0.5·D) · A · T  ∈ [0, 1]

Design choices are tested in tests/test_intel.py (duplicate insensitivity, diversity monotonicity) and measured
on the replay in evaluation/outputs/lci_validation.md. LCI is a descriptive index, not a probability.
"""
from __future__ import annotations

import numpy as np

LCI_WINDOW_HOURS = 72.0
VOLUME_SCALE = 3.0


def lci(hours: np.ndarray, Z: np.ndarray, cids: list, scripts: list, anchor: np.ndarray) -> dict:
    """All inputs are restricted to the reports of one (asset, mode) inside the window."""
    n = len(hours)
    if n == 0:
        return {"lci": 0.0, "n_reports": 0, "n_clusters": 0, "n_eff": 0.0, "V": 0.0, "D": 0.0, "A": 0.0,
                "T": 0.0, "origin_scripts": {}}
    groups: dict = {}
    for j in range(n):
        groups.setdefault(cids[j] if cids[j] is not None else f"_solo{j}", []).append(j)
    sizes = np.array([len(g) for g in groups.values()], dtype=float)
    n_eff = float(np.sqrt(sizes).sum())
    V = 1.0 - np.exp(-n_eff / VOLUME_SCALE)

    origins = [scripts[min(g, key=lambda j: hours[j])] for g in groups.values()]
    uniq, cnt = np.unique(origins, return_counts=True)
    p = cnt / cnt.sum()
    D = float(1.0 - (p ** 2).sum())

    cent = np.array([Z[g].mean(axis=0) for g in groups.values()])
    cent = cent / np.linalg.norm(cent, axis=1, keepdims=True)
    A = float(np.clip((cent @ anchor).mean(), 0.0, 1.0))

    first = np.array([min(hours[j] for j in g) for g in groups.values()])
    iqr = float(np.subtract(*np.percentile(first, [75, 25]))) if len(first) >= 2 else 0.0
    T = float(np.exp(-iqr / 24.0))
    val = V * (0.5 + 0.5 * D) * A * T
    return {"lci": round(float(val), 4), "n_reports": n, "n_clusters": len(groups), "n_eff": round(n_eff, 3),
            "V": round(float(V), 4), "D": round(D, 4), "A": round(A, 4), "T": round(T, 4),
            "origin_scripts": {str(u): int(c) for u, c in zip(uniq, cnt)}}


def lci_at(q: float, hours: np.ndarray, Z: np.ndarray, modes: list, mode: str, cids: list, scripts: list,
           anchor: np.ndarray, window: float = LCI_WINDOW_HOURS) -> dict:
    idx = [j for j in range(len(hours)) if modes[j] == mode and q - window <= hours[j] <= q]
    return lci(hours[idx], Z[idx], [cids[j] for j in idx], [scripts[j] for j in idx], anchor)
