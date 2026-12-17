# STUB — replace with daraarvec.embed / daraarvec.script_tag (Phase 1)
"""Phase 3 fakes for Phase 1. Fake embedder per overview rule; crude script tagger."""
import hashlib
import unicodedata

import numpy as np

from daraarvec.config import EMBED_DIM


# STUB — replace with daraarvec.embed.embed_texts (Phase 1)
def embed_texts(texts: list[str], batch_size: int = 16, use_cache: bool = True) -> np.ndarray:
    out = np.zeros((len(texts), EMBED_DIM), dtype=np.float32)
    for i, t in enumerate(texts):
        if not t or not t.strip():
            raise ValueError("empty text")
        seed = int.from_bytes(hashlib.sha256(t.encode("utf-8")).digest()[:8], "big")
        v = np.random.default_rng(seed).standard_normal(EMBED_DIM)
        out[i] = (v / np.linalg.norm(v)).astype(np.float32)
    return out


_BLOCKS = (  # (start, end, script) — crude Unicode block lookup
    (0x0900, 0x097F, "Devanagari"), (0x0980, 0x09FF, "Bengali"), (0x0A00, 0x0A7F, "Gurmukhi"),
    (0x0A80, 0x0AFF, "Gujarati"), (0x0B00, 0x0B7F, "Oriya"), (0x0B80, 0x0BFF, "Tamil"),
    (0x0C00, 0x0C7F, "Telugu"), (0x0C80, 0x0CFF, "Kannada"), (0x0D00, 0x0D7F, "Malayalam"),
    (0x0600, 0x06FF, "Arabic"), (0x1C50, 0x1C7F, "Ol_Chiki"), (0xABC0, 0xABFF, "Meetei_Mayek"),
)


# STUB — replace with daraarvec.script_tag.tag_script (Phase 1)
def tag_script(text: str) -> str:
    """Script of the first letter character (first-char block lookup); no letters → "Unknown"."""
    for ch in text:
        if not unicodedata.category(ch).startswith("L"):
            continue
        cp = ord(ch)
        if cp < 0x0250:
            return "Latin"
        for lo, hi, name in _BLOCKS:
            if lo <= cp <= hi:
                return name
        return "Unknown"
    return "Unknown"
