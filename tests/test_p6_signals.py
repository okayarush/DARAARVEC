"""Phase 6 Advanced Signals — unit tests (no model; hand-built vectors)."""
import json
import os

import numpy as np
import pytest

from daraarvec.cluster import Cluster, cluster_reports, pairwise_similarity
from daraarvec.config import ANCHOR_IDS, CLASS_ROUTINE, CLASS_STRUCTURAL, EVIDENTIAL_MAX_DRIFT_DEG
from daraarvec.drift import TimelinePoint, collapse_pressure
from daraarvec.schemas import ClassificationOutput
from daraarvec.scoring import ClassResult, anchors_from_matrix
from daraarvec.signals.confidence import confidence_badge, neighborhood_confidence
from daraarvec.signals.evidential import AnchorStore, clamp_drift, nudge
from daraarvec.signals.jerk import apply_jerk, drift_jerk, jerk_shading
from daraarvec.signals.recurrence import annotate_recurrence, recurrence_days, recurrence_severity
from daraarvec.signals.shadow import (dtw_mean_abs, first_shadow_flag, pressure_curve, running_shadow_index,
                                      shadow_similarity)

D = 1024
rng = np.random.default_rng(7)
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)


# ---------------------------------------------------------------- schema
def test_schema_has_phase6_fields():
    assert {"jerk", "confidence_score", "recurrence_count"} <= set(ClassificationOutput.__annotations__)


# ---------------------------------------------------------------- jerk
def test_drift_jerk_recovers_quadratic():
    h = np.arange(0, 12.0)
    v, j = drift_jerk(h, 0.001 * h ** 2, window_hours=24)
    assert j[-1] == pytest.approx(0.002, rel=1e-6)
    assert v[-1] == pytest.approx(0.002 * h[-1], rel=1e-6)
    assert j[2] == 0.0                      # < JERK_MIN_POINTS


def _tp(i, s, level):
    return TimelinePoint(token_id=f"T{i}", timestamp=f"2022-10-28T{i:02d}:00:00+05:30", hours=float(i),
                         stress=s, velocity=0.0, active_failure_modes=["F1"], alert_level=level,
                         report_stress=s, asset_alert_level=level)


def test_jerk_escalates_amber_to_red_only_with_structural_evidence():
    s = [0.36 + 0.003 * i ** 2 for i in range(8)]          # convex, AMBER the whole way (< 0.65)
    tl = [_tp(i, x, "AMBER") for i, x in enumerate(s)]
    out = apply_jerk(tl, theta_jerk=1e-4)
    assert any(p.alert_level == "RED" and p.jerk_escalated for p in out)
    assert all(p.base_alert_level == "AMBER" for p in out)
    none = apply_jerk(tl, theta_jerk=1e-4, structural={p.token_id: False for p in tl})
    assert not any(p.jerk_escalated for p in none)
    assert jerk_shading(out, 1e-4)


def test_jerk_never_escalates_green_or_concave():
    concave = [0.36 + 0.2 * (1 - np.exp(-i / 2)) for i in range(8)]
    assert not any(p.jerk_escalated for p in apply_jerk([_tp(i, x, "AMBER") for i, x in enumerate(concave)], 1e-4))
    convex_green = [0.01 + 0.002 * i ** 2 for i in range(8)]
    assert not any(p.alert_level == "RED" for p in apply_jerk([_tp(i, x, "GREEN") for i, x in enumerate(convex_green)], 1e-4))


# ---------------------------------------------------------------- confidence
def test_confidence_reuses_cluster_similarity_and_ranks_agreement():
    a, b = unit(rng.standard_normal(D)), unit(rng.standard_normal(D))
    X = unit(np.vstack([a + 0.05 * rng.standard_normal((5, D)), b + 0.05 * rng.standard_normal((5, D))]))
    S = pairwise_similarity(X)
    ts = [f"2022-10-28T{i:02d}:00:00+05:30" for i in range(10)]
    ids = [f"t{i}" for i in range(10)]
    assert cluster_reports(ids, ["A"] * 10, ts, X, np.ones(10, bool), 0.5, S=S) == \
        cluster_reports(ids, ["A"] * 10, ts, X, np.ones(10, bool), 0.5)
    labels = ["F1"] * 5 + ["N0"] * 5
    nc = neighborhood_confidence(S, labels, k=4)
    assert np.all(nc.confidence > 0.9) and np.all(nc.entropy < 0.1)
    labels[0] = "N0"                                  # odd one out inside the F1 neighbourhood
    nc2 = neighborhood_confidence(S, labels, k=4)
    assert nc2.confidence[0] < 0.4 and confidence_badge(nc2.confidence[0]) == "LOW"
    assert 0 not in nc.neighbors[0]                   # self excluded


def test_confidence_rectangular_reference_bank():
    S = np.array([[0.9, 0.8, 0.1], [0.1, 0.2, 0.95]])
    nc = neighborhood_confidence(S, ["F2", "F2", "N0"], own_labels=["F2", "F2"], k=2, n_classes=6)
    assert nc.confidence[0] > nc.confidence[1]


# ---------------------------------------------------------------- recurrence
def _r(cls, mode, margin, nearest):
    return ClassResult(cls, mode, margin, nearest)


def test_recurrence_counts_days_and_bridges_dips():
    ts = ["2022-10-26T10:00:00+05:30", "2022-10-27T10:00:00+05:30", "2022-10-28T10:00:00+05:30",
          "2022-10-29T23:30:00+05:30", "2022-10-25T10:00:00+05:30"]
    res = [_r(CLASS_STRUCTURAL, "F1", 0.4, "F1"),
           _r(CLASS_ROUTINE, None, 0.20, "F1"),      # dip below τ=0.25 but near-miss → bridges the gap
           _r(CLASS_ROUTINE, None, 0.05, "F1"),      # too weak → no day
           _r(CLASS_STRUCTURAL, "F1", 0.5, "F1"),   # 23:30 IST stays Oct 29 locally
           _r(CLASS_ROUTINE, None, 0.22, "F1")]      # near-miss before first flag → ignored
    rec = recurrence_days(["A"] * 5, ts, res, tau=0.25)[("A", "F1")]
    assert rec["flagged_days"] == ["2022-10-26", "2022-10-29"]
    assert rec["near_miss_days"] == ["2022-10-27"] and rec["recurrence_count"] == 3


def test_recurrence_severity_and_cluster_annotation():
    assert recurrence_severity("GREEN", 1) == "GREEN"
    assert recurrence_severity("GREEN", 2) == "AMBER"
    assert recurrence_severity("GREEN", 5) == "AMBER"          # recurrence alone never trips RED from GREEN
    assert recurrence_severity("AMBER", 3) == "RED"
    c = Cluster("A_CLUSTER_01", "A", ["t1"], "x", "y", ["Latin"], ["F1"], "t1", 1.0, 1)
    (c2,) = annotate_recurrence([c], {("A", "F1"): {"recurrence_count": 3, "days": ["d1", "d2", "d3"]}})
    assert c2.recurrence_count == 3 and c2.recurrence_days == ["d1", "d2", "d3"] and c.recurrence_count == 0


# ---------------------------------------------------------------- evidential drift
def test_nudge_direction_and_clamp():
    a, x = unit(rng.standard_normal(D)), unit(rng.standard_normal(D))
    assert nudge(a, x, "confirm", 0.2) @ x > a @ x
    assert nudge(a, x, "reject", 0.2) @ x < a @ x
    far = unit(a + 5 * x)
    v, clamped = clamp_drift(far, a)
    assert clamped and np.degrees(np.arccos(np.clip(v @ a, -1, 1))) == pytest.approx(EVIDENTIAL_MAX_DRIFT_DEG, abs=1e-6)


def test_anchor_store_updates_logs_decays_and_resets(tmp_path):
    M = unit(rng.standard_normal((len(ANCHOR_IDS), D))).astype(np.float32)
    src = tmp_path / "anchors.npy"
    np.save(src, M)
    store = AnchorStore.working_copy(str(src), str(tmp_path / "live.npy"), str(tmp_path / "log.jsonl"))
    x = unit(M[0] + 0.5 * rng.standard_normal(D))
    u1 = store.update("F1", x, "confirm", "T1")
    u2 = store.update("F1", x, "confirm", "T2")
    assert u2.eta < u1.eta and u1.report_cos_after > u1.report_cos_before
    log = [json.loads(l) for l in open(tmp_path / "log.jsonl")]
    assert [l["seq"] for l in log] == [1, 2] and os.path.exists(log[0]["vectors_file"])
    z = np.load(log[0]["vectors_file"])
    assert np.allclose(z["after"] - z["before"], z["delta"], atol=1e-6)
    assert np.allclose(np.load(src), M)                               # source anchors untouched
    store.reset()
    assert np.allclose(store.matrix, M, atol=1e-6)
    with pytest.raises(ValueError):
        store.update("N0", x, "confirm")


def test_confirm_raises_margin_of_similar_held_out_report():
    M = unit(rng.standard_normal((len(ANCHOR_IDS), D)))
    topic = unit(rng.standard_normal(D))
    M[0] = unit(topic + 0.06 * rng.standard_normal(D))   # F1 is the held-out report's nearest anchor
    seen, held = unit(topic + 0.03 * rng.standard_normal(D)), unit(topic + 0.03 * rng.standard_normal(D))
    A0 = anchors_from_matrix(M.astype(np.float32))
    M2 = M.copy()
    M2[0] = nudge(M[0], seen, "confirm", 0.15)
    A1 = anchors_from_matrix(M2.astype(np.float32))
    from daraarvec.scoring import margin_scores
    m = lambda A: margin_scores(held[None].astype(np.float32), A, 0.9).margin[0]
    assert m(A1) > m(A0)


# ---------------------------------------------------------------- shadow
def test_dtw_and_similarity():
    t = np.linspace(0, 1, 60)
    ref = t ** 2
    assert dtw_mean_abs(ref, ref) == 0.0
    assert shadow_similarity(ref, ref)["shadow_index"] == pytest.approx(1.0)
    shifted = np.concatenate([np.zeros(5), ref[:-5]])
    flat = np.full(60, 0.3) + 0.01 * np.sin(np.arange(60))
    assert shadow_similarity(shifted, ref)["shadow_index"] > 0.8 > shadow_similarity(flat, ref)["shadow_index"]


def test_running_flag_requires_persistence():
    r = np.full(100, np.nan)
    r[48:52] = 0.9
    assert first_shadow_flag(r, 0.7, sustain_hours=6) is None
    r[60:70] = 0.8
    assert first_shadow_flag(r, 0.7, sustain_hours=6) == 65
    assert np.isnan(running_shadow_index(np.zeros(60), np.zeros(60))[:48]).all()


def test_pressure_curve_matches_collapse_pressure_at_report_times():
    M = np.eye(len(ANCHOR_IDS), D, dtype=np.float32)
    A = anchors_from_matrix(M)
    X = np.stack([M[0], M[1], M[5]])
    ts = ["2022-10-26T02:00:00+05:30", "2022-10-26T05:00:00+05:30", "2022-10-26T07:00:00+05:30"]
    res = [_r(CLASS_STRUCTURAL, "F1", .5, "F1"), _r(CLASS_STRUCTURAL, "F2", .5, "F2"), _r(CLASS_ROUTINE, None, 0, "F1")]
    grid, curve = pressure_curve(ts, X, res, A, "2022-10-26T00:00:00+05:30", "2022-10-26T10:00:00+05:30")
    from daraarvec.drift import structural_stress
    ref = collapse_pressure(np.array([2.0, 5.0, 7.0]), structural_stress(X, A), np.array([True, True, False]))
    assert curve[5] == pytest.approx(ref[1]) and curve[1] == 0.0 and grid[-1] == 10.0
