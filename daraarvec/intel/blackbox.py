"""Infrastructure Black Box: append-only forensic event log + deterministic reconstruction.

Every pipeline step emits an event (`t` = domain time of the report that caused it, `seq` = order).
reconstruct(events, asset, at) folds the events with t ≤ at and returns exactly the state the system
held at that instant — used to answer "why was this asset RED at 08:15 on 28 Oct?".
"""
from __future__ import annotations

import json
import os
from datetime import datetime

KINDS = ("BATCH", "EMBED", "INGEST", "SCORE", "DECISION", "CLUSTER", "STATE", "ALERT_TRANSITION", "OFFICER_ACTION")


class BlackBox:
    def __init__(self, path: str | None = None):
        self.path = path
        self.events: list[dict] = []

    def emit(self, kind: str, t: str | None, asset_id: str | None = None, **payload) -> dict:
        if kind not in KINDS:
            raise ValueError(f"unknown event kind {kind}")
        ev = {"seq": len(self.events), "kind": kind, "t": t, "asset_id": asset_id, **payload}
        self.events.append(ev)
        if self.path:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(ev, ensure_ascii=False, default=_jsonable) + "\n")
        return ev

    @staticmethod
    def load(path: str) -> "BlackBox":
        bb = BlackBox()
        with open(path, encoding="utf-8") as fh:
            bb.events = [json.loads(l) for l in fh if l.strip()]
        return bb


def _jsonable(o):
    try:
        import numpy as np
        if isinstance(o, np.generic):
            return o.item()
    except ImportError:  # pragma: no cover
        pass
    raise TypeError(type(o))


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s)


def reconstruct(events: list[dict], asset_id: str, at: str) -> dict:
    """State of `asset_id` using only events with domain time ≤ `at` (ISO-8601 with offset)."""
    cut = _ts(at)
    state = None
    transitions, reports, clusters = [], {}, {}
    for ev in sorted(events, key=lambda e: e["seq"]):
        if ev.get("asset_id") != asset_id or ev.get("t") is None or _ts(ev["t"]) > cut:
            continue
        k = ev["kind"]
        if k in ("SCORE", "DECISION", "INGEST"):
            reports.setdefault(ev["token_id"], {}).update(
                {key: v for key, v in ev.items() if key not in ("seq", "kind", "asset_id")})
        elif k == "CLUSTER":
            clusters = dict(ev["assignment"])
        elif k == "STATE":
            state = {key: v for key, v in ev.items() if key not in ("seq", "kind")}
        elif k == "ALERT_TRANSITION":
            transitions.append({key: v for key, v in ev.items() if key not in ("seq", "kind")})
    for tok, cid in clusters.items():
        if tok in reports:
            reports[tok]["cluster_id"] = cid
    return {"asset_id": asset_id, "at": at, "state": state, "transitions": transitions,
            "n_reports": len(reports),
            "reports": sorted(reports.values(), key=lambda r: r.get("t") or ""),
            "n_events": sum(1 for e in events if e.get("asset_id") == asset_id and e.get("t") and _ts(e["t"]) <= cut)}
