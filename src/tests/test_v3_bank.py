"""v3 scorer: citizen-voice bank + labelled-examples vote (daraarvec.scoring.Bank)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from daraarvec import scoring
from daraarvec.scoring import Bank, anchors_from_matrix, knn_vote, margin_scores


def _unit(M):
    M = np.asarray(M, dtype=np.float64)
    return M / np.linalg.norm(M, axis=-1, keepdims=True)


rng = np.random.default_rng(7)
D = 16
M = _unit(rng.normal(size=(6, D)))


def _bank(examples, labels, groups=None, alpha=0.0):
    return Bank(phrases=tuple(_unit(rng.normal(size=(3, D))) for _ in range(5)), routine=_unit(rng.normal(size=(2, D))),
                examples=_unit(examples), example_structural=np.asarray(labels, bool),
                example_groups=None if groups is None else np.asarray(groups), alpha=alpha, k=3)


def test_no_bank_is_v2_formula():
    X = _unit(rng.normal(size=(5, D)))
    r = margin_scores(X, anchors_from_matrix(M), 0.9)
    assert np.allclose(r.margin, (X @ M[:5].T).max(1) - 0.9 * (X @ M[5]))
    assert r.knn_vote is None and r.alpha == 0.0


def test_vote_sign_and_self_exclusion():
    E = _unit(rng.normal(size=(6, D)))
    b = _bank(E, [1, 1, 1, 0, 0, 0])
    v = knn_vote(E[:1], b)                      # E[0] itself must not vote
    S = (E[:1] @ E.T)[0]; S[0] = -np.inf
    nn = np.argsort(-S)[:3]; w = np.clip(S[nn], 0, None)
    exp = (w * np.where(np.array([1, 1, 1, 0, 0, 0], bool)[nn], 1, -1)).sum() / (w.sum() + 1e-9)
    assert np.isclose(v[0], exp)
    assert -1.0 <= v[0] <= 1.0


def test_same_incident_examples_do_not_vote_during_calibration():
    base = _unit(rng.normal(size=(1, D)))
    twin = _unit(base + 0.15 * rng.normal(size=(1, D)))    # paraphrase of the same incident (cos ≈ 0.9, not a copy)
    E = np.vstack([twin, _unit(rng.normal(size=(4, D)))])
    b = _bank(E, [1, 0, 0, 0, 0], groups=["G1", "a", "b", "c", "d"])
    with_twin = knn_vote(base, b)[0]
    without = knn_vote(base, b, query_groups=["G1"])[0]
    assert with_twin > without


def test_alpha_adds_vote_and_mode_is_valid():
    X = _unit(rng.normal(size=(4, D)))
    b = _bank(rng.normal(size=(8, D)), [1, 0] * 4)
    A0 = anchors_from_matrix(M, bank=b)
    r0, r1 = margin_scores(X, A0, 0.9), margin_scores(X, A0.with_alpha(0.5), 0.9)
    assert np.allclose(r1.margin - r0.margin, 0.5 * r0.knn_vote)
    assert set(r0.failure_idx.tolist()) <= set(range(5))


def test_calibrate_searches_alpha_for_v3():
    from daraarvec.evaluate import calibrate
    n = 40
    X = _unit(rng.normal(size=(n, D)))
    gold = rng.random(n) < 0.5
    df = pd.DataFrame({"split": ["calib"] * n, "gold_label": np.where(gold, "Structural Risk", "Routine / Safe"),
                       "token_id": [f"t{i}" for i in range(n)], "duplicate_group": [""] * n})
    b = _bank(X[:20], gold[:20])
    be = SimpleNamespace(p2=SimpleNamespace(margin_scores=scoring.margin_scores))
    cal = calibrate(X, df, anchors_from_matrix(M, bank=b), be)
    assert cal["scorer"] == "v3" and 0.0 <= cal["alpha"] <= 1.0
    cal2 = calibrate(X, df, anchors_from_matrix(M), be)
    assert cal2["scorer"] == "v2" and cal2["alpha"] == 0.0
