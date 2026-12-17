"""Unit tests for daraarvec.intel + pipeline (no model: synthetic unit vectors around fake anchors)."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from daraarvec import pipeline
from daraarvec.config import CLASS_STRUCTURAL
from daraarvec.drift import asset_timeline
from daraarvec.intel import blackbox, convergence, coverage, genealogy, ingest, inspection, nearmiss
from daraarvec.scoring import anchors_from_matrix, classify

D = 64
rng = np.random.default_rng(7)
M = rng.standard_normal((6, D))
M /= np.linalg.norm(M, axis=1, keepdims=True)
ANCH = anchors_from_matrix(M)


def unit(v):
    return v / np.linalg.norm(v)


def vec(mode: int | None, noise=0.25, seed=0):
    r = np.random.default_rng(seed)
    base = M[5] if mode is None else M[mode]
    return unit(base + noise * r.standard_normal(D))


def space(tau=0.25, thr=0.9):
    return SimpleNamespace(anchors=ANCH, lam=0.95, tau=tau, cluster_threshold=thr, theta_velocity=0.04,
                           mode_gated=True, space="test", embed=None)


def recs(spec, asset="A1", t0="2022-10-26T10:00:00+05:30"):
    base = datetime.fromisoformat(t0)
    out, Z = [], []
    for n, (h, mode, seed) in enumerate(spec):
        out.append({"token_id": f"GJ-2022-{10000 + n:05d}", "timestamp": (base + timedelta(hours=h)).isoformat(),
                    "asset_id": asset, "ward_or_location": "W", "raw_text": f"report {n} टेस्ट" if n % 2 else f"report {n}",
                    "declared_department": "X"})
        Z.append(vec(mode, seed=seed))
    return out, np.array(Z)


# ------------------------------------------------------------------ ingest
def test_ingest_never_drops_rows():
    csv = ("token_id,timestamp,asset_id,ward_or_location,raw_text,declared_department\n"
           "GJ-2022-00001,2022-10-26T10:00:00+05:30,A,W,cable rusted,PWD\n"
           "GJ-2022-00002,2022-10-26 11:00,A,W,joint moving,PWD\n"            # naive ts → repaired
           "GJ-2022-00003,not a date,A,W,something,PWD\n"                     # quarantined
           "GJ-2022-00004,2022-10-26T10:00:00+05:30,A,W,,PWD\n"               # empty text → quarantined
           "GJ-2022-00001,2022-10-26T10:00:00+05:30,A,W,cable rusted,PWD\n"   # exact dup
           "GJ-2022-00001,2022-10-26T10:00:00+05:30,A,W,other text,PWD\n"     # id conflict
           ",2022-10-26T12:00:00+05:30,,W,no ids here,PWD\n")                 # repaired ids
    res = ingest.ingest_csv(csv.encode())
    c = res.counts()
    assert c["total"] == 7
    assert c == {"total": 7, "ok": 1, "repaired": 2, "duplicate": 1, "quarantined": 3}
    rep = [r for r in res.rows if r.status == "repaired"]
    assert rep[0].record["timestamp"].endswith("+05:30")
    assert rep[1].record["asset_id"] == "UNASSIGNED" and rep[1].record["token_id"].startswith("ROW-")


def test_ingest_requires_text_column():
    with pytest.raises(ingest.IngestError):
        ingest.ingest_csv(b"token_id,timestamp\nA,B\n")


def test_ingest_semicolon_and_bom():
    data = "﻿token_id;timestamp;asset_id;raw_text\nGJ-2022-00001;2022-10-26T10:00:00+05:30;A;पुल हिल रहा है\n"
    res = ingest.ingest_csv(data.encode("utf-8"))
    assert res.rows[0].record["raw_text"] == "पुल हिल रहा है" and res.rows[0].status == "ok"
    assert "ward_or_location" in res.columns_missing


# ------------------------------------------------------------------ pipeline ≡ drift.asset_timeline
def test_streaming_matches_asset_timeline_without_clusters():
    spec = [(0, None, 1), (2, 0, 2), (5, 3, 3), (6, None, 4), (9, 0, 5), (12, 1, 6), (13, 3, 7), (20, 3, 8), (30, None, 9)]
    rs, Z = recs(spec)
    sp = space(thr=1.01)                        # no report pair links → cluster ids are singletons
    res = pipeline.run(rs, sp, Z=Z)
    cr = classify(Z, ANCH, sp.lam, sp.tau)
    tl = asset_timeline([r["token_id"] for r in rs], [r["timestamp"] for r in rs], Z, cr, ANCH,
                        theta_velocity=sp.theta_velocity, stress_model="pressure")
    by = {r["token_id"]: r for r in res["rows"]}
    for p in tl:
        r = by[p.token_id]
        assert r["structural_stress_s_t"] == pytest.approx(p.stress, abs=1e-4)
        assert r["asset_alert_level"] == p.asset_alert_level
        assert r["alert_level"] == p.alert_level


def test_blackbox_reconstruct_equals_prefix_rerun(tmp_path):
    spec = [(0, 0, 1), (1, 0, 2), (3, 3, 3), (4, None, 4), (6, 3, 5), (8, 1, 6), (9, 3, 7), (11, 0, 8)]
    rs, Z = recs(spec)
    path = tmp_path / "bb.jsonl"
    bb = blackbox.BlackBox(str(path))
    res = pipeline.run(rs, space(thr=0.8), Z=Z, blackbox=bb)
    loaded = blackbox.BlackBox.load(str(path))
    assert len(loaded.events) == len(bb.events)
    for k in range(len(rs)):
        at = rs[k]["timestamp"]
        st = blackbox.reconstruct(loaded.events, "A1", at)["state"]
        pre = pipeline.run(rs[:k + 1], space(thr=0.8), Z=Z[:k + 1])
        last = pre["assets"]["A1"]["timeline"][-1]
        assert st["pressure"] == last["pressure"] and st["asset_alert_level"] == last["asset_alert_level"]
    # transitions recorded with reasons
    tr = blackbox.reconstruct(bb.events, "A1", rs[-1]["timestamp"])["transitions"]
    assert all(t["reason"] for t in tr)
    assert res["assets"]["A1"]["timeline"][-1]["pressure"] == st["pressure"]


def test_pending_embed_rows_are_kept():
    rs, Z = recs([(0, 0, 1), (1, 0, 2)])

    def bad_embed(texts):
        raise RuntimeError("API down")
    sp = space()
    sp.embed = bad_embed
    res = pipeline.run(rs, sp)
    assert res["embed"]["pending_embed"] == 2 and len(res["rows"]) == 2
    assert all(r["pending_embed"] for r in res["rows"])


# ------------------------------------------------------------------ LCI
def _lci(clusters, scripts, hours=None):
    Z, cids, scr, hrs = [], [], [], []
    for c, (size, s) in enumerate(zip(clusters, scripts)):
        for k in range(size):
            Z.append(vec(0, noise=0.2, seed=100 * c + k))
            cids.append(f"C{c}")
            scr.append(s if k == 0 else f"retold{k}")
            hrs.append((hours or [0] * len(clusters))[c] + k * 0.1)
    return convergence.lci(np.array(hrs), np.array(Z), cids, scr, M[0])


def test_lci_retelling_does_not_count_as_independence():
    one = _lci([1], ["Gujarati"])
    retold = _lci([4], ["Gujarati"])               # same observation in 4 languages
    indep = _lci([1, 1, 1, 1], ["Gujarati"] * 4)
    assert retold["n_eff"] == pytest.approx(2.0) and indep["n_eff"] == pytest.approx(4.0)
    assert retold["D"] == 0.0                       # originating script only
    assert one["lci"] < retold["lci"] < indep["lci"]


def test_lci_rewards_origin_language_diversity():
    same = _lci([1, 1, 1], ["Gujarati"] * 3)
    mixed = _lci([1, 1, 1], ["Gujarati", "Devanagari", "Latin/English"])
    assert mixed["lci"] > same["lci"]


def test_lci_penalises_temporal_spread():
    tight = _lci([1, 1, 1, 1], ["a", "b", "c", "d"], hours=[0, 1, 2, 3])
    spread = _lci([1, 1, 1, 1], ["a", "b", "c", "d"], hours=[0, 40, 80, 120])
    assert tight["lci"] > spread["lci"]


# ------------------------------------------------------------------ genealogy
def test_genealogy_never_links_across_assets_or_modes():
    r1, Z1 = recs([(0, 0, 1), (1, 0, 2), (2, 3, 3)], asset="A1")
    r2, Z2 = recs([(0, 0, 4)], asset="A2")
    for k, r in enumerate(r2):
        r["token_id"] = f"GJ-2022-9999{k}"
    rs, Z = r1 + r2, np.vstack([Z1, Z2])
    res = pipeline.run(rs, space(thr=0.5), Z=Z)
    g = genealogy.build_genealogy(res["rows"], Z, 0.5)
    rep = {n["id"]: n for n in g["nodes"] if n["kind"] == "report"}
    for e in g["edges"]:
        if e["kind"] in ("echo", "convergent"):
            a, b = rep[e["source"]], rep[e["target"]]
            assert a["asset_id"] == b["asset_id"] and a["mode"] == b["mode"]
            assert "cos" in e and "dt_h" in e


# ------------------------------------------------------------------ coverage / near-miss / inspection
def test_coverage_never_says_safe():
    out = coverage.coverage({
        "quiet": {"n_reports": 0, "n_structural": 0, "n_near_miss": 0, "alert_level": "GREEN"},
        "busy": {"n_reports": 40, "n_structural": 0, "n_near_miss": 0, "alert_level": "GREEN"},
        "mid": {"n_reports": 30, "n_structural": 2, "n_near_miss": 0, "alert_level": "GREEN"},
        "hot": {"n_reports": 30, "n_structural": 9, "n_near_miss": 0, "alert_level": "RED"}})
    assert out["quiet"]["coverage_state"] == "INSUFFICIENT OBSERVATIONS"
    assert out["busy"]["coverage_state"] == "OBSERVED — NO STRUCTURAL SIGNAL"
    assert out["mid"]["coverage_state"] == "LOW REPORTED RISK"
    assert out["hot"]["coverage_state"] == "ELEVATED"
    assert not any("SAFE" in v["coverage_state"] for v in out.values())


def test_nearmiss_explanation_arithmetic():
    r = {"margin_score": 0.20, "nearest_failure_mode": "F4", "n0_cos": 0.30,
         "fail_cos": {"F1": 0.40, "F2": 0.41, "F3": 0.30, "F4": 0.485, "F5": 0.2}}
    e = nearmiss.explain(r, tau=0.25, lam=0.95, corroborating=0)
    assert e["gap"] == pytest.approx(0.05) and "0.285" in e["why_not"]
    assert nearmiss.is_near_miss(0.14, 0.25) and not nearmiss.is_near_miss(0.12, 0.25)


def test_inspection_brief_links_evidence():
    rs, Z = recs([(0, 0, 1), (1, 0, 2), (3, 3, 3)])
    res = pipeline.run(rs, space(thr=0.8), Z=Z)
    a = res["assets"]["A1"]
    brief = inspection.build_brief("A1", a["alert_level"], a["fingerprint"],
                                   [r for r in res["rows"] if r["classification"] == CLASS_STRUCTURAL])
    assert brief["sections"] and "qualified structural engineer" in brief["disclaimer"]
    toks = {r["token_id"] for r in rs}
    for s in brief["sections"]:
        for it in s["items"]:
            assert set(it["evidence_tokens"]) <= toks and it["evidence_tokens"]


def test_verbatim_reposts_add_no_pressure():
    rs, Z = recs([(0, 0, 1), (2, 3, 2), (4, 0, 3)])
    base = pipeline.run(rs, space(thr=0.8), Z=Z)
    spam = [{**r, "token_id": f"GJ-2022-5{n:04d}", "timestamp": rs[-1]["timestamp"]} for n, r in enumerate(rs * 3)]
    res = pipeline.run(rs + spam, space(thr=0.8), Z=np.vstack([Z] + [Z] * 3))
    assert res["assets"]["A1"]["pressure"] == pytest.approx(base["assets"]["A1"]["pressure"], abs=0.02)
    assert res["assets"]["A1"]["n_verbatim_duplicates"] == 9
