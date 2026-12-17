"""Hosted Param 2 provider path: request shape, ordering, logging, no key leakage. Network is mocked."""
import json

import httpx
import numpy as np
import pytest

from daraarvec import embed as E


class _Resp:
    def __init__(self, body, code=200):
        self._b, self.status_code = body, code
        self.request = httpx.Request("POST", "https://example.invalid")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=self.request, response=self)

    def json(self):
        return self._b


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "PROVIDER", "api")
    monkeypatch.setattr(E, "API_URL", "https://example.invalid/v1/embeddings")
    monkeypatch.setenv("PARAM2_API_KEY", "sk-test-secret")
    monkeypatch.setattr(E.time if hasattr(E, "time") else __import__("time"), "sleep", lambda *_: None)
    return monkeypatch


def test_api_request_and_order(api):
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json, headers=headers)
        n = len(json["input"])
        rng = np.random.default_rng(0)
        vecs = rng.normal(size=(n, 2048))
        data = [{"index": i, "embedding": vecs[i].tolist()} for i in range(n)]
        return _Resp({"data": data[::-1]})            # deliberately out of order

    api.setattr(httpx, "post", fake_post)
    v = E._encode_api(["a", "b", "c"])
    assert seen["body"]["model"] == E.API_MODEL
    assert seen["headers"]["Authorization"] == "Bearer sk-test-secret"
    assert v.shape == (3, 2048)
    rng = np.random.default_rng(0)
    assert np.allclose(v, rng.normal(size=(3, 2048)).astype(np.float32))   # re-sorted by index


def test_api_auth_error_does_not_retry_or_leak_key(api):
    calls = []

    def fake_post(*a, **k):
        calls.append(1)
        return _Resp({"error": "bad key"}, code=401)

    api.setattr(httpx, "post", fake_post)
    with pytest.raises(RuntimeError) as ei:
        E._encode_api(["x"])
    assert len(calls) == 1
    assert "401" in str(ei.value) and "sk-test-secret" not in str(ei.value)
