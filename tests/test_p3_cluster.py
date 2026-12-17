"""Phase 3 unit tests — vectors built directly; no model, stubs only."""
import importlib

import numpy as np
import pytest


@pytest.fixture(autouse=True)
def cl(monkeypatch):
    monkeypatch.setenv("DARAARVEC_USE_STUBS", "1")
    import daraarvec.cluster as mod
    return importlib.reload(mod)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def pair_with_cos(c, dim=4):
    """Two unit vectors with dot product exactly c (float64)."""
    a = np.zeros(dim); a[0] = 1.0
    b = np.zeros(dim); b[0] = c; b[1] = np.sqrt(1 - c * c)
    return a, b


def ts(h):
    return f"2022-10-28T{h:02d}:00:00+05:30"


# ---------------------------------------------------------------- sample fixture (P4 stand-in)
# 12 rows, 2 assets, 3 cross-lingual duplicate groups (gu/hi/en) + uniques + one Routine row.
SAMPLE = [  # token_id, asset, hour, text, gold_group, flagged
    ("GJ-2022-00001", "MORBI_JHULTO_PUL", 1, "પુલના કેબલ ઢીલા થઈ ગયા છે", "G1", True),
    ("MH-2022-00002", "MORBI_JHULTO_PUL", 2, "पुल के केबल ढीले हो गए हैं", "G1", True),
    ("EN-2022-00003", "MORBI_JHULTO_PUL", 3, "The bridge cables have gone slack", "G1", True),
    ("GJ-2022-00004", "MORBI_JHULTO_PUL", 4, "પુલ ઘણો ઝૂલે છે", "G2", True),
    ("MH-2022-00005", "MORBI_JHULTO_PUL", 5, "पुल बहुत ज़्यादा झूल रहा है", "G2", True),
    ("EN-2022-00006", "MORBI_JHULTO_PUL", 6, "The bridge sways far too much", "G2", True),
    ("EN-2022-00007", "MORBI_JHULTO_PUL", 7, "Rust on the anchor bolts", "", True),
    ("EN-2022-00008", "MORBI_JHULTO_PUL", 8, "Ticket counter queue is long", "", False),
    ("GJ-2022-00009", "MORBI_TOWN_HALL", 1, "દીવાલમાં તિરાડ પડી છે", "G3", True),
    ("MH-2022-00010", "MORBI_TOWN_HALL", 2, "दीवार में दरार आ गई है", "G3", True),
    ("EN-2022-00011", "MORBI_TOWN_HALL", 3, "A crack has opened in the wall", "G3", True),
    ("EN-2022-00012", "MORBI_TOWN_HALL", 4, "Plaster falling from the ceiling", "", True),
]


@pytest.fixture
def sample():
    rng = np.random.default_rng(7)
    dim = 64
    cent = {g: unit(rng.standard_normal(dim)) for g in ("G1", "G2", "G3")}
    X = []
    for _, _, _, _, g, _ in SAMPLE:
        base = cent[g] if g else unit(rng.standard_normal(dim))
        X.append(unit(base + 0.03 * rng.standard_normal(dim)))
    return dict(
        tok=[r[0] for r in SAMPLE], asset=[r[1] for r in SAMPLE], ts=[ts(r[2]) for r in SAMPLE],
        text=[r[3] for r in SAMPLE], gold={r[0]: r[4] for r in SAMPLE},
        flagged=np.array([r[5] for r in SAMPLE]), X=np.array(X),
        modes=["F1" if r[5] else None for r in SAMPLE],
    )


# ---------------------------------------------------------------- cluster_reports
def test_same_asset_near_duplicates_merge(cl):
    a, b = pair_with_cos(0.9)
    out = cl.cluster_reports(["A", "B"], ["X", "X"], [ts(1), ts(2)], np.array([a, b]),
                             np.array([True, True]))
    assert out == {"A": "X_CLUSTER_01", "B": "X_CLUSTER_01"}


def test_identical_vectors_on_different_assets_never_merge(cl):
    v = unit([1, 2, 3, 4])
    out = cl.cluster_reports(["A", "B"], ["X", "Y"], [ts(1), ts(2)], np.array([v, v]),
                             np.array([True, True]))
    assert out == {"A": "X_CLUSTER_01", "B": "Y_CLUSTER_01"}


@pytest.mark.parametrize("linkage", ["single", "complete"])
def test_threshold_is_strict(cl, linkage):
    a, b = pair_with_cos(0.78)
    assert float(a @ b) == 0.78
    out = cl.cluster_reports(["A", "B"], ["X", "X"], [ts(1), ts(2)], np.array([a, b]),
                             np.array([True, True]), threshold=0.78, linkage=linkage)
    assert out["A"] != out["B"]


def chain_vectors():
    A = np.array([1.0, 0, 0])
    B = np.array([0.8, 0.6, 0])
    C = np.array([0.5, 2 / 3, np.sqrt(1 - 0.25 - 4 / 9)])
    assert np.isclose(A @ B, 0.8) and np.isclose(B @ C, 0.8) and np.isclose(A @ C, 0.5)
    return np.array([A, B, C])


def test_chaining_single_vs_complete(cl):
    args = (["A", "B", "C"], ["X"] * 3, [ts(1), ts(2), ts(3)], chain_vectors(), np.ones(3, bool))
    single = cl.cluster_reports(*args, linkage="single")
    complete = cl.cluster_reports(*args, linkage="complete")
    assert len(set(single.values())) == 1
    assert complete == {"A": "X_CLUSTER_01", "B": "X_CLUSTER_01", "C": "X_CLUSTER_02"}


def test_non_flagged_none_and_singletons_get_ids(cl):
    a, b = pair_with_cos(0.1)
    out = cl.cluster_reports(["A", "B", "C"], ["X"] * 3, [ts(1), ts(2), ts(3)],
                             np.array([a, b, a]), np.array([True, True, False]))
    assert out == {"A": "X_CLUSTER_01", "B": "X_CLUSTER_02", "C": None}


def test_numbering_by_earliest_member_then_token_id(cl):
    a, b = pair_with_cos(0.0)
    # Same timestamp → token_id breaks the tie ("P" < "Q").
    out = cl.cluster_reports(["Q", "P"], ["X", "X"], [ts(1), ts(1)], np.array([a, b]),
                             np.array([True, True]))
    assert out == {"P": "X_CLUSTER_01", "Q": "X_CLUSTER_02"}


def test_numbering_uses_real_instant_across_offsets(cl):
    a, b = pair_with_cos(0.0)
    # 10:00+05:30 == 04:30Z is earlier than 05:00Z although it sorts later as a string.
    out = cl.cluster_reports(["A", "B"], ["X", "X"],
                             ["2022-10-28T05:00:00+00:00", "2022-10-28T10:00:00+05:30"],
                             np.array([a, b]), np.array([True, True]))
    assert out == {"B": "X_CLUSTER_01", "A": "X_CLUSTER_02"}


@pytest.mark.parametrize("linkage", ["single", "complete"])
def test_numbering_stable_under_shuffle(cl, sample, linkage):
    s = sample
    ref = cl.cluster_reports(s["tok"], s["asset"], s["ts"], s["X"], s["flagged"], linkage=linkage)
    rng = np.random.default_rng(0)
    for _ in range(5):
        p = rng.permutation(len(s["tok"]))
        got = cl.cluster_reports([s["tok"][i] for i in p], [s["asset"][i] for i in p],
                                 [s["ts"][i] for i in p], s["X"][p], s["flagged"][p], linkage=linkage)
        assert got == ref


def test_input_validation(cl):
    a, b = pair_with_cos(0.5)
    X = np.array([a, b])
    with pytest.raises(ValueError):
        cl.cluster_reports(["A", "A"], ["X", "X"], [ts(1), ts(2)], X, np.ones(2, bool))
    with pytest.raises(ValueError):
        cl.cluster_reports(["A", "B"], ["X"], [ts(1), ts(2)], X, np.ones(2, bool))
    with pytest.raises(ValueError):
        cl.cluster_reports(["A", "B"], ["X", "X"], [ts(1), ts(2)], X, np.ones(2, bool),
                           linkage="average")


# ---------------------------------------------------------------- sample fixture end-to-end
@pytest.mark.parametrize("linkage", ["single", "complete"])
def test_sample_recovers_cross_lingual_groups(cl, sample, linkage):
    s = sample
    asg = cl.cluster_reports(s["tok"], s["asset"], s["ts"], s["X"], s["flagged"], linkage=linkage)
    m = cl.pairwise_dedup_metrics(asg, s["gold"])
    assert m == {"precision": 1.0, "recall": 1.0, "f1": 1.0, "n_pred_pairs": 9, "n_gold_pairs": 9}
    assert asg["EN-2022-00008"] is None


def test_summarize_clusters(cl, sample):
    s = sample
    asg = cl.cluster_reports(s["tok"], s["asset"], s["ts"], s["X"], s["flagged"])
    clusters = cl.summarize_clusters(asg, s["tok"], s["asset"], s["ts"], s["text"], s["X"], s["modes"])
    assert [c.cluster_id for c in clusters] == [
        "MORBI_JHULTO_PUL_CLUSTER_01", "MORBI_JHULTO_PUL_CLUSTER_02", "MORBI_JHULTO_PUL_CLUSTER_03",
        "MORBI_TOWN_HALL_CLUSTER_01", "MORBI_TOWN_HALL_CLUSTER_02"]
    g1 = clusters[0]
    assert g1.token_ids == ["GJ-2022-00001", "MH-2022-00002", "EN-2022-00003"]
    assert g1.scripts == ["Devanagari", "Gujarati", "Latin"]
    assert g1.failure_modes == ["F1"] and g1.size == 3
    assert (g1.first_seen, g1.last_seen) == (ts(1), ts(3))
    assert 0.9 < g1.mean_intra_cos < 1.0
    # medoid = argmax mean cos to other members
    Xa = s["X"][:3]; S = Xa @ Xa.T
    assert g1.medoid_token_id == g1.token_ids[int(np.argmax((S.sum(1) - 1) / 2))]
    single = clusters[2]
    assert single.token_ids == ["EN-2022-00007"] and single.mean_intra_cos == 1.0
    assert single.medoid_token_id == "EN-2022-00007" and single.scripts == ["Latin"]
    assert sum(c.size for c in clusters) == int(s["flagged"].sum())


def test_summarize_medoid_tie_goes_to_earliest(cl):
    v = unit([1, 1, 0])
    clusters = cl.summarize_clusters({"B": "X_CLUSTER_01", "A": "X_CLUSTER_01"}, ["B", "A"],
                                     ["X", "X"], [ts(2), ts(1)], ["b", "a"], np.array([v, v]),
                                     ["F2", "F1"])
    (c,) = clusters
    assert c.token_ids == ["A", "B"] and c.medoid_token_id == "A"
    assert c.failure_modes == ["F1", "F2"] and np.isclose(c.mean_intra_cos, 1.0)


def test_summarize_sorts_numerically(cl):
    a, b = pair_with_cos(0.0)
    asg = {"A": "X_CLUSTER_10", "B": "X_CLUSTER_02"}
    clusters = cl.summarize_clusters(asg, ["A", "B"], ["X", "X"], [ts(1), ts(2)], ["a", "b"],
                                     np.array([a, b]), [None, None])
    assert [c.cluster_id for c in clusters] == ["X_CLUSTER_02", "X_CLUSTER_10"]
    assert clusters[0].failure_modes == []


# ---------------------------------------------------------------- pairwise_dedup_metrics
def test_pairwise_metrics_hand_checked(cl):
    asg = {"a": "C1", "b": "C1", "c": "C1", "d": "C2", "e": None}
    gold = {"a": "g1", "b": "g1", "c": "g2", "d": "g2", "e": "g1"}
    # pred pairs: ab, ac, bc (3). gold pairs among flagged: ab, cd (2; ae excluded, e not flagged).
    m = cl.pairwise_dedup_metrics(asg, gold)
    assert m["n_pred_pairs"] == 3 and m["n_gold_pairs"] == 2
    assert np.isclose(m["precision"], 1 / 3) and np.isclose(m["recall"], 1 / 2)
    assert np.isclose(m["f1"], 0.4)


def test_pairwise_metrics_empty_conventions(cl):
    m = cl.pairwise_dedup_metrics({"a": "C1", "b": "C2"}, {"a": "", "b": ""})
    assert m == {"precision": 1.0, "recall": 1.0, "f1": 1.0, "n_pred_pairs": 0, "n_gold_pairs": 0}
    m = cl.pairwise_dedup_metrics({"a": "C1", "b": "C2"}, {"a": "g", "b": "g"})
    assert (m["precision"], m["recall"], m["f1"]) == (1.0, 0.0, 0.0)
