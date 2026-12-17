# Phase 1 — Embedding wrapper, anchor indexing, Unicode script tagging

> **PASTE INTO A NEW CLAUDE CODE SESSION:**
> You are building Phase 1 of DaraarVec in this directory. Read `PRD.md` (§4, §5.1, §5.2 step 1–2) and `phases/00-overview.md` (shared constants, schemas, file ownership, stub convention), then this file. Create `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt`, and empty `__init__.py` files verbatim from the overview if absent. Build exactly the Interface Contract below, only in files Phase 1 owns. No LLMs, no other ML models, no generated text. Unit tests must not load the model; one `@pytest.mark.integration` test may. Starts immediately — no dependencies. Finish by running `pytest -q` and `python -m daraarvec.anchors build`, and report the anchor cosine matrix.

## Scope
1. `daraarvec/embed.py` — load `bharatgenai/Param2-Embedding-1.4B` once (lazy singleton) via `transformers` with `trust_remote_code=True`. Read the model card / remote code to use the model's intended pooling (or its own `encode` method if provided). No instruction prefix. Truncate to `EMBED_DIM` (1024) then L2-renormalize; record native dim. Device auto (cuda → mps → cpu), eval mode, `torch.no_grad`.
2. Disk cache keyed by `sha256(MODEL_ID + "|" + str(EMBED_DIM) + "|" + text)` under `data/cache/` (one `.npy` per key or a single npz/sqlite — your choice; must be safe if two processes read concurrently).
3. API-call accounting (PRD §4 "Full API Transparency"): every text sent to the model (cache misses) increments a counter and appends a line to `logs/param2_calls.jsonl`. Cache hits counted separately.
4. `daraarvec/anchors.py` — build `data/anchors.npy` from the six PRD §5.1 descriptions. Each anchor = mean of embeddings of (a) the full canonical description and (b) each comma-separated phrase in it, then L2-renormalized. CLI: `python -m daraarvec.anchors build [--force]`.
5. `daraarvec/script_tag.py` — deterministic Unicode-range script tagging (PRD §5.2 step 1). Zero model calls.

## Interface contract
```python
# daraarvec/embed.py
def embed_texts(texts: list[str], batch_size: int = 16, use_cache: bool = True) -> np.ndarray
    # (len(texts), EMBED_DIM) float32, each row ‖x‖₂ = 1 (±1e-5). Empty list → shape (0, EMBED_DIM).
    # Order preserved. Empty/whitespace string → raise ValueError.
def get_call_count() -> int          # texts actually sent to the model this process (cache misses)
def get_call_stats() -> dict         # {"model_texts": int, "model_batches": int, "cache_hits": int}
def reset_call_count() -> None
def model_info() -> dict             # {"model_id", "native_dim", "embed_dim", "pooling", "device"}

# daraarvec/anchors.py
ANCHOR_TEXTS: dict[str, str]         # id -> PRD §5.1 canonical description, verbatim
def build_anchors(force: bool = False) -> np.ndarray      # writes ANCHORS_PATH + ANCHORS_META_PATH, returns matrix
def load_anchor_matrix(path: str = ANCHORS_PATH) -> np.ndarray
    # (6, EMBED_DIM) float32 unit rows, row order == config.ANCHOR_IDS. Raises FileNotFoundError if not built.

# daraarvec/script_tag.py
SCRIPTS = ("Devanagari","Gujarati","Bengali","Gurmukhi","Oriya","Tamil","Telugu",
           "Kannada","Malayalam","Arabic","Ol_Chiki","Meetei_Mayek","Latin","Mixed","Unknown")
def script_profile(text: str) -> dict[str, float]   # fraction of letter chars per script (digits/punct/space ignored); {} if none
def tag_script(text: str) -> str                    # dominant script if ≥ 0.80 of letters, else "Mixed"; no letters → "Unknown"
def latin_variant(text: str) -> str                 # for Latin text: "Hinglish" if ≥2 hits from a fixed romanized-Hindi/Gujarati/Marathi
                                                     # stopword list (hai, mein, nahi, ka, ki, che, aahe, ...), else "English"; non-Latin → ""
```

### File formats
- `data/anchors.npy`: `np.save` of float32 array shape (6, 1024), rows in `ANCHOR_IDS` order.
- `data/anchors_meta.json`:
  ```json
  {"model_id": "...", "native_dim": 0, "embed_dim": 1024, "pooling": "...", "built_at": "ISO-8601",
   "anchors": [{"id": "F1", "category": "Cable Corrosion & Fracture", "type": "Failure",
                "description": "...", "phrases": ["...", "..."]}, ...],
   "anchor_cosine_matrix": [[...6x6...]]}
  ```
- `logs/param2_calls.jsonl`: one line per model batch `{"ts": ISO, "n_texts": int, "caller": "module:function", "cumulative": int}`.

## Inputs from other phases
None.

## Tests (`tests/test_p1_*.py`)
- Script tagging: Gujarati, Marathi/Hindi (Devanagari), Bengali, Tamil, Urdu (Arabic), English, Hinglish, mixed Devanagari+Latin, digits-only → expected tags.
- Embed contract with model mocked (shape, dtype, normalization, order, caching increments `cache_hits` not `model_texts`).
- Integration: real model — `embed_texts(["deewar mein crack", "wall has a fracture", "দেয়ালে ফাটল", "peeling paint"])`; print pairwise cosines (assert only that the three crack texts are mutually closer than any is to "peeling paint" — report, don't tune, if it fails).

## Non-goals
- No margin scoring, thresholds, clustering, stress/drift (P2/P3).
- No dataset authoring (P4). No evaluation/calibration (P5). No UI, no HTTP server.
- No translation, no language-ID model, no extra anchor phrasings beyond PRD §5.1 text.
- Do not create files owned by other phases or any `stubs/` file.
