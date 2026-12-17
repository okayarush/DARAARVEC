"""Silent Asset Detection: an asset with no complaints is never labelled safe.

Observation coverage compares an asset's report volume with the batch median per asset (the only
deterministic baseline available without external footfall data). States, in priority order:
  ELEVATED                         asset alert AMBER/RED
  INSUFFICIENT OBSERVATIONS        < MIN_OBS reports, or < 25 % of the median asset's volume
  LOW REPORTED RISK                structural reports exist but the asset is GREEN
  OBSERVED — NO STRUCTURAL SIGNAL  adequate volume, no structural or near-miss report
"""
from __future__ import annotations

import statistics

MIN_OBS = 5
LOW_COVERAGE_RATIO = 0.25


def coverage(assets: dict[str, dict]) -> dict[str, dict]:
    """assets: asset_id → {n_reports, n_structural, n_near_miss, alert_level}. Adds coverage fields."""
    vols = [a["n_reports"] for a in assets.values()] or [0]
    med = statistics.median(vols) if vols else 0
    out = {}
    for aid, a in assets.items():
        ratio = a["n_reports"] / med if med else 0.0
        if a["alert_level"] in ("AMBER", "RED"):
            state = "ELEVATED"
        elif a["n_reports"] < MIN_OBS or ratio < LOW_COVERAGE_RATIO:
            state = "INSUFFICIENT OBSERVATIONS"
        elif a["n_structural"] > 0 or a["n_near_miss"] > 0:
            state = "LOW REPORTED RISK"
        else:
            state = "OBSERVED — NO STRUCTURAL SIGNAL"
        note = {
            "ELEVATED": "Corroborated structural evidence — see ledger.",
            "INSUFFICIENT OBSERVATIONS": "Too few reports to say anything. Absence of complaints is not evidence of safety.",
            "LOW REPORTED RISK": "Some structural or near-miss reports, not corroborated enough to escalate.",
            "OBSERVED — NO STRUCTURAL SIGNAL": "Citizens report here regularly and none describe a structural mechanism. Still not an inspection.",
        }[state]
        out[aid] = {**a, "coverage_ratio": round(ratio, 3), "baseline_median": med, "coverage_state": state,
                    "coverage_note": note}
    return out
