"""Synthetic "other asset" report streams for the Morbi Shadow Index (Phase 6).

Reuses Phase 4's hand-authored rows (build_datasets.VALIDATION_ROWS / EXPORT_ROWS via _norm) — no new
text is written or generated. Only timestamps and asset ids are re-assigned, so every text is already
in the embedding cache (zero new Param2 calls).
Assumptions:
  * Asset ids are fictional (SYN_*), so no real structure is implied to be at risk.
  * Texts originally describe the Morbi bridge; the Shadow Index compares stress-curve *shape*, not text,
    so reusing them does not leak Morbi's trajectory — the timing pattern is what differs per stream.
  * Streams are aligned at their own onset (t = 0: reopening / repair / handover), as a portal sidecar
    would anchor on the asset's last works order.
  * Replay rows are never reused (they define the Morbi reference itself).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from daraarvec.synth.build_datasets import EXPORT_ROWS, VALIDATION_ROWS, _norm

IST = timezone(timedelta(hours=5, minutes=30))
SEED = 96
ONSET = datetime(2023, 3, 6, 8, 0, tzinfo=IST)

# Per-stream schedule: list of (day 0..3, failure mode or "N0", count). Days span ONSET .. ONSET+96 h.
STREAMS = {
    # compounding: sparse single-mode reports early, a second mode joins, then a multi-mode surge
    "SYN_RIVER_FOOTBRIDGE_B": {"profile": "compounding (Morbi-like)", "schedule": [
        (0, "N0", 5), (0, "F5", 1), (1, "N0", 4), (1, "F5", 1), (1, "F2", 1),
        (2, "N0", 3), (2, "F2", 2), (2, "F5", 2), (2, "F4", 1),
        (3, "N0", 3), (3, "F4", 4), (3, "F2", 2), (3, "F5", 2), (3, "F1", 1)]},
    # chronic: one structural complaint a day among routine noise, no escalation
    "SYN_FLYOVER_RAMP_C": {"profile": "chronic / flat", "schedule": [
        (0, "N0", 4), (0, "F5", 1), (1, "N0", 4), (1, "F5", 1),
        (2, "N0", 4), (2, "F5", 1), (3, "N0", 4), (3, "F5", 1)]},
    # spike-and-resolve: burst right after onset (defect found and fixed), then quiet
    "SYN_MARKET_BLDG_D": {"profile": "spike then resolved", "schedule": [
        (0, "N0", 2), (0, "F5", 3), (0, "F2", 2), (1, "N0", 4), (1, "F5", 1),
        (2, "N0", 5), (3, "N0", 5)]},
}


def _pool() -> dict[str, list[dict]]:
    """Mode → authored rows; clear tiers only so stream labels are unambiguous."""
    rows = [_norm(r) for r in VALIDATION_ROWS + EXPORT_ROWS]
    pool: dict[str, list[dict]] = {}
    for r in rows:
        if r["tier"] in ("clear_failure", "clear_noise"):
            pool.setdefault(r["gold_failure_mode"], []).append(r)
    return pool


def build_streams(seed: int = SEED) -> dict[str, dict]:
    """asset_id -> {"profile", "onset", "records": [GrievanceRecord + gold_failure_mode, sorted by time]}.
    Deterministic; texts drawn without replacement across all streams."""
    rng = random.Random(seed)
    pool = {k: rng.sample(v, len(v)) for k, v in _pool().items()}
    out, n = {}, 0
    for asset, spec in STREAMS.items():
        recs = []
        for day, mode, count in spec["schedule"]:
            for _ in range(count):
                r = pool[mode].pop()
                n += 1
                ts = ONSET + timedelta(hours=24 * day + rng.uniform(0.5, 23.5))
                recs.append({"token_id": f"SY-2023-{10000 + n:05d}", "timestamp": ts.isoformat(timespec="seconds"),
                             "asset_id": asset, "ward_or_location": "Synthetic shadow asset",
                             "raw_text": r["raw_text"], "declared_department": "Municipal Maintenance",
                             "gold_failure_mode": mode})
        recs.sort(key=lambda r: r["timestamp"])
        out[asset] = {"profile": spec["profile"], "onset": ONSET.isoformat(), "records": recs}
    return out
