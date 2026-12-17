"""v2: Language-Neutral Lens, Corroborated Collapse Pressure, mode-gated clusters."""
import numpy as np
import pytest

from daraarvec.cluster import cluster_reports
from daraarvec.config import PRESSURE_BETA, STRESS_AMBER, STRESS_RED
from daraarvec.drift import collapse_pressure
from daraarvec.lens import fit_lens, script_key

rng = np.random.default_rng(0)
D = 1024
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)


def test_script_key_splits_latin():
    assert script_key("deewar mein crack hai") == "Latin/Hinglish"
    assert script_key("the wall has a fracture") == "Latin/English"
    assert script_key("પુલ હાલે છે") == "Gujarati"


def test_lens_removes_script_offset_and_aligns_translations():
    common, gu_off, en_off, meaning = (unit(rng.standard_normal(D)) for _ in range(4))
    gu_txt, en_txt = "પુલ ના તાર તૂટ્યા", "bridge cable wires snapped"
    bg_X, bg_t = [], []
    for _ in range(40):  # background: unrelated meanings, two scripts
        bg_X.append(unit(3 * common + 2 * gu_off + rng.standard_normal(D) * 0.01)); bg_t.append(gu_txt)
        bg_X.append(unit(3 * common + 2 * en_off + rng.standard_normal(D) * 0.01)); bg_t.append(en_txt)
    lens = fit_lens(np.array(bg_X), bg_t, shrink=0.0)   # isolate the mechanism; shrinkage tested below
    a = unit(3 * common + 2 * gu_off + meaning)
    b = unit(3 * common + 2 * en_off + meaning)
    za, zb = lens.transform(np.stack([a, b]), [gu_txt, en_txt])
    assert np.allclose(np.linalg.norm(za), 1, atol=1e-5)
    other = unit(3 * common + 2 * gu_off + unit(rng.standard_normal(D)))   # different meaning, same script
    (zo,) = lens.transform(other[None], [gu_txt])
    assert za @ zb > 0.95 > a @ b                 # translation pair aligned after lens
    assert zo @ zb < other @ b                    # unrelated pair pushed apart


def test_lens_shrinks_rare_scripts_to_global_mean():
    X = unit(rng.standard_normal((10, D)))
    lens = fit_lens(X, ["english text here"] * 9 + ["পুল"])
    w = 1 / (1 + lens.shrink)
    exp = w * lens.script_means["Bengali"] + (1 - w) * lens.mu
    assert np.allclose(lens.offset("পুল"), exp)
    assert np.allclose(lens.offset("ತಮಿಳು ಕನ್ನಡ"), lens.mu)   # unseen script → global mean


def test_single_report_never_reaches_amber():
    p = collapse_pressure(np.array([0.0]), np.array([5.0]), np.array([True]))
    assert p[0] == pytest.approx(PRESSURE_BETA) and p[0] < STRESS_AMBER


def test_corroboration_accumulates_and_decays():
    h = np.array([0.0, 1, 2, 3, 4, 100])
    p = collapse_pressure(h, np.ones(6), np.array([True] * 5 + [False]))
    assert all(np.diff(p[:5]) > 0) and p[4] >= STRESS_RED
    assert p[5] < p[4] / 4                                  # 96 h of silence → pressure fades


def test_echo_discount():
    h = np.arange(4.0)
    indep = collapse_pressure(h, np.ones(4), np.ones(4, bool), ["a", "b", "c", "d"])
    echo = collapse_pressure(h, np.ones(4), np.ones(4, bool), ["a", "a", "a", "a"])
    assert echo[-1] < indep[-1]


def test_routine_reports_add_no_pressure():
    p = collapse_pressure(np.arange(3.0), np.ones(3), np.array([False, True, False]))
    assert p[0] == 0 and p[2] < p[1] + 1e-12


def test_mode_gated_clusters():
    v = unit(rng.standard_normal(D))
    X = np.stack([v, v, v])
    ts = [f"2022-10-28T0{i}:00:00+05:30" for i in range(3)]
    plain = cluster_reports(["a", "b", "c"], ["X"] * 3, ts, X, np.ones(3, bool), threshold=0.5)
    gated = cluster_reports(["a", "b", "c"], ["X"] * 3, ts, X, np.ones(3, bool), threshold=0.5,
                            failure_modes=["F1", "F1", "F4"])
    assert len(set(plain.values())) == 1
    assert gated["a"] == gated["b"] != gated["c"]
