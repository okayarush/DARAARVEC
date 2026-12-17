"""Structural Failure Fingerprint: one evidence trajectory per failure mode F1–F5.

Why per mode: the PRD's single collapse direction d = unit(mean(F) − n0) averages five mechanisms that
point in different directions (lens anchor–anchor cosines are far from 1), so one F1 report and one F4
report move the same scalar. Here each mode i gets its own direction d_i = unit(f_i − n0) and its own
Corroborated Pressure, computed with the same noisy-OR, half-life and echo discount as drift.collapse_pressure.

What these numbers ARE: how strongly, how independently and how recently citizens describe mechanism i.
What they are NOT: probabilities of physical failure. Every UI surface carries that caveat.
"""
from __future__ import annotations

import numpy as np

from daraarvec.config import (DRIFT_WINDOW_HOURS, FAILURE_IDS, MIN_POINTS_FOR_VELOCITY, PRESSURE_BETA,
                              PRESSURE_HALF_LIFE_HOURS, PRESSURE_HORIZON_HOURS)
from daraarvec.scoring import Anchors

CAVEAT = ("Measures how the semantic content of citizen reports is changing — not the physical "
          "deterioration of the structure. Not a failure probability.")


def mode_directions(anchors: Anchors) -> np.ndarray:
    """(5, D): d_i = unit(f_i − n0)."""
    D = anchors.F - anchors.n0[None, :]
    return D / np.linalg.norm(D, axis=1, keepdims=True)


def mode_stress(X: np.ndarray, anchors: Anchors) -> np.ndarray:
    """(n, 5) calibrated per-mode stress, n0 → 0 and f_i → 1 on its own axis (clipped to [0, 1])."""
    Dm = mode_directions(anchors)
    raw = np.asarray(X, dtype=np.float64) @ Dm.T
    lo = np.einsum("d,kd->k", anchors.n0, Dm)
    hi = np.einsum("kd,kd->k", anchors.F, Dm)
    return np.clip((raw - lo) / (hi - lo), 0.0, 1.0)


def pressure_at(q: float, hours: np.ndarray, s: np.ndarray, member: np.ndarray, cids: list,
                beta: float = PRESSURE_BETA, half_life: float = PRESSURE_HALF_LIFE_HOURS,
                horizon: float = PRESSURE_HORIZON_HOURS, exclude_cluster=None) -> float:
    """Noisy-OR pressure at query time q over reports j with member[j], t_j ≤ q, q − t_j ≤ horizon.

    Same formula as drift.collapse_pressure, but evaluable at any time (hourly replay grid) and with
    an optional cluster left out (jackknife band)."""
    js = [j for j in range(len(hours)) if member[j] and hours[j] <= q and q - hours[j] <= horizon
          and (exclude_cluster is None or cids[j] != exclude_cluster)]
    if not js:
        return 0.0
    counts: dict = {}
    for j in js:
        if cids[j] is not None:
            counts[cids[j]] = counts.get(cids[j], 0) + 1
    log_keep = 0.0
    for j in js:
        k = counts.get(cids[j], 1) if cids[j] is not None else 1
        p = beta * float(np.clip(s[j], 0, 1)) * 0.5 ** ((q - hours[j]) / half_life)
        log_keep += np.log1p(-p) / np.sqrt(k)
    return float(1.0 - np.exp(log_keep))


def _slope(h: np.ndarray, y: np.ndarray) -> float | None:
    if h.size < MIN_POINTS_FOR_VELOCITY:
        return None
    hc = h - h.mean()
    var = float(hc @ hc)
    return None if var <= 1e-12 else float(hc @ (y - y.mean())) / var


def evidence_label(n_independent: int, pressure: float) -> str:
    if n_independent == 0:
        return "NO EVIDENCE"
    if n_independent == 1:
        return "SINGLE OBSERVATION"
    return "CORROBORATED" if n_independent >= 3 and pressure >= 0.2 else "THIN"


def fingerprint_at(q: float, hours: np.ndarray, modes: list, ms: np.ndarray, cids: list, scripts: list,
                   margins: np.ndarray, near_miss_modes: list | None = None) -> list[dict]:
    """Fingerprint of one asset at time q (hours since the asset's first report).

    modes[j]: assigned failure mode or None (routine). ms: (n, 5) mode_stress. cids: cluster id or None.
    near_miss_modes[j]: nearest mode if report j is a near-miss, else None (sub-threshold sightings).
    """
    out = []
    for k, mid in enumerate(FAILURE_IDS):
        member = np.array([m == mid for m in modes])
        live = member & (hours <= q)
        idx = np.flatnonzero(live)
        p = pressure_at(q, hours, ms[:, k], member, cids)
        clusters = {cids[j] if cids[j] is not None else f"_solo{j}" for j in idx}
        # jackknife: pressure with the single most influential independent observation removed
        lo = p
        for c in {cids[j] for j in idx if cids[j] is not None}:
            lo = min(lo, pressure_at(q, hours, ms[:, k], member, cids, exclude_cluster=c))
        for j in idx:
            if cids[j] is None:
                m2 = member.copy()
                m2[j] = False
                lo = min(lo, pressure_at(q, hours, ms[:, k], m2, cids))
        win = idx[hours[idx] >= q - DRIFT_WINDOW_HOURS]
        series = np.array([pressure_at(hours[j], hours, ms[:, k], member, cids) for j in win])
        slope = _slope(hours[win], series) if win.size else None
        nm = sum(1 for j, m in enumerate(near_miss_modes or []) if m == mid and hours[j] <= q)
        out.append({
            "mode": mid, "pressure": round(p, 4), "band_low": round(lo, 4),
            "n_reports": int(idx.size), "n_independent": len(clusters),
            "scripts": sorted({scripts[j] for j in idx}),
            "peak_margin": round(float(margins[idx].max()), 4) if idx.size else None,
            "slope_per_h": None if slope is None else round(slope, 5),
            "slope_status": "ok" if slope is not None else f"insufficient (<{MIN_POINTS_FOR_VELOCITY} reports in {DRIFT_WINDOW_HOURS} h)",
            "near_miss_sightings": nm,
            "evidence": evidence_label(len(clusters), p),
        })
    return out
