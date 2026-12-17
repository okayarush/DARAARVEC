import json

import numpy as np
import pytest

from daraarvec.config import TAU_CANDIDATES
from daraarvec.evaluate import (FIXTURES, calibrate, confusion_metrics, evaluate_thresholds,
                                get_backend, load_labeled, pick_theta, run_all, velocity_sensitivity)


@pytest.fixture(autouse=True)
def _stubs(monkeypatch):
    monkeypatch.setenv("DARAARVEC_USE_STUBS", "1")


@pytest.fixture()
def setup():
    be = get_backend(real=False)
    df = load_labeled(FIXTURES["validation"])
    X = be.embed(df)
    anchors = be.p2.anchors_from_matrix(be.load_anchor_matrix())
    return be, df, X, anchors


# ---- confusion_metrics ---------------------------------------------------------------
def test_confusion_hand_case():
    g = np.array([1, 1, 1, 0, 0, 0, 0], bool)
    p = np.array([1, 1, 0, 1, 0, 0, 0], bool)
    m = confusion_metrics(g, p)
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (2, 1, 1, 3)
    assert m["precision"] == pytest.approx(2 / 3) and m["recall"] == pytest.approx(2 / 3)
    assert m["f1"] == pytest.approx(2 / 3) and m["f2"] == pytest.approx(2 / 3)


def test_confusion_zero_division():
    m = confusion_metrics(np.zeros(4, bool), np.zeros(4, bool))
    assert m["tn"] == 4 and m["precision"] == m["recall"] == m["f1"] == m["f2"] == 0.0
    m = confusion_metrics(np.ones(3, bool), np.zeros(3, bool))
    assert m["fn"] == 3 and m["precision"] == 0.0 and m["recall"] == 0.0
    m = confusion_metrics(np.array([], bool), np.array([], bool))
    assert m["precision"] == 0.0


def test_confusion_f2_weights_recall():
    g = np.array([1, 1, 1, 1, 0], bool)
    hi_rec = confusion_metrics(g, np.array([1, 1, 1, 1, 1], bool))
    hi_pre = confusion_metrics(g, np.array([1, 0, 0, 0, 0], bool))
    assert hi_rec["f2"] > hi_pre["f2"]


# ---- calibrate -----------------------------------------------------------------------
def test_calibrate_ignores_test_rows(setup):
    be, df, X, anchors = setup
    base = calibrate(X, df, anchors, be)
    test = (df["split"] == "test").to_numpy()
    df2 = df.copy()
    df2.loc[test, "gold_label"] = np.where(df2.loc[test, "gold_label"] == "Structural Risk",
                                           "Routine / Safe", "Structural Risk")
    X2 = X.copy()
    rng = np.random.default_rng(0)
    noise = rng.standard_normal(X2[test].shape)
    X2[test] = (noise / np.linalg.norm(noise, axis=1, keepdims=True)).astype(X2.dtype)
    assert calibrate(X2, df2, anchors, be) == base
    assert base["n_calib"] == int((~test).sum())
    assert base["lambda"] in (0.85, 0.90, 0.95, 1.00) and 0.0 <= base["tau"] <= 0.5


def test_calibrate_feasible_on_separable(setup):
    be, df, X, anchors = setup
    c = calibrate(X, df, anchors, be)
    if c["feasible"]:
        assert c["precision"] >= 0.80
    assert set(c) >= {"lambda", "tau", "objective", "precision", "recall", "feasible"}


# ---- evaluate_thresholds -------------------------------------------------------------
def test_evaluate_thresholds_rows_and_examples(setup):
    be, df, X, anchors = setup
    rows = evaluate_thresholds(X, df, anchors, 0.9, list(TAU_CANDIDATES), be)
    assert [r["tau"] for r in rows] == list(TAU_CANDIDATES)
    test = df[df["split"] == "test"].set_index("token_id")
    for r in rows:
        assert r["tp"] + r["fp"] + r["fn"] + r["tn"] == len(test)
        assert len(r["false_negatives"]) == r["fn"] and len(r["false_positives"]) == r["fp"]
        for e in r["false_negatives"] + r["false_positives"]:
            src = test.loc[e["token_id"]]
            assert e["raw_text"] == src["raw_text"] and e["language"] == src["language"]
            assert set(e) >= {"token_id", "language", "tier", "raw_text", "margin", "nearest_failure_mode"}
        for e in r["false_negatives"]:
            assert test.loc[e["token_id"], "gold_label"] == "Structural Risk" and e["margin"] <= r["tau"] + 1e-4
        assert set(r["by_tier"]) <= {"clear_failure", "clear_noise", "adversarial_near_miss",
                                     "emotional_nonstructural"}
    # recall is non-increasing in τ
    assert rows[0]["recall"] >= rows[1]["recall"] >= rows[2]["recall"]


# ---- velocity ------------------------------------------------------------------------
def test_velocity_sensitivity_shape():
    be = get_backend(real=False)
    v = velocity_sensitivity(FIXTURES["replay"], 0.9, 0.25, [0.005, 0.04], be)
    assert [r["theta"] for r in v] == [0.005, 0.04]
    for r in v:
        assert set(r) >= {"theta", "first_amber", "first_red", "hours_before_collapse_red"}


def test_pick_theta():
    rows = [{"theta": 0.005, "hours_before_collapse_red": 50}, {"theta": 0.01, "hours_before_collapse_red": 30},
            {"theta": 0.02, "hours_before_collapse_red": 10}, {"theta": 0.04, "hours_before_collapse_red": None}]
    assert pick_theta(rows) == (0.01, True)
    assert pick_theta(rows[2:])[1] is False


# ---- run_all -------------------------------------------------------------------------
def test_run_all_stub_writes_outputs(tmp_path):
    r = run_all(real=False, out_dir=str(tmp_path), paths=dict(FIXTURES))
    assert r["source"] == "stub"
    for name in ("calibration.json", "eval_report.json", "confusion_zone.json"):
        data = json.loads((tmp_path / name).read_text(encoding="utf-8"))
        assert data["source"] == "stub", name
    cal = json.loads((tmp_path / "calibration.json").read_text(encoding="utf-8"))
    assert {"lambda", "tau", "theta_velocity", "cluster_threshold", "source", "generated_at"} <= set(cal)
    rep = json.loads((tmp_path / "eval_report.json").read_text(encoding="utf-8"))
    assert len(rep["dedup"]) == 5 and len(rep["velocity"]) == 4
    assert isinstance(rep["tau_candidates_off_scale"], bool) and rep["param2_calls"] == 0
    md = (tmp_path / "pr_table.md").read_text(encoding="utf-8")
    assert "STUB" in md and "| τ |" in md
    cz = json.loads((tmp_path / "confusion_zone.json").read_text(encoding="utf-8"))
    kinds = [p["kind"] for p in cz["points"]]
    assert kinds.count("anchor") == 6 and kinds.count("report") == 40
    assert len(cz["explained_variance_ratio"]) == 2
