"""Drift Jerk — second derivative of Structural Stress, d²s/dt², alongside the existing ds/dt.

Naming: the brief calls d²s/dt² "jerk"; physically it is acceleration. Kept as "jerk" for the UI.
Morbi signature: failures compound (curvature > 0) in the final days rather than declining linearly, so a
positive, rising d²s/dt² escalates an AMBER asset to RED before s(t) itself crosses STRESS_RED.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from daraarvec.config import DRIFT_WINDOW_HOURS, JERK_MIN_POINTS, JERK_MIN_STRUCTURAL, JERK_THETA
from daraarvec.drift import TimelinePoint


def drift_jerk(hours: np.ndarray, s: np.ndarray, window_hours: float = DRIFT_WINDOW_HOURS,
               min_points: int = JERK_MIN_POINTS) -> tuple[np.ndarray, np.ndarray]:
    """Rolling trailing-window quadratic least squares s ≈ a + b·Δt + c·Δt², Δt = h − h_i.

    Returns (velocity_fit = b = ds/dt at h_i, jerk = 2c = d²s/dt²). Fewer than min_points points or a
    degenerate time spread → 0.0 for both (no evidence of curvature). Δt is centred on h_i so b and 2c
    are the derivatives at the current point, not at the window start.
    """
    h = np.asarray(hours, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    if h.shape != s.shape or h.ndim != 1:
        raise ValueError(f"hours and s must be equal-length 1-D arrays, got {h.shape}, {s.shape}")
    if h.size and np.any(np.diff(h) < 0):
        raise ValueError("hours must be sorted ascending")
    vel, jerk = np.zeros_like(h), np.zeros_like(h)
    lo = np.searchsorted(h, h - window_hours, side="left")
    for i in range(h.size):
        hw, sw = h[lo[i]:i + 1] - h[i], s[lo[i]:i + 1]
        if hw.size < min_points or np.ptp(hw) < 1e-6 or len(np.unique(np.round(hw, 6))) < 3:
            continue
        A = np.stack([np.ones_like(hw), hw, hw ** 2], axis=1)
        coef, *_ = np.linalg.lstsq(A, sw, rcond=None)
        vel[i], jerk[i] = coef[1], 2.0 * coef[2]
    return vel, jerk


@dataclass(frozen=True)
class JerkPoint:
    token_id: str
    timestamp: str
    hours: float
    stress: float
    velocity: float               # Phase 2 ds/dt (unchanged)
    velocity_fit: float           # ds/dt from the quadratic fit (used for the "still rising" check)
    jerk: float                   # d²s/dt²
    base_alert_level: str         # Phase 2 per-ticket level
    alert_level: str              # after jerk escalation
    base_asset_alert_level: str   # Phase 2 asset (chart) level
    asset_alert_level: str        # after jerk escalation
    jerk_escalated: bool


def jerk_escalates(base_level: str, jerk_now: float, jerk_prev: float, velocity_fit: float,
                   theta_jerk: float = JERK_THETA) -> bool:
    """AMBER → RED iff curvature is positive above θ, still increasing, and stress is still rising."""
    return base_level == "AMBER" and jerk_now > theta_jerk and jerk_now > jerk_prev and velocity_fit > 0


def apply_jerk(timeline: list[TimelinePoint], theta_jerk: float = JERK_THETA,
               window_hours: float = DRIFT_WINDOW_HOURS, min_points: int = JERK_MIN_POINTS,
               structural: dict[str, bool] | None = None,
               min_structural: int = JERK_MIN_STRUCTURAL) -> list[JerkPoint]:
    """Annotate a Phase 2 timeline (one asset) with d²s/dt² and jerk-escalated levels.

    Assumption: the timeline uses stress_model="pressure", where stress is the asset-level curve at every
    report (routine points carry the decayed pressure), so curvature is taken over all points. Under
    stress_model="report" routine points carry their own stress and the curve is noise — not supported.
    Per-ticket escalation applies only to points that were already AMBER (i.e. structural tickets);
    routine tickets stay GREEN, but the asset (chart) level can escalate at any point.
    structural (token_id -> is Structural Risk), when given, additionally requires ≥ min_structural
    structural reports inside the window before jerk may escalate: the first jump of pressure from 0
    (routine zeros + one report) has large curvature but is not evidence of compounding failure.
    """
    if not timeline:
        return []
    tl = sorted(timeline, key=lambda p: p.hours)
    h = np.array([p.hours for p in tl])
    s = np.array([p.stress for p in tl])
    vfit, jerk = drift_jerk(h, s, window_hours, min_points)
    st = np.array([structural.get(p.token_id, False) if structural is not None else True for p in tl])
    lo = np.searchsorted(h, h - window_hours, side="left")
    out = []
    for i, p in enumerate(tl):
        prev = jerk[i - 1] if i else 0.0
        enough = int(st[lo[i]:i + 1].sum()) >= min_structural
        esc_t = enough and jerk_escalates(p.alert_level, jerk[i], prev, vfit[i], theta_jerk)
        esc_a = enough and jerk_escalates(p.asset_alert_level, jerk[i], prev, vfit[i], theta_jerk)
        out.append(JerkPoint(
            token_id=p.token_id, timestamp=p.timestamp, hours=p.hours, stress=p.stress,
            velocity=p.velocity, velocity_fit=float(vfit[i]), jerk=float(jerk[i]),
            base_alert_level=p.alert_level, alert_level="RED" if esc_t else p.alert_level,
            base_asset_alert_level=p.asset_alert_level,
            asset_alert_level="RED" if esc_a else p.asset_alert_level,
            jerk_escalated=bool(esc_t or esc_a)))
    return out


def jerk_shading(points: list[JerkPoint], theta_jerk: float = JERK_THETA) -> list[dict]:
    """Contiguous spans where d²s/dt² > θ (Drift Chart secondary shading)."""
    spans, start = [], None
    for i, p in enumerate(points):
        on = p.jerk > theta_jerk
        if on and start is None:
            start = i
        if start is not None and (not on or i == len(points) - 1):
            end = i if on else i - 1
            spans.append({"start": points[start].timestamp, "end": points[end].timestamp,
                          "start_hours": points[start].hours, "end_hours": points[end].hours,
                          "peak_jerk": max(q.jerk for q in points[start:end + 1])})
            start = None
    return spans
