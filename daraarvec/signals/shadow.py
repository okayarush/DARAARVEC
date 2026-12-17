"""Morbi Shadow Index — similarity of an asset's stress *trajectory* to Morbi's pre-collapse curve.

Text is not compared: only the s(t) curve (Phase 2/v2 Collapse Pressure) resampled hourly from each
asset's onset. Similarity = geometric mean of
  * shape:  Pearson correlation of the two curves (clipped at 0)       — "does it bend the same way"
  * level:  exp(−d / SHADOW_LEVEL_SCALE), d = mean |Δ| along a banded DTW path — "is it as high, allowing
            ±12 h slack". Assumption: a linear 1 − d scored a flat chronic asset at 0.73 (any curve rising from
            0 looks Morbi-ish); scale = ⅓ of the AMBER band (0.10) makes a one-third-band gap cost e⁻¹
Zero-shot: nothing is fitted to the other assets; the Morbi curve is the only reference.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np

from daraarvec.config import (CLASS_STRUCTURAL, SHADOW_BAND_HOURS, SHADOW_FLAG, SHADOW_GRID_HOURS,
                              SHADOW_LEVEL_SCALE, SHADOW_MIN_HOURS, SHADOW_SUSTAIN_HOURS)
from daraarvec.drift import collapse_pressure, structural_stress
from daraarvec.scoring import Anchors, ClassResult


def pressure_curve(timestamps: list[str], X: np.ndarray, results: list[ClassResult], anchors: Anchors,
                   onset: str, end: str | None = None, cluster_ids: list[str | None] | None = None,
                   step_hours: float = SHADOW_GRID_HOURS) -> tuple[np.ndarray, np.ndarray]:
    """Hourly Collapse Pressure from onset to end (default: last report).

    Grid instants are inserted as non-structural pseudo-reports, so collapse_pressure returns the decayed
    pressure there — the same formula as the alert timeline, just sampled on a regular clock.
    """
    t0 = datetime.fromisoformat(onset)
    hrs = np.array([(datetime.fromisoformat(t) - t0).total_seconds() / 3600 for t in timestamps])
    t_end = (datetime.fromisoformat(end) - t0).total_seconds() / 3600 if end else float(hrs.max(initial=0.0))
    grid = np.arange(0.0, t_end + 1e-9, step_hours)
    s = structural_stress(X, anchors) if len(timestamps) else np.zeros(0)
    st = np.array([r.classification == CLASS_STRUCTURAL for r in results], dtype=bool)
    cids = list(cluster_ids) if cluster_ids is not None else [None] * len(timestamps)
    allh = np.concatenate([hrs, grid])
    alls = np.concatenate([s, np.zeros(grid.size)])
    allst = np.concatenate([st, np.zeros(grid.size, dtype=bool)])
    allc = cids + [None] * grid.size
    order = np.argsort(allh, kind="stable")
    p = collapse_pressure(allh[order], alls[order], allst[order], [allc[i] for i in order])
    is_grid = np.concatenate([np.zeros(hrs.size, bool), np.ones(grid.size, bool)])[order]
    return grid, p[is_grid]


def dtw_mean_abs(a: np.ndarray, b: np.ndarray, band: int = SHADOW_BAND_HOURS) -> float:
    """Banded (Sakoe–Chiba) DTW with |a_i − b_j| cost; returns total cost / path length."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n, m = a.size, b.size
    if n == 0 or m == 0:
        raise ValueError("empty curve")
    band = max(band, abs(n - m))
    D = np.full((n + 1, m + 1), np.inf)
    L = np.zeros((n + 1, m + 1))
    D[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(max(1, i - band), min(m, i + band) + 1):
            c = abs(a[i - 1] - b[j - 1])
            k = int(np.argmin((D[i - 1, j - 1], D[i - 1, j], D[i, j - 1])))
            pi, pj = ((i - 1, j - 1), (i - 1, j), (i, j - 1))[k]
            D[i, j], L[i, j] = D[pi, pj] + c, L[pi, pj] + 1
    return float(D[n, m] / L[n, m])


def shadow_similarity(curve: np.ndarray, ref: np.ndarray, band: int = SHADOW_BAND_HOURS) -> dict:
    n = min(len(curve), len(ref))
    a, b = np.asarray(curve[:n], float), np.asarray(ref[:n], float)
    corr = float(np.corrcoef(a, b)[0, 1]) if n > 2 and a.std() > 1e-9 and b.std() > 1e-9 else 0.0
    d = dtw_mean_abs(a, b, band)
    level = float(np.exp(-d / SHADOW_LEVEL_SCALE))
    return {"corr": corr, "dtw_mean_abs": d, "level": level,
            "shadow_index": float(np.sqrt(max(corr, 0.0) * level))}


def running_shadow_index(curve: np.ndarray, ref: np.ndarray, min_hours: int = SHADOW_MIN_HOURS,
                         band: int = SHADOW_BAND_HOURS) -> np.ndarray:
    """Index at each hour t using only curve[0:t] vs ref[0:t] (what a live system knows at t); NaN before min_hours."""
    n = min(len(curve), len(ref))
    out = np.full(n, np.nan)
    for t in range(min_hours, n):
        out[t] = shadow_similarity(curve[:t + 1], ref[:t + 1], band)["shadow_index"]
    return out


def first_shadow_flag(running: np.ndarray, threshold: float = SHADOW_FLAG,
                      sustain_hours: int = SHADOW_SUSTAIN_HOURS) -> int | None:
    """First hour at which the running index has stayed ≥ threshold for sustain_hours consecutive hours."""
    on = np.nan_to_num(np.asarray(running, float), nan=-1.0) >= threshold
    run = 0
    for t, v in enumerate(on):
        run = run + 1 if v else 0
        if run >= sustain_hours:
            return t
    return None
