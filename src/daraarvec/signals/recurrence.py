"""Recurrence Signal — the same failure mode on the same asset across distinct days.

Closes PRD §2.2 "isolated ticket silos": a mode that keeps coming back is escalated even when each
ticket alone is weak. Extends Phase 3 Cluster objects with recurrence_count / recurrence_days.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from daraarvec.cluster import Cluster
from daraarvec.config import (CLASS_STRUCTURAL, RECURRENCE_AMBER_DAYS, RECURRENCE_NEAR_MISS_DELTA,
                              RECURRENCE_RED_DAYS)
from daraarvec.scoring import ClassResult

_LEVELS = ("GREEN", "AMBER", "RED")


def _local_day(ts: str) -> str:
    # Assumption: a "day" is the calendar date in the report's own UTC offset (IST for portal data),
    # i.e. how the nodal officer reads the ticket, not the UTC date.
    return datetime.fromisoformat(ts).date().isoformat()


def recurrence_days(asset_ids: list[str], timestamps: list[str], results: list[ClassResult],
                    tau: float, near_miss_delta: float = RECURRENCE_NEAR_MISS_DELTA) -> dict[tuple[str, str], dict]:
    """(asset_id, mode) -> {"flagged_days", "near_miss_days", "days", "recurrence_count"}.

    flagged day: ≥1 Structural-Risk report with that failure_mode.
    near-miss day: a Routine report whose nearest_failure_mode is that mode and margin > τ − δ.
    Recurrence = flagged days ∪ near-miss days inside [first flagged day, last flagged day].
      Assumption: a sub-threshold sighting between two flagged days shows the problem persisted while the
      score dipped ("doesn't reset the clock"); near-misses outside the flagged span are not counted, and
      a (asset, mode) with no flagged day has recurrence 0 — near-misses alone never raise an alert.
    """
    if not (len(asset_ids) == len(timestamps) == len(results)):
        raise ValueError("asset_ids, timestamps, results must align")
    flagged: dict[tuple[str, str], set[str]] = {}
    near: dict[tuple[str, str], set[str]] = {}
    for a, t, r in zip(asset_ids, timestamps, results):
        d = _local_day(t)
        if r.classification == CLASS_STRUCTURAL and r.failure_mode:
            flagged.setdefault((a, r.failure_mode), set()).add(d)
        elif r.margin_score > tau - near_miss_delta:
            near.setdefault((a, r.nearest_failure_mode), set()).add(d)
    out = {}
    for key, fd in flagged.items():
        lo, hi = min(fd), max(fd)
        nm = {d for d in near.get(key, set()) if lo <= d <= hi} - fd
        days = sorted(fd | nm)
        out[key] = {"flagged_days": sorted(fd), "near_miss_days": sorted(nm), "days": days,
                    "recurrence_count": len(days)}
    return out


def annotate_recurrence(clusters: list[Cluster], recurrence: dict[tuple[str, str], dict]) -> list[Cluster]:
    """Copy of clusters with recurrence_count/days of their failure mode on their asset.
    A cluster with several modes (ungated clustering) takes its most-recurrent mode."""
    out = []
    for c in clusters:
        best = max((recurrence.get((c.asset_id, m), {"recurrence_count": 0, "days": []}) for m in c.failure_modes),
                   key=lambda r: r["recurrence_count"], default={"recurrence_count": 0, "days": []})
        out.append(replace(c, recurrence_count=int(best["recurrence_count"]), recurrence_days=list(best["days"])))
    return out


def recurrence_severity(level: str, recurrence_count: int) -> str:
    """≥ RECURRENCE_AMBER_DAYS → at least AMBER; ≥ RECURRENCE_RED_DAYS → one level up (AMBER → RED)."""
    i = _LEVELS.index(level)
    if recurrence_count >= RECURRENCE_RED_DAYS:
        i = min(i + 1, 2) if i >= 1 else 1   # GREEN jumps only to AMBER: recurrence alone never trips RED from nothing
    if recurrence_count >= RECURRENCE_AMBER_DAYS:
        i = max(i, 1)
    return _LEVELS[i]
