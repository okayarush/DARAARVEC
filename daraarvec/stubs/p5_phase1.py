# STUB — replace with daraarvec.embed / daraarvec.anchors / daraarvec.script_tag (Phase 1)
"""Phase 5 fakes for Phase 1.

Besides the overview's hash embedder, this offers a *label-aware* fake: `embed_labeled(df)` builds each
vector from the row's gold labels, so precision/recall come out non-trivial (not 0.5 noise). Its numbers
are only for exercising the harness. They are never results: every output built on them says "source": "stub".
"""
from __future__ import annotations

import hashlib

import numpy as np

from daraarvec.config import ANCHOR_IDS, EMBED_DIM

_ANCHOR_SEED = 20221030
_calls = {"n": 0}


def _seed(s: str) -> int:
    return int.from_bytes(hashlib.sha256(s.encode("utf-8")).digest()[:8], "big")


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


# STUB — replace with daraarvec.embed.embed_texts (Phase 1)
def embed_texts(texts: list[str], batch_size: int = 16, use_cache: bool = True) -> np.ndarray:
    out = np.zeros((len(texts), EMBED_DIM), dtype=np.float32)
    for i, t in enumerate(texts):
        if not t or not t.strip():
            raise ValueError("empty text")
        out[i] = _unit(np.random.default_rng(_seed(t)).standard_normal(EMBED_DIM))
    return out


# STUB — replace with daraarvec.embed.get_call_count (Phase 1)
def get_call_count() -> int:
    return 0  # no model is ever called by a stub


# STUB — replace with daraarvec.anchors.load_anchor_matrix (Phase 1)
def load_anchor_matrix(path: str | None = None) -> np.ndarray:
    """6 random orthonormal unit rows (F1..F5, N0), seeded."""
    g = np.random.default_rng(_ANCHOR_SEED).standard_normal((EMBED_DIM, len(ANCHOR_IDS)))
    q, _ = np.linalg.qr(g)
    return q.T.astype(np.float64)


# STUB — replace with daraarvec.script_tag.tag_script (Phase 1)
def tag_script(text: str) -> str:
    for ch in text:
        cp = ord(ch)
        if ch.isalpha():
            if cp < 0x0250:
                return "Latin"
            if 0x0900 <= cp <= 0x097F:
                return "Devanagari"
            if 0x0A80 <= cp <= 0x0AFF:
                return "Gujarati"
            return "Other"
    return "Unknown"


# (alpha on the gold anchor, beta on the opposing anchor, noise scale) per tier.
# Adversarial / emotional rows sit near the decision boundary on purpose.
_TIER_MIX = {
    "clear_failure": (1.00, 0.15, 0.55),
    "clear_noise": (1.00, 0.10, 0.55),
    "adversarial_near_miss": (0.60, 0.45, 0.65),
    "emotional_nonstructural": (0.55, 0.40, 0.65),
}


# STUB — label-aware fake for Phase 5 only (no real counterpart; real path is embed_texts(raw_text))
def embed_labeled(df) -> np.ndarray:
    """X = normalize(α·anchor[gold] + β·anchor[opposite] + noise), deterministic per token_id.

    gold N0 → opposite is a failure anchor (chosen by hash); gold F* → opposite is N0. Rows sharing a
    non-empty duplicate_group share most of their noise, so the fake dedup has something to find.
    """
    A = load_anchor_matrix()
    idx = {a: i for i, a in enumerate(ANCHOR_IDS)}
    n0 = idx["N0"]
    out = np.zeros((len(df), EMBED_DIM), dtype=np.float64)
    for r, row in enumerate(df.to_dict("records")):
        gold = row.get("gold_failure_mode") or "N0"
        tier = row.get("tier") or ("clear_noise" if gold == "N0" else "clear_failure")
        alpha, beta, sigma = _TIER_MIX.get(tier, _TIER_MIX["clear_failure"])
        rng = np.random.default_rng(_seed("row:" + str(row["token_id"])))
        alpha *= rng.uniform(0.8, 1.2)
        beta *= rng.uniform(0.6, 1.4)
        opp = n0 if gold != "N0" else _seed("opp:" + str(row["token_id"])) % 5
        own = _unit(rng.standard_normal(EMBED_DIM))
        grp = row.get("duplicate_group") or ""
        if grp:
            shared = _unit(np.random.default_rng(_seed("grp:" + grp)).standard_normal(EMBED_DIM))
            noise = _unit(0.9 * shared + 0.25 * own)
        else:
            noise = own
        out[r] = alpha * A[idx[gold]] + beta * A[opp] + sigma * noise
    return _unit(out).astype(np.float32)
