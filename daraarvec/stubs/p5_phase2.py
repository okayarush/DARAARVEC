# STUB — replace with daraarvec.scoring / daraarvec.drift (Phase 2)
"""Minimal PRD §5.2 implementations matching the Phase 2 contract signatures."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

from daraarvec.config import (CLASS_ROUTINE, CLASS_STRUCTURAL, DRIFT_WINDOW_HOURS, FAILURE_IDS,
                              LAMBDA_DEFAULT, MIN_MODES_FOR_VELOCITY_RED, STRESS_AMBER, STRESS_RED,
                              TAU_MARGIN_DEFAULT, THETA_VELOCITY_DEFAULT)


@dataclass(frozen=True)
class Anchors:
    F: np.ndarray
    n0: np.ndarray
    ids: tuple[str, ...]


@dataclass(frozen=True)
class MarginResult:
    fail_cos: np.ndarray
    n0_cos: np.ndarray
    max_fail_cos: np.ndarray
    failure_idx: np.ndarray
    margin: np.ndarray


@dataclass(frozen=True)
class ClassResult:
    classification: str
    failure_mode: str | None
    margin_score: float
    nearest_failure_mode: str


@dataclass(frozen=True)
class TimelinePoint:
    token_id: str
    timestamp: str
    hours: float
    stress: float
    velocity: float
    active_failure_modes: list[str]
    alert_level: str


# STUB — replace with daraarvec.scoring.anchors_from_matrix (Phase 2)
def anchors_from_matrix(M: np.ndarray) -> Anchors:
    M = np.asarray(M, dtype=np.float64)
    return Anchors(F=M[:5].copy(), n0=M[5].copy(), ids=tuple(FAILURE_IDS))


# STUB — replace with daraarvec.scoring.margin_scores (Phase 2)
def margin_scores(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT) -> MarginResult:
    X = np.asarray(X, dtype=np.float64)
    fc = X @ anchors.F.T
    nc = X @ anchors.n0
    fi = np.argmax(fc, axis=1) if len(X) else np.zeros(0, dtype=np.int64)
    mx = fc[np.arange(len(X)), fi]
    return MarginResult(fc, nc, mx, fi.astype(np.int64), mx - lam * nc)


# STUB — replace with daraarvec.scoring.classify (Phase 2)
def classify(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT,
             tau: float = TAU_MARGIN_DEFAULT) -> list[ClassResult]:
    r = margin_scores(X, anchors, lam)
    out = []
    for m, i in zip(r.margin, r.failure_idx):
        s = bool(m > tau)
        out.append(ClassResult(CLASS_STRUCTURAL if s else CLASS_ROUTINE,
                               anchors.ids[int(i)] if s else None, float(m), anchors.ids[int(i)]))
    return out


def _stress(X: np.ndarray, a: Anchors) -> np.ndarray:
    diff = a.F.mean(axis=0) - a.n0
    d = diff / np.linalg.norm(diff)
    lo, hi = float(a.n0 @ d), float(a.F.mean(axis=0) @ d)
    return (np.asarray(X, dtype=np.float64) @ d - lo) / (hi - lo)


def _slope(h: np.ndarray, s: np.ndarray) -> float:
    if h.size < 2:
        return 0.0
    hc = h - h.mean()
    v = float(hc @ hc)
    return float(hc @ (s - s.mean())) / v if v > 1e-12 else 0.0


# STUB — replace with daraarvec.drift.asset_timeline (Phase 2)
def asset_timeline(token_ids, timestamps, X, results, anchors,
                   theta_velocity: float = THETA_VELOCITY_DEFAULT,
                   window_hours: float = DRIFT_WINDOW_HOURS) -> list[TimelinePoint]:
    n = len(token_ids)
    if n == 0:
        return []
    utc = [datetime.fromisoformat(t).astimezone(timezone.utc) for t in timestamps]
    order = sorted(range(n), key=lambda i: utc[i])
    hours = np.array([(utc[i] - utc[order[0]]).total_seconds() / 3600 for i in order])
    stress = _stress(np.asarray(X)[order], anchors)
    res = [results[i] for i in order]
    struct = [j for j, r in enumerate(res) if r.classification == CLASS_STRUCTURAL]
    pts, last_v, last_m = [], 0.0, []
    for j, i in enumerate(order):
        if res[j].classification == CLASS_STRUCTURAL:
            win = [k for k in struct if k <= j and hours[k] >= hours[j] - window_hours]
            v = _slope(hours[win], stress[win])
            modes = sorted({res[k].failure_mode for k in win if res[k].failure_mode})
            if stress[j] >= STRESS_RED or (v > theta_velocity and len(modes) >= MIN_MODES_FOR_VELOCITY_RED):
                lvl = "RED"
            else:
                lvl = "AMBER" if stress[j] >= STRESS_AMBER else "GREEN"
            last_v, last_m = v, modes
        else:
            v, modes, lvl = last_v, list(last_m), "GREEN"
        pts.append(TimelinePoint(token_ids[i], timestamps[i], float(hours[j]), float(stress[j]),
                                 v, modes, lvl))
    return pts


# STUB — replace with daraarvec.drift.first_alert (Phase 2)
def first_alert(timeline: list[TimelinePoint], level: str = "RED") -> TimelinePoint | None:
    return next((p for p in sorted(timeline, key=lambda p: p.hours) if p.alert_level == level), None)
