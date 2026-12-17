import numpy as np
import pytest

from daraarvec.config import CLASS_ROUTINE, CLASS_STRUCTURAL, STRESS_AMBER, STRESS_RED
from daraarvec.drift import (alert_level, asset_timeline, collapse_direction, drift_velocity,
                             first_alert, structural_stress)
from daraarvec.scoring import anchors_from_matrix, classify

D = 8
A = anchors_from_matrix(np.eye(D)[:6])  # F_i = e_i, n0 = e_5


def mix(i: int, c: float) -> np.ndarray:
    """Unit vector c·F_i + sqrt(1−c²)·n0."""
    return c * A.F[i] + np.sqrt(1 - c * c) * A.n0


# ---- stress -------------------------------------------------------------------------
def test_collapse_direction_unit():
    d = collapse_direction(A)
    assert np.linalg.norm(d) == pytest.approx(1.0)
    assert d @ A.n0 < 0 < d @ A.F.mean(axis=0)


def test_stress_calibration():
    fbar = A.F.mean(axis=0)
    s = structural_stress(np.stack([A.n0, fbar, fbar / np.linalg.norm(fbar)]), A)
    assert s[0] == pytest.approx(0.0, abs=1e-6)
    assert s[1] == pytest.approx(1.0, abs=1e-6)
    assert s[2] > s[1]  # unit-normalized f̄ is further along d
    raw = structural_stress(A.n0[None], A, calibrated=False)
    assert raw[0] == pytest.approx(A.n0 @ collapse_direction(A))


def test_stress_monotone_in_failure_weight():
    s = structural_stress(np.stack([mix(0, c) for c in (0.2, 0.5, 0.8, 1.0)]), A)
    assert np.all(np.diff(s) > 0)


# ---- velocity -----------------------------------------------------------------------
def test_linear_velocity():
    h = np.arange(0, 10, dtype=float)
    v = drift_velocity(h, 0.02 * h, window_hours=24)
    assert v[0] == 0.0
    np.testing.assert_allclose(v[1:], 0.02, atol=1e-12)


def test_single_point_and_zero_variance():
    assert drift_velocity(np.array([5.0]), np.array([0.3])).tolist() == [0.0]
    assert drift_velocity(np.array([1.0, 1.0]), np.array([0.1, 0.9])).tolist() == [0.0, 0.0]
    assert drift_velocity(np.array([]), np.array([])).size == 0


def test_window_excludes_old_points():
    h = np.array([0.0, 1.0, 30.0, 31.0])
    s = np.array([0.0, 1.0, 0.5, 0.4])  # old steep rise must not leak into hour 30+
    v = drift_velocity(h, s, window_hours=24)
    assert v[1] == pytest.approx(1.0)
    assert v[2] == 0.0
    assert v[3] == pytest.approx(-0.1)


def test_unsorted_hours_rejected():
    with pytest.raises(ValueError):
        drift_velocity(np.array([2.0, 1.0]), np.array([0.0, 0.0]))


# ---- alerts -------------------------------------------------------------------------
@pytest.mark.parametrize("s,vel,modes,expected", [
    (STRESS_RED, 0.0, 1, "RED"),                # stress branch, boundary inclusive
    (0.10, 0.05, 2, "RED"),                     # velocity branch
    (0.10, 0.05, 1, "GREEN"),                   # velocity needs ≥2 modes
    (0.40, 0.05, 1, "AMBER"),
    (0.10, 0.01, 3, "GREEN"),                   # velocity == θ is not > θ
    (STRESS_AMBER, 0.0, 0, "AMBER"),            # amber boundary inclusive
    (np.nextafter(STRESS_AMBER, 0), 0.0, 0, "GREEN"),
])
def test_alert_table(s, vel, modes, expected):
    assert alert_level(s, vel, modes, theta_velocity=0.01) == expected


# ---- timeline -----------------------------------------------------------------------
def _scenario():
    # (token, timestamp, vector) — given out of order with mixed offsets
    rows = [
        ("D", "2022-10-28T08:00:00+00:00", A.F[2]),            # F3, s=1     → RED (stress)
        ("A", "2022-10-28T10:00:00+05:30", A.n0),              # routine, 04:30Z
        ("C", "2022-10-28T11:30:00+05:30", mix(1, 0.85)),      # F2, 06:00Z  → RED (velocity)
        ("E", "2022-10-28T07:00:00+00:00", A.n0),              # routine
        ("B", "2022-10-28T05:00:00+00:00", mix(0, 0.8)),       # F1, AMBER
    ]
    tok, ts, X = zip(*rows)
    X = np.stack(X)
    return list(tok), list(ts), X, classify(X, A)


def test_timeline_scenario():
    tok, ts, X, res = _scenario()
    assert [r.classification for r in res] == [CLASS_STRUCTURAL, CLASS_ROUTINE, CLASS_STRUCTURAL,
                                               CLASS_ROUTINE, CLASS_STRUCTURAL]
    tl = asset_timeline(tok, ts, X, res, A, stress_model="report")
    by = {p.token_id: p for p in tl}
    assert [p.token_id for p in tl] == ["A", "B", "C", "E", "D"]
    assert [p.hours for p in tl] == [0.0, 0.5, 1.5, 2.5, 3.5]
    assert by["A"].alert_level == "GREEN" and by["A"].velocity == 0.0 and by["A"].stress == pytest.approx(0)
    assert by["B"].alert_level == "AMBER" and by["B"].active_failure_modes == ["F1"]
    assert by["C"].stress < STRESS_RED
    assert by["C"].velocity == pytest.approx(by["C"].stress - by["B"].stress)
    assert by["C"].active_failure_modes == ["F1", "F2"] and by["C"].alert_level == "RED"
    assert by["E"].alert_level == "GREEN" and by["E"].velocity == by["C"].velocity
    assert by["D"].alert_level == "RED" and by["D"].stress == pytest.approx(1.0)
    assert first_alert(tl).token_id == "C"
    assert first_alert(tl, "AMBER").token_id == "B"
    assert by["C"].timestamp == "2022-10-28T11:30:00+05:30"  # original string preserved


def test_first_alert_none_and_empty_timeline():
    tok, ts, X, res = _scenario()
    tl = asset_timeline(tok[1:2], ts[1:2], X[1:2], res[1:2], A)
    assert first_alert(tl) is None
    assert asset_timeline([], [], np.zeros((0, D)), [], A) == []


def test_naive_timestamp_rejected():
    tok, ts, X, res = _scenario()
    ts[0] = "2022-10-28T08:00:00"
    with pytest.raises(ValueError):
        asset_timeline(tok, ts, X, res, A)
