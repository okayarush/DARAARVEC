# STUB — replace with daraarvec.anchors (Phase 1)
"""Phase 2's fake of Phase 1's anchor loader. Never loads the model."""
import hashlib

import numpy as np

from daraarvec.config import ANCHOR_IDS, ANCHORS_PATH, EMBED_DIM


# STUB — replace with daraarvec.embed.embed_texts (Phase 1)
def _fake_embed(text: str) -> np.ndarray:
    seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")
    v = np.random.default_rng(seed).standard_normal(EMBED_DIM)
    return (v / np.linalg.norm(v)).astype(np.float32)


# STUB — replace with daraarvec.anchors.load_anchor_matrix (Phase 1)
def load_anchor_matrix(path: str = ANCHORS_PATH) -> np.ndarray:
    """(6, EMBED_DIM) float32, rows in ANCHOR_IDS order. `path` is ignored."""
    return np.stack([_fake_embed("__anchor_" + aid) for aid in ANCHOR_IDS])
