"""Collapse Direction, Structural Stress, Drift Velocity and alerts (PRD §5.2 step 5).

Pure numpy on precomputed vectors; never calls the model.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

from daraarvec.config import (
    CLASS_STRUCTURAL,
    DRIFT_WINDOW_HOURS,
    MIN_MODES_FOR_VELOCITY_RED,
    PRESSURE_BETA,
    PRESSURE_HALF_LIFE_HOURS,
    PRESSURE_HORIZON_HOURS,
    MIN_POINTS_FOR_VELOCITY,
    STRESS_MODEL_DEFAULT,
    STRESS_AMBER,
    STRESS_RED,
    THETA_VELOCITY_DEFAULT,
)
from daraarvec.scoring import Anchors, ClassResult, _validate_X


def collapse_direction(anchors: Anchors) -> np.ndarray:
    """d = (mean(F) − n0) / ‖mean(F) − n0‖, shape (D,)."""
    diff = anchors.F.mean(axis=0) - anchors.n0
    norm = np.linalg.norm(diff)
    if norm == 0:
        raise ValueError("mean failure anchor equals n0; collapse direction undefined")
    return diff / norm


def structural_stress(X: np.ndarray, anchors: Anchors, calibrated: bool = True) -> np.ndarray:
    """raw = X·d; calibrated = (raw − n0·d) / (f̄·d − n0·d), f̄ = unnormalized mean(F).

    Calibrated stress maps N0 → 0 and the mean failure anchor → 1. Rows need not be unit
    (a linear projection), so f̄ itself can be scored.
    """
    X = _validate_X(X, anchors, require_unit=False)
    d = collapse_direction(anchors)
    raw = X @ d
    if not calibrated:
        return raw
    lo = float(anchors.n0 @ d)
    hi = float(anchors.F.mean(axis=0) @ d)
    return (raw - lo) / (hi - lo)  # hi − lo = ‖f̄ − n0‖ > 0


def drift_velocity(hours: np.ndarray, s: np.ndarray,
                   window_hours: float = DRIFT_WINDOW_HOURS) -> np.ndarray:
    """Rolling OLS slope of s vs hours over [hours[i] − window, hours[i]]. Units: stress/hour."""
    h = np.asarray(hours, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    if h.shape != s.shape or h.ndim != 1:
        raise ValueError(f"hours and s must be equal-length 1-D arrays, got {h.shape}, {s.shape}")
    if h.size and np.any(np.diff(h) < 0):
        raise ValueError("hours must be sorted ascending")
    lo_idx = np.searchsorted(h, h - window_hours, side="left")
    hi_idx = np.searchsorted(h, h, side="right")
    out = np.zeros_like(h)
    for i in range(h.size):
        hw, sw = h[lo_idx[i]:hi_idx[i]], s[lo_idx[i]:hi_idx[i]]
        if hw.size < 2:
            continue
        hc = hw - hw.mean()
        var = float(hc @ hc)
        if var <= 1e-12:
            continue
        out[i] = float(hc @ (sw - sw.mean())) / var
    return out


def alert_level(s: float, velocity: float, active_modes: int,
                theta_velocity: float = THETA_VELOCITY_DEFAULT) -> str:
    if s >= STRESS_RED or (velocity > theta_velocity and active_modes >= MIN_MODES_FOR_VELOCITY_RED):
        return "RED"
    if s >= STRESS_AMBER:
        return "AMBER"
    return "GREEN"


@dataclass(frozen=True)
class TimelinePoint:
    token_id: str
    timestamp: str
    hours: float
    stress: float                      # stress_model="pressure": asset Collapse Pressure; "report": per-report s
    velocity: float
    active_failure_modes: list[str]
    alert_level: str                   # per-ticket (contract: Routine reports always GREEN)
    report_stress: float = 0.0         # this report's own calibrated stress (both models)
    asset_alert_level: str = "GREEN"   # asset state at this instant (chart colour), from stress/velocity


def collapse_pressure(hours: np.ndarray, report_stress: np.ndarray, structural: np.ndarray,
                      cluster_ids: list[str | None] | None = None,
                      beta: float = PRESSURE_BETA,
                      half_life_hours: float = PRESSURE_HALF_LIFE_HOURS,
                      horizon_hours: float = PRESSURE_HORIZON_HOURS) -> np.ndarray:
    """Corroborated Collapse Pressure P(t_i) ∈ [0, 1) at each report time (hours sorted ascending).

    Noisy-OR over earlier-or-equal Structural-Risk reports j:
        P_i = 1 − Π_j (1 − β · clip(s_j, 0, 1) · 2^(−(t_i − t_j)/half_life)) ^ e_j
    e_j = 1/√k_j, k_j = members of j's cluster inside the horizon, so k cross-lingual retellings of
    one observation weigh like √k witnesses (echo discount) — dedup feeds risk, not just display.
    β ≤ STRESS_AMBER means no single report, however alarming, reaches AMBER on its own.
    """
    h = np.asarray(hours, dtype=np.float64)
    s = np.clip(np.asarray(report_stress, dtype=np.float64), 0.0, 1.0)
    st = np.asarray(structural, dtype=bool)
    if not (h.shape == s.shape == st.shape) or h.ndim != 1:
        raise ValueError("hours, report_stress, structural must be equal-length 1-D arrays")
    if h.size and np.any(np.diff(h) < 0):
        raise ValueError("hours must be sorted ascending")
    if not 0 < beta < 1:
        raise ValueError("beta must be in (0, 1)")
    cids = list(cluster_ids) if cluster_ids is not None else [None] * h.size
    if len(cids) != h.size:
        raise ValueError("cluster_ids length mismatch")
    out = np.zeros_like(h)
    for i in range(h.size):
        js = [j for j in range(i + 1) if st[j] and h[i] - h[j] <= horizon_hours]
        if not js:
            continue
        counts: dict[str, int] = {}
        for j in js:
            if cids[j] is not None:
                counts[cids[j]] = counts.get(cids[j], 0) + 1
        log_keep = 0.0
        for j in js:
            k = counts.get(cids[j], 1) if cids[j] is not None else 1
            p = beta * s[j] * 0.5 ** ((h[i] - h[j]) / half_life_hours)
            log_keep += np.log1p(-p) / np.sqrt(k)
        out[i] = 1.0 - np.exp(log_keep)
    return out


def _parse_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"timestamp lacks a UTC offset: {ts!r}")
    return dt.astimezone(timezone.utc)


def asset_timeline(token_ids: list[str], timestamps: list[str], X: np.ndarray,
                   results: list[ClassResult], anchors: Anchors,
                   theta_velocity: float = THETA_VELOCITY_DEFAULT,
                   window_hours: float = DRIFT_WINDOW_HOURS,
                   cluster_ids: list[str | None] | None = None,
                   stress_model: str = STRESS_MODEL_DEFAULT) -> list[TimelinePoint]:
    """Timeline for one asset, sorted by time (hours measured from the earliest report).

    stress_model="report" (PRD v1): stress = each report's own calibrated s. One alarming report
      can turn the asset RED.
    stress_model="pressure" (v2, default): stress = Corroborated Collapse Pressure (see
      collapse_pressure); cluster_ids (same order as token_ids) enable the echo discount.
    Velocity, active modes and alerts use Structural-Risk reports only. Routine reports keep
    alert_level "GREEN" (ticket contract) but carry asset_alert_level for the chart.
    """
    if stress_model not in ("pressure", "report"):
        raise ValueError(f"stress_model must be 'pressure' or 'report', got {stress_model!r}")
    n = len(token_ids)
    if not (len(timestamps) == len(results) == n):
        raise ValueError("token_ids, timestamps and results must have equal length")
    if cluster_ids is not None and len(cluster_ids) != n:
        raise ValueError("cluster_ids must align with token_ids")
    if n == 0:
        return []
    X = _validate_X(X, anchors)
    if X.shape[0] != n:
        raise ValueError(f"X has {X.shape[0]} rows, expected {n}")

    utc = [_parse_utc(t) for t in timestamps]
    order = sorted(range(n), key=lambda i: utc[i])  # stable for ties
    t0 = utc[order[0]]
    hours = np.array([(utc[i] - t0).total_seconds() / 3600.0 for i in order])
    report_s = structural_stress(X[order], anchors)
    res = [results[i] for i in order]
    is_struct = np.array([r.classification == CLASS_STRUCTURAL for r in res])
    if stress_model == "pressure":
        cids = [cluster_ids[i] for i in order] if cluster_ids is not None else None
        stress = collapse_pressure(hours, report_s, is_struct, cids)
    else:
        stress = report_s

    sidx = np.flatnonzero(is_struct)
    s_vel = drift_velocity(hours[sidx], stress[sidx], window_hours)

    points: list[TimelinePoint] = []
    last_vel, last_modes = 0.0, []
    k = 0  # position within sidx
    for j, i in enumerate(order):
        if is_struct[j]:
            h = hours[j]
            in_win = [res[m].failure_mode for m in sidx[: k + 1] if hours[m] >= h - window_hours]
            modes = sorted({m for m in in_win if m is not None})
            vel = float(s_vel[k])
            if stress_model == "pressure":
                # v2: velocity may only escalate an asset that is already AMBER, and only when the
                # slope rests on ≥ MIN_POINTS_FOR_VELOCITY structural reports in the window.
                n_win = int(np.sum(hours[sidx[: k + 1]] >= h - window_hours))
                v_eff = vel if (n_win >= MIN_POINTS_FOR_VELOCITY and stress[j] >= STRESS_AMBER) else 0.0
                level = alert_level(float(stress[j]), v_eff, len(modes), theta_velocity)
            else:
                level = alert_level(float(stress[j]), vel, len(modes), theta_velocity)
            last_vel, last_modes = vel, modes
            k += 1
            asset_level = level
        else:
            vel, modes, level = last_vel, list(last_modes), "GREEN"
            asset_level = (alert_level(float(stress[j]), 0.0, len(modes), theta_velocity)
                           if stress_model == "pressure" else "GREEN")
        points.append(TimelinePoint(
            token_id=token_ids[i], timestamp=timestamps[i], hours=float(hours[j]),
            stress=float(stress[j]), velocity=vel, active_failure_modes=modes, alert_level=level,
            report_stress=float(report_s[j]), asset_alert_level=asset_level,
        ))
    return points


def first_alert(timeline: list[TimelinePoint], level: str = "RED") -> TimelinePoint | None:
    """Earliest point at `level` (timeline is time-sorted by asset_timeline)."""
    return next((p for p in sorted(timeline, key=lambda p: p.hours) if p.alert_level == level), None)
