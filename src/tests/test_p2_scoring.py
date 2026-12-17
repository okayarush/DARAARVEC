import numpy as np
import pytest

from daraarvec.config import ANCHOR_IDS, CLASS_ROUTINE, CLASS_STRUCTURAL, EMBED_DIM, FAILURE_IDS
from daraarvec.scoring import anchors_from_matrix, classify, margin_scores

D = 8
LAM = 0.9


@pytest.fixture(autouse=True)
def _stubs(monkeypatch):
    monkeypatch.setenv("DARAARVEC_USE_STUBS", "1")


def basis_anchors(n0_tilt: float = 0.0):
    """F_i = e_i (i<5); n0 = e_5, optionally tilted toward F3 (= e_2)."""
    M = np.eye(D)[:6].copy()
    M[5, 2] = n0_tilt
    M[5] /= np.linalg.norm(M[5])
    return anchors_from_matrix(M)


def test_x_equals_f3():
    a = basis_anchors(n0_tilt=0.3)
    r = margin_scores(a.F[2:3], a, lam=LAM)
    assert r.failure_idx[0] == 2
    assert r.margin[0] == pytest.approx(1 - LAM * float(a.F[2] @ a.n0))
    assert r.fail_cos.shape == (1, 5) and r.max_fail_cos[0] == pytest.approx(1.0)
    c = classify(a.F[2:3], a, lam=LAM)[0]
    assert c.classification == CLASS_STRUCTURAL and c.failure_mode == "F3"


def test_x_equals_n0_is_routine():
    a = basis_anchors(n0_tilt=0.3)
    c = classify(a.n0[None, :], a, lam=LAM)[0]
    assert c.classification == CLASS_ROUTINE
    assert c.failure_mode is None
    assert c.nearest_failure_mode == "F3"  # tilt makes F3 nearest


def test_tau_boundary_is_routine():
    a = basis_anchors()
    x = a.F[0:1]  # margin exactly 1.0 (n0 orthogonal)
    assert classify(x, a, tau=1.0)[0].classification == CLASS_ROUTINE
    assert classify(x, a, tau=np.nextafter(1.0, 0))[0].classification == CLASS_STRUCTURAL


def test_rejects_non_unit_and_bad_shape():
    a = basis_anchors()
    with pytest.raises(ValueError):
        margin_scores(2 * a.F[:1], a)
    with pytest.raises(ValueError):
        margin_scores(np.ones((2, D + 1)) / np.sqrt(D + 1), a)
    with pytest.raises(ValueError):
        anchors_from_matrix(np.eye(D)[:5])


def test_batch_and_empty():
    a = basis_anchors()
    X = np.stack([a.F[4], a.n0, (a.F[1] + a.n0) / np.sqrt(2)])
    res = classify(X, a, lam=1.0, tau=0.25)
    assert [r.classification for r in res] == [CLASS_STRUCTURAL, CLASS_ROUTINE, CLASS_ROUTINE]
    assert res[2].margin_score == pytest.approx(0.0)
    assert classify(np.zeros((0, D)), a) == []


def test_stub_anchor_loader():
    from daraarvec.stubs.p2_phase1 import load_anchor_matrix
    M = load_anchor_matrix()
    assert M.shape == (len(ANCHOR_IDS), EMBED_DIM)
    a = anchors_from_matrix(M)
    assert a.ids == FAILURE_IDS and a.F.shape == (5, EMBED_DIM)
