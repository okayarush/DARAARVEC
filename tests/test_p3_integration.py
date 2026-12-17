"""Phase 3 integration — real P1 (embed, script_tag), P2 (classify), P4 (sample CSV).

Loads the 1.4B model, so it runs only when selected: `pytest -m integration` (or
DARAARVEC_INTEGRATION=1). Skips if any real producer is not built yet.
"""
import importlib
import os

import pytest

CSV = "data/aaple_sarkar_morbi_export.csv"


@pytest.mark.integration
def test_sample_csv_clusters(request, monkeypatch, capsys):
    selected = "integration" in (request.config.getoption("markexpr") or "")
    if not (selected or os.environ.get("DARAARVEC_INTEGRATION") == "1"):
        pytest.skip("integration: run with -m integration")
    for mod in ("daraarvec.embed", "daraarvec.script_tag", "daraarvec.scoring"):
        pytest.importorskip(mod)
    if not os.path.exists(CSV):
        pytest.skip(f"Phase 4 sample CSV missing: {CSV}")
    monkeypatch.setenv("DARAARVEC_USE_STUBS", "0")
    import daraarvec.cluster as cl
    cl = importlib.reload(cl)

    clusters, metrics = cl.run_demo(CSV)
    with capsys.disabled():
        print("\n" + cl.format_cluster_table(clusters))
        print("pairwise dedup:", metrics)
    assert clusters, "no Structural-Risk clusters found in sample CSV"
    assert all(c.size == len(c.token_ids) >= 1 for c in clusters)
    assert len({c.asset_id for c in clusters}) >= 1
