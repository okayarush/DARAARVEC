import numpy as np
import pytest

from daraarvec.projection import pca_2d


def test_rank2_recovers_variance():
    rng = np.random.default_rng(1)
    basis = np.linalg.qr(rng.standard_normal((64, 2)))[0].T            # (2, 64)
    Z = rng.standard_normal((200, 2)) * [3.0, 1.0]
    X = Z @ basis + 5.0
    coords, info = pca_2d(X)
    assert sum(info["explained_variance_ratio"]) >= 0.99
    assert coords.shape == (200, 2)
    assert np.array(info["components"]).shape == (2, 64) and len(info["mean"]) == 64
    # coords reconstruct the data
    recon = coords @ np.array(info["components"]) + np.array(info["mean"])
    assert np.allclose(recon, X, atol=1e-8)


def test_fit_on_subset_and_determinism():
    rng = np.random.default_rng(2)
    F = rng.standard_normal((30, 10))
    X = rng.standard_normal((5, 10))
    c1, i1 = pca_2d(X, fit_on=F)
    c2, i2 = pca_2d(X, fit_on=F)
    assert np.array_equal(c1, c2)
    assert np.allclose(i1["mean"], F.mean(axis=0))
    ev = i1["explained_variance_ratio"]
    assert 0 < ev[1] <= ev[0] <= 1


def test_bad_shapes():
    with pytest.raises(ValueError):
        pca_2d(np.zeros((3, 4)), fit_on=np.zeros((3, 5)))
