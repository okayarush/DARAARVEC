"""Phase 6 end-to-end on real Param2 embeddings (cache) — run with `pytest -m integration`."""
import json
import os

import pytest


@pytest.mark.integration
def test_signals_demo_end_to_end(tmp_path, request):
    if "integration" not in (request.config.getoption("markexpr") or ""):
        pytest.skip("integration: run with -m integration")
    for p in ("data/lens.npz", "../evaluation/outputs/calibration.json", "data/morbi_replay.jsonl"):
        if not os.path.exists(p):
            pytest.skip(f"missing {p}")
    from daraarvec.signals.demo import main
    main(["--out", str(tmp_path)])
    tq = json.load(open(tmp_path / "triage_queue.json"))
    assert tq and all({"jerk", "confidence_score", "recurrence_count"} <= set(r) for r in tq)
    ev = json.load(open(tmp_path / "evidential_demo.json"))
    confirm = next(s for s in ev["steps"] if s["action"] == "confirm")
    assert confirm["held_out"]["margin_after"] > confirm["held_out"]["margin_before"]
    sh = json.load(open(tmp_path / "shadow_index.json"))
    flagged = {a["profile"]: a["flagged"] for a in sh["assets"]}
    assert flagged["compounding (Morbi-like)"] and not flagged["chronic / flat"] and not flagged["spike then resolved"]
    dc = json.load(open(tmp_path / "drift_chart.json"))
    assert dc["counterfactual_banner"] and dc["first_red_with_jerk"]["lead_hours"] >= dc["first_red_without_jerk"]["lead_hours"]
