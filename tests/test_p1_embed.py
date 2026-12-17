import hashlib
import json

import numpy as np
import pytest

from daraarvec import embed
from daraarvec.config import EMBED_DIM

NATIVE = 2048


def _fake_encode(texts):
    """Deterministic fake native-dim unit vectors; never loads the model."""
    out = []
    for t in texts:
        rng = np.random.default_rng(int.from_bytes(hashlib.sha256(t.encode()).digest()[:8], "little"))
        v = rng.standard_normal(NATIVE)
        out.append(v / np.linalg.norm(v))
    return np.asarray(out, dtype=np.float32)


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr(embed, "_encode_batch", _fake_encode)
    monkeypatch.setattr(embed, "_load", lambda: pytest.fail("model must not load in unit tests"))
    monkeypatch.setattr(embed, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(embed, "CALL_LOG_PATH", str(tmp_path / "calls.jsonl"))
    embed.reset_call_count()
    yield tmp_path
    embed.reset_call_count()


def test_shape_dtype_norm_order(fake):
    texts = ["a crack", "peeling paint", "दरार", "ফাটল"]
    x = embed.embed_texts(texts, batch_size=3)
    assert x.shape == (4, EMBED_DIM) and x.dtype == np.float32
    assert np.allclose(np.linalg.norm(x, axis=1), 1, atol=1e-5)
    # order preserved: each row equals the single-text embedding
    for i, t in enumerate(texts):
        assert np.allclose(x[i], embed.embed_texts([t])[0], atol=1e-6)
    # truncation + renorm of native vector
    ref = _fake_encode(["a crack"])[0][:EMBED_DIM]
    assert np.allclose(x[0], ref / np.linalg.norm(ref), atol=1e-6)


def test_empty_and_invalid(fake):
    assert embed.embed_texts([]).shape == (0, EMBED_DIM)
    with pytest.raises(ValueError):
        embed.embed_texts(["ok", "   "])
    with pytest.raises(ValueError):
        embed.embed_texts([""])


def test_cache_and_accounting(fake):
    embed.embed_texts(["one", "two", "three"], batch_size=2)
    assert embed.get_call_stats() == {"model_texts": 3, "model_batches": 2, "cache_hits": 0}
    assert embed.get_call_count() == 3
    embed.embed_texts(["one", "two", "four"])
    s = embed.get_call_stats()
    assert s["cache_hits"] == 2 and s["model_texts"] == 4 and s["model_batches"] == 3
    lines = [json.loads(l) for l in (fake / "calls.jsonl").read_text().splitlines()]
    assert [l["n_texts"] for l in lines] == [2, 1, 1]
    assert [l["cumulative"] for l in lines] == [2, 3, 4]
    assert lines[0]["caller"].endswith(":test_cache_and_accounting")
    assert set(lines[0]) == {"ts", "n_texts", "caller", "cumulative", "provider"}
    embed.reset_call_count()
    assert embed.get_call_stats() == {"model_texts": 0, "model_batches": 0, "cache_hits": 0}


def test_no_cache_and_duplicates(fake):
    x = embed.embed_texts(["dup", "dup"], use_cache=False)
    assert np.allclose(x[0], x[1])
    assert embed.get_call_stats()["model_texts"] == 1   # duplicates sent once
    embed.embed_texts(["dup"], use_cache=False)
    assert embed.get_call_stats()["cache_hits"] == 0


def test_cache_key_includes_model_and_dim():
    k = embed._key("x")
    assert k == hashlib.sha256(f"{embed.MODEL_ID}|{EMBED_DIM}|x".encode()).hexdigest()
