import json

import numpy as np
import pytest

from daraarvec import anchors, embed
from daraarvec.config import ANCHOR_IDS, EMBED_DIM
import hashlib


def _fake_encode(texts):
    out = []
    for t in texts:
        rng = np.random.default_rng(int.from_bytes(hashlib.sha256(t.encode()).digest()[:8], "little"))
        v = rng.standard_normal(2048)
        out.append(v / np.linalg.norm(v))
    return np.asarray(out, dtype=np.float32)


def test_anchor_texts_cover_ids():
    assert tuple(anchors.ANCHOR_TEXTS) == ANCHOR_IDS
    assert anchors.anchor_phrases(anchors.ANCHOR_TEXTS["N0"])[0] == "Peeling paint"
    assert anchors.anchor_phrases(anchors.ANCHOR_TEXTS["N0"])[-1] == "garbage near entrance"


def test_build_and_load_with_fake_model(monkeypatch, tmp_path):
    monkeypatch.setattr(embed, "_encode_batch", _fake_encode)
    monkeypatch.setattr(embed, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(embed, "CALL_LOG_PATH", str(tmp_path / "calls.jsonl"))
    monkeypatch.setattr(embed, "model_info", lambda: {"model_id": "m", "native_dim": 2048, "embed_dim": EMBED_DIM,
                                                      "pooling": "fake", "device": "cpu"})
    monkeypatch.setattr(anchors, "ANCHORS_PATH", str(tmp_path / "anchors.npy"))
    monkeypatch.setattr(anchors, "ANCHORS_META_PATH", str(tmp_path / "anchors_meta.json"))

    m = anchors.build_anchors()
    assert m.shape == (6, EMBED_DIM) and m.dtype == np.float32
    assert np.allclose(np.linalg.norm(m, axis=1), 1, atol=1e-5)
    # row = normalized mean of description + phrases
    d = anchors.ANCHOR_TEXTS["F2"]
    v = embed.embed_texts([d] + anchors.anchor_phrases(d)).mean(0)
    assert np.allclose(m[1], v / np.linalg.norm(v), atol=1e-5)

    loaded = anchors.load_anchor_matrix(str(tmp_path / "anchors.npy"))
    assert np.array_equal(loaded, m)
    meta = json.loads((tmp_path / "anchors_meta.json").read_text())
    assert [a["id"] for a in meta["anchors"]] == list(ANCHOR_IDS)
    assert np.array(meta["anchor_cosine_matrix"]).shape == (6, 6)
    assert meta["anchors"][0]["category"] == "Cable Corrosion & Fracture"


def test_load_missing_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        anchors.load_anchor_matrix(str(tmp_path / "nope.npy"))
