"""Semantic Near-Miss Radar: reports that fell just below τ are kept in a review queue, with the exact
arithmetic of why they were not escalated and what evidence would change that. Template text only."""
from __future__ import annotations

from datetime import datetime

NEAR_MISS_BAND = 0.12     # τ − 0.12 ≤ M ≤ τ ; covers the measured structural p05 (0.125) below τ = 0.25


def is_near_miss(margin: float, tau: float, band: float = NEAR_MISS_BAND) -> bool:
    return tau - band <= margin <= tau


def explain(r: dict, tau: float, lam: float, corroborating: int) -> dict:
    """r: token_id, margin_score, nearest_failure_mode, fail_cos (dict mode→cos), n0_cos."""
    m, near = r["margin_score"], r["nearest_failure_mode"]
    gap = tau - m
    fc = r["fail_cos"][near]
    match = r.get("max_fail_cos", fc)          # v3: best citizen-voice phrase match; v2: anchor cosine
    vote = r.get("knn_vote")
    why = (f"Margin {m:+.3f} ≤ τ {tau:.2f} (gap {gap:.3f}). Nearest mechanism {near} matches at {match:.3f}, "
           f"but similarity to routine complaints ({r['n0_cos']:.3f}) × λ {lam:.2f} subtracts {lam * r['n0_cos']:.3f}"
           + (f"; the {'structural' if vote > 0 else 'routine'}-leaning vote of similar labelled reports adds {r.get('alpha', 0) * vote:+.3f}."
              if vote is not None else "."))
    second = sorted(r["fail_cos"].items(), key=lambda kv: -kv[1])[1]
    change = [
        f"Margin +{gap + 1e-3:.3f} would escalate it (equivalently N0 similarity lower by {(gap + 1e-3) / lam:.3f}).",
        (f"{corroborating} independent structural report(s) in {near} already exist on this asset in the prior 24 h — "
         "a reviewer confirming this one adds it to that incident."
         if corroborating else
         f"No structural {near} report on this asset in the prior 24 h; one corroborating observation would make this worth a field check."),
    ]
    if fc - second[1] < 0.03:
        change.append(f"Mechanism ambiguous: {near} ({fc:.3f}) vs {second[0]} ({second[1]:.3f}) differ by < 0.03.")
    return {"gap": round(gap, 4), "why_not": why, "would_change": change, "runner_up": second[0]}


def corroboration_count(r: dict, structural: list[dict], hours: float = 24.0) -> int:
    t = datetime.fromisoformat(r["timestamp"])
    seen = set()
    for s in structural:
        if s["asset_id"] != r["asset_id"] or s["failure_mode"] != r["nearest_failure_mode"]:
            continue
        dt = (t - datetime.fromisoformat(s["timestamp"])).total_seconds() / 3600
        if 0 <= dt <= hours:
            seen.add(s.get("cluster_id") or s["token_id"])
    return len(seen)
