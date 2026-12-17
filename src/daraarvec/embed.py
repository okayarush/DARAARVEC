"""Param 2 Embedding wrapper — the only AI model call site in DaraarVec (PRD §4).

Uses the model's own remote-code `encode` (bidirectional Llama encoder → latent-attention pooling →
mean over text tokens → L2 norm, native 2048-d), document mode (no instruction prefix), then truncates
to EMBED_DIM and re-normalizes. Results are cached on disk; every cache miss is counted and logged.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import tempfile
import threading
from datetime import datetime, timezone

import numpy as np

from daraarvec.config import EMBED_DIM, MODEL_ID

CACHE_DIR = "data/cache"
_WRITABLE_CACHE_DIR = "/tmp/daraarvec/cache" if os.environ.get("VERCEL") else CACHE_DIR
CALL_LOG_PATH = "/tmp/daraarvec/param2_calls.jsonl" if os.environ.get("VERCEL") else "logs/param2_calls.jsonl"
POOLING = "latent-attention pooler + masked mean over text tokens (model.encode, no instruction), L2-normalized"

_lock = threading.Lock()
_model = None
_tokenizer = None
_device: str | None = None
_native_dim: int | None = None
_stats = {"model_texts": 0, "model_batches": 0, "cache_hits": 0}


# ---------------------------------------------------------------- model
def _pick_device() -> str:
    import torch
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _load():
    """Lazy singleton load of tokenizer + model."""
    global _model, _tokenizer, _device, _native_dim
    if _model is not None:
        return _model, _tokenizer
    with _lock:
        if _model is None:
            try:
                import torch
                from transformers import AutoModel, AutoTokenizer
            except ImportError as e:
                raise RuntimeError(
                    "Local Param 2 model requires torch and transformers; set PARAM2_PROVIDER=api for serverless."
                ) from e
            dev = _pick_device()
            dtype = torch.float32 if dev == "cpu" else torch.bfloat16  # card precision is bf16; fp32 on CPU
            tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
            model = AutoModel.from_pretrained(MODEL_ID, trust_remote_code=True, dtype=dtype).to(dev).eval()
            _native_dim = int(model.config.hidden_size)
            _tokenizer, _device, _model = tok, dev, model
    return _model, _tokenizer


def _load_dotenv(path: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")) -> None:
    """Minimal .env reader (KEY=VALUE lines). Real environment variables always win. Values are never printed."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()
PROVIDER = os.environ.get("PARAM2_PROVIDER", "local").strip().lower()   # "local" | "api"
API_URL = os.environ.get("PARAM2_API_URL", "")
API_MODEL = os.environ.get("PARAM2_API_MODEL", "param2-embedding")   # hosted model name
API_RETRIES = 3


def provider() -> str:
    return PROVIDER


def _encode_api(texts: list[str]) -> np.ndarray:
    """Hosted Param 2 Embedding endpoint. Key comes from PARAM2_API_KEY only; it is never logged or cached.

    Accepts the common response shapes: {"data": [{"embedding": [...]}, ...]} or {"embeddings": [[...], ...]}.
    Retries with exponential backoff; raises after API_RETRIES failures so the caller can mark rows pending.
    """
    import time
    import httpx
    key = os.environ.get("PARAM2_API_KEY") or os.environ.get("PARAM_API_KEY", "")
    if not (API_URL and key):
        raise RuntimeError("PARAM2_PROVIDER=api needs PARAM2_API_URL and PARAM2_API_KEY")
    last: Exception | None = None
    for attempt in range(API_RETRIES):
        try:
            r = httpx.post(API_URL, json={"model": API_MODEL, "input": texts},
                           headers={"Authorization": f"Bearer {key}"}, timeout=60)
            r.raise_for_status()
            body = r.json()
            rows = ([d["embedding"] for d in sorted(body["data"], key=lambda d: d.get("index", 0))]
                    if "data" in body else body["embeddings"])
            v = np.asarray(rows, dtype=np.float32)
            if v.shape[0] != len(texts) or v.shape[1] < EMBED_DIM:
                raise ValueError(f"unexpected embedding shape {v.shape}")
            return v
        except httpx.HTTPStatusError as e:
            last = e
            if e.response.status_code in (400, 401, 403, 404, 422):   # not transient: don't hammer the endpoint
                break
        except Exception as e:  # noqa: BLE001 — network/shape errors retry
            last = e
            time.sleep(0.5 * 2 ** attempt)
    code = getattr(getattr(last, "response", None), "status_code", None)
    raise RuntimeError(f"Param2 API failed: {type(last).__name__}{f' HTTP {code}' if code else ''}")


def _encode_batch(texts: list[str]) -> np.ndarray:
    """Run the model on one batch; returns native-dim unit vectors (n, native_dim) float32."""
    if PROVIDER == "api":
        return _encode_api(texts)
    import torch
    model, tok = _load()
    with torch.no_grad():
        e = model.encode(texts, tok, instruction=None, batch_size=len(texts))
    return e.float().numpy()


def _truncate_renorm(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)[:, :EMBED_DIM]
    n = np.linalg.norm(v, axis=1, keepdims=True)
    if np.any(n == 0):
        raise RuntimeError("zero-norm embedding after truncation")
    return (v / n).astype(np.float32)


# ---------------------------------------------------------------- cache
def _key(text: str) -> str:
    # local keys keep their original form so the existing cache stays valid; API vectors are cached apart
    pre = "" if PROVIDER == "local" else f"{PROVIDER}|"
    return hashlib.sha256(f"{pre}{MODEL_ID}|{EMBED_DIM}|{text}".encode("utf-8")).hexdigest()


def _cache_path(key: str, root: str = CACHE_DIR) -> str:
    return os.path.join(root, key[:2], key + ".npy")


def _cache_get(key: str) -> np.ndarray | None:
    roots = (CACHE_DIR, _WRITABLE_CACHE_DIR) if _WRITABLE_CACHE_DIR != CACHE_DIR else (CACHE_DIR,)
    for root in roots:
        try:
            v = np.load(_cache_path(key, root))
            if v.shape == (EMBED_DIM,):
                return v
        except (FileNotFoundError, ValueError, OSError):
            continue
    return None


def _cache_put(key: str, v: np.ndarray) -> None:
    """Atomic write (temp file + os.replace) so concurrent readers never see a partial file."""
    p = _cache_path(key, _WRITABLE_CACHE_DIR)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            np.save(f, v.astype(np.float32))
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ---------------------------------------------------------------- accounting
def _caller() -> str:
    this = os.path.abspath(__file__)
    for fr in inspect.stack()[1:]:
        if os.path.abspath(fr.filename) != this:
            mod = inspect.getmodule(fr.frame)
            return f"{mod.__name__ if mod else os.path.basename(fr.filename)}:{fr.function}"
    return "unknown:unknown"


def _log_batch(n: int, caller: str) -> None:
    _stats["model_texts"] += n
    _stats["model_batches"] += 1
    os.makedirs(os.path.dirname(CALL_LOG_PATH) or ".", exist_ok=True)
    line = {"ts": datetime.now(timezone.utc).isoformat(), "n_texts": n, "caller": caller, "provider": PROVIDER,
            "cumulative": _stats["model_texts"]}
    with open(CALL_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- public API
def embed_texts(texts: list[str], batch_size: int = 16, use_cache: bool = True) -> np.ndarray:
    """(len(texts), EMBED_DIM) float32 unit rows, order preserved."""
    texts = list(texts)
    for t in texts:
        if not isinstance(t, str) or not t.strip():
            raise ValueError("embed_texts: empty or whitespace-only text")
    out = np.zeros((len(texts), EMBED_DIM), dtype=np.float32)
    if not texts:
        return out

    keys = [_key(t) for t in texts]
    todo: dict[str, list[int]] = {}          # unique uncached text -> row indices
    for i, (t, k) in enumerate(zip(texts, keys)):
        v = _cache_get(k) if use_cache else None
        if v is not None:
            out[i] = v
            _stats["cache_hits"] += 1
        else:
            todo.setdefault(t, []).append(i)

    if todo:
        caller = _caller()
        uniq = list(todo)
        for s in range(0, len(uniq), max(1, batch_size)):
            chunk = uniq[s:s + batch_size]
            vecs = _truncate_renorm(_encode_batch(chunk))
            _log_batch(len(chunk), caller)
            for t, v in zip(chunk, vecs):
                if use_cache:
                    _cache_put(_key(t), v)
                for i in todo[t]:
                    out[i] = v
    return out


def get_call_count() -> int:
    return _stats["model_texts"]


def get_call_stats() -> dict:
    return dict(_stats)


def reset_call_count() -> None:
    for k in _stats:
        _stats[k] = 0


def model_info() -> dict:
    """Loads the model if needed (to report native dim and device)."""
    if PROVIDER == "api":
        return {"model_id": MODEL_ID, "native_dim": None, "embed_dim": EMBED_DIM, "pooling": "hosted API",
                "device": "remote", "provider": PROVIDER}
    _load()
    return {"provider": PROVIDER, "model_id": MODEL_ID, "native_dim": _native_dim, "embed_dim": EMBED_DIM,
            "pooling": POOLING, "device": _device}
