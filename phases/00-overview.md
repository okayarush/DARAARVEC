# DaraarVec — Build Overview (read by every phase session)

## System summary
DaraarVec scores vernacular citizen grievance text against six English engineering anchors (F1–F5 failure modes, N0 routine noise) using only `bharatgenai/Param2-Embedding-1.4B` (local, transformers, `trust_remote_code=True`, no instruction prefix, L2-normalized so cosine = dot, truncated to 1024-d). Each report gets a Contrastive Margin score (max failure cosine − λ·N0 cosine) → Routine vs Structural Risk + failure mode; flagged reports for one asset are deduplicated across languages (cosine > 0.78); each report is projected onto a Collapse Direction to get Structural Stress s(t), whose rolling slope (Drift Velocity) drives GREEN/AMBER/RED alerts. A synthetic Morbi dataset drives the replay, the batch-triage demo and a labeled validation set used for honest precision/recall reporting. **No LLM, no generated text, no other ML model anywhere** (script detection = Unicode ranges; projection = numpy PCA).

## Phases and dependencies

| Phase | File | Starts | Hard inputs (stub until ready) |
|---|---|---|---|
| 1 Embedding + anchors + script tagging | `phase1-embedding-anchors.md` | **Immediately** | none |
| 2 Margin scoring + Collapse Axis / Drift Velocity | `phase2-scoring-drift.md` | **Immediately (stub P1)** | P1 `embed_texts`, `load_anchor_matrix` |
| 3 Cross-lingual clustering / dedup | `phase3-clustering.md` | **Immediately (stub P1, P2, P4)** | P1 `embed_texts`, `tag_script`; P2 `classify`; P4 sample CSV |
| 4 Synthetic Morbi dataset + sample CSV | `phase4-synthetic-dataset.md` | **Immediately** | none (P1 `tag_script` optional, for self-check only) |
| 5 Precision/recall evaluation harness | `phase5-evaluation.md` | **Immediately (stub P1, P2, P3, P4)** | P1, P2, P3 functions; P4 `validation_labeled.csv` |

```
P1 ──► P2 ──► P3 ──► P5
 │      └───────────► P5
 ├────────────► P3
 └────────────────► P5
P4 ──► P3 (sample CSV for tests)
P4 ──► P5 (labeled validation set)
```
All five can start in parallel. Real-model results only exist once P1 + P4 land; P2/P3/P5 then rerun with `DARAARVEC_USE_STUBS=0`.

**Not in this decomposition (future Phase 6):** `daraarvec/pipeline.py` (batch triage / replay assembly emitting `EnrichedOutput`), UI Modules 1–6, README API-call documentation. Phases 1–5 only expose the contracts it will import.

## Repo layout & file ownership (sessions share one working dir, no git — never write outside your rows)

| Path | Owner |
|---|---|
| `daraarvec/__init__.py`, `daraarvec/stubs/__init__.py` (empty) | any — create if absent, never edit |
| `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt` | any — create **verbatim** from below if absent, never edit (P1 may append model deps to requirements.txt) |
| `daraarvec/embed.py`, `daraarvec/anchors.py`, `daraarvec/script_tag.py`, `data/anchors.npy`, `data/anchors_meta.json`, `data/cache/`, `logs/param2_calls.jsonl` | P1 |
| `daraarvec/scoring.py`, `daraarvec/drift.py` | P2 |
| `daraarvec/cluster.py` | P3 |
| `daraarvec/synth/`, `data/morbi_replay.jsonl`, `data/aaple_sarkar_morbi_export.csv`, `data/aaple_sarkar_morbi_export.labels.csv`, `data/validation_labeled.csv`, `data/presets.json` | P4 |
| `daraarvec/evaluate.py`, `daraarvec/projection.py`, `outputs/` | P5 |
| `daraarvec/stubs/p{N}_*.py` | consumer phase N only |
| `tests/test_p{N}_*.py` | phase N only |

## Stub convention (identical in every phase)
- A consumer phase N writes its own fakes in `daraarvec/stubs/p{N}_<producer>.py`, every file/function headed `# STUB — replace with <real module> (Phase K)`.
- Import pattern:
  ```python
  import os
  if os.environ.get("DARAARVEC_USE_STUBS") == "1":
      from daraarvec.stubs.p3_phase1 import embed_texts
  else:
      try:
          from daraarvec.embed import embed_texts
      except ImportError:  # STUB: Phase 1 not built yet
          from daraarvec.stubs.p3_phase1 import embed_texts
  ```
- Unit tests set `DARAARVEC_USE_STUBS=1` (monkeypatch) so they never load the 1.4B model. Real-model tests are marked `@pytest.mark.integration`.
- Fake embedder rule (all phases): sha256(text) → seeded `np.random.default_rng` → standard normal (EMBED_DIM,) → L2-normalize, float32. Fake anchors = fake-embed of `"__anchor_" + id`.

## Shared constants — `daraarvec/config.py` (create verbatim)
```python
# Shared constants. Contract file — do not edit; change via phases/00-overview.md only.
MODEL_ID = "bharatgenai/Param2-Embedding-1.4B"
EMBED_DIM = 1024                      # truncated (Matryoshka) + re-normalized
ANCHOR_IDS = ("F1", "F2", "F3", "F4", "F5", "N0")   # row order of anchors.npy
FAILURE_IDS = ANCHOR_IDS[:5]
NOISE_ID = "N0"
ANCHORS_PATH = "data/anchors.npy"
ANCHORS_META_PATH = "data/anchors_meta.json"
CLASS_STRUCTURAL = "Structural Risk"
CLASS_ROUTINE = "Routine / Safe"
LAMBDA_DEFAULT = 0.90                 # PRD 5.2: λ ∈ [0.85, 1.0]
LAMBDA_GRID = (0.85, 0.90, 0.95, 1.00)
TAU_MARGIN_DEFAULT = 0.25
TAU_CANDIDATES = (0.15, 0.25, 0.35)   # PRD Module 5
CLUSTER_COS_THRESHOLD = 0.78          # PRD 5.2 step 4
STRESS_AMBER = 0.35                   # PRD 5.2 step 5
STRESS_RED = 0.65
THETA_VELOCITY_DEFAULT = 0.01         # stress units per hour; calibrated by Phase 5
DRIFT_WINDOW_HOURS = 24
MIN_MODES_FOR_VELOCITY_RED = 2
CALIBRATION_PATH = "outputs/calibration.json"   # written by Phase 5, optional override of defaults
```

## Shared schemas — `daraarvec/schemas.py` (create verbatim)
```python
from typing import Literal, Optional, TypedDict

AlertLevel = Literal["GREEN", "AMBER", "RED"]
Classification = Literal["Structural Risk", "Routine / Safe"]

class GrievanceRecord(TypedDict):          # PRD 7.1 — exact CSV columns, this order
    token_id: str            # ^[A-Z]{2}-\d{4}-\d{5}$
    timestamp: str           # ISO-8601 with offset, e.g. 2022-10-28T14:20:00+05:30
    asset_id: str            # e.g. MORBI_JHULTO_PUL
    ward_or_location: str
    raw_text: str            # UTF-8, original script, never translated
    declared_department: str

class ClassificationOutput(TypedDict):     # PRD 7.2 — exact keys
    token_id: str
    classification: Classification
    failure_mode: Optional[str]   # "F1".."F5"; None when Routine
    margin_score: float
    cluster_id: Optional[str]     # f"{asset_id}_CLUSTER_{n:02d}"; None when Routine/unclustered
    structural_stress_s_t: float
    alert_level: AlertLevel       # Routine reports are always GREEN

class EnrichedOutput(ClassificationOutput):  # Phase 6 emits; extra keys only here
    asset_id: str
    timestamp: str
    raw_text: str
    script: str
    drift_velocity: float
    active_failure_modes: list[str]

class LabeledRecord(GrievanceRecord):       # Phase 4 → Phase 5 (validation_labeled.csv columns, after the 6 above)
    gold_label: Classification
    gold_failure_mode: str        # "F1".."F5" or "N0"
    language: str                 # gu, hi, mr, bn, ta, te, kn, ml, pa, or, ur, en, hinglish, ...
    tier: Literal["clear_failure", "clear_noise", "adversarial_near_miss", "emotional_nonstructural"]
    duplicate_group: str          # same physical observation across languages share an id; "" if unique
    split: Literal["calib", "test"]
```

## PRD §7 verbatim
7.1 Grievance Record Schema (CSV / JSON)
```json
{
  "token_id": "MH-2022-88412",
  "timestamp": "2022-10-28T14:20:00+05:30",
  "asset_id": "MORBI_JHULTO_PUL",
  "ward_or_location": "Machchhu Riverfront, Morbi",
  "raw_text": "पुलाचे जॉईंट्स वेल्डिंग केलेल्या जागी हलत आहेत आणि विचित्र आवाज येतोय",
  "declared_department": "Municipal Maintenance"
}
```
7.2 Classification Output Schema
```json
{
  "token_id": "MH-2022-88412",
  "classification": "Structural Risk",
  "failure_mode": "F2",
  "margin_score": 0.41,
  "cluster_id": "MORBI_JHULTO_PUL_CLUSTER_07",
  "structural_stress_s_t": 0.58,
  "alert_level": "AMBER"
}
```

## `requirements.txt` (create verbatim)
```
numpy>=1.26
pandas>=2.1
torch>=2.2
transformers>=4.44
pytest>=8
```

## Cross-phase decisions (binding)
- Python ≥3.11. Only numpy/pandas/torch/transformers (+ model-required tokenizer deps). No sklearn/umap/langdetect/fasttext.
- Structural Stress is reported **calibrated**: `s = (x·d − n0·d) / (f̄·d − n0·d)` so N0 → 0 and mean failure anchor → 1; raw projection also exposed. Rationale: PRD thresholds 0.35/0.65 are meaningless on raw dot products.
- If real margin distributions do not straddle τ ∈ {0.15, 0.25, 0.35}, Phase 5 reports that plainly; nobody rescales margins silently.
- Counterfactual banner timestamp (PRD Module 1) must be **computed** from the first RED in the replay, never hard-coded.
- All synthetic data carries `is_synthetic` disclosure (file header comment / README in `data/`) — it is a demo reconstruction, not real portal records.

## v2 (2026-12-16) — binding for Phase 6 and any rework
Real-model evaluation found Param2 space highly anisotropic: anchor–anchor cosine 0.73–0.92, same-asset non-duplicates at ~0.70, test margins p95 0.25 (PRD τ 0.25/0.35 → recall 0.11/0.00), dedup F1 0.11 at 0.78, and a single report turning the replay RED 94 h early. Fixes (numbers: `outputs/ablation.md`):

1. **Language-Neutral Lens** — `daraarvec/lens.py`. `z = unit(x − μ_script)`, μ fitted label-free on calib-split + export texts + anchor phrases (`python -m daraarvec.lens fit`). Anchors rebuilt in lens space (`data/anchors_lens.npy`). Every consumer must score/cluster **lens** vectors: `load_lens().transform(embed_texts(texts), texts)` + `anchors_from_matrix(load_lens_anchor_matrix())`.
2. **Mode-gated incident clusters** — `cluster_reports(..., failure_modes=[...])` links only same-mode reports. Threshold calibrated on calib split (`calibration.json.cluster_threshold`, currently 0.62; PRD 0.78 kept only as a comparison row).
3. **Corroborated Collapse Pressure** — `drift.collapse_pressure`; `asset_timeline(..., cluster_ids=..., stress_model="pressure")` (default). Noisy-OR of structural reports, β = 0.30 (no single report reaches AMBER), 24 h half-life, echo discount 1/√(cluster size). Velocity may escalate to RED only from AMBER and only on ≥3 structural points. `TimelinePoint` gains `report_stress`, `asset_alert_level` (chart colour). `stress_model="report"` reproduces PRD v1.
4. **Phase 6 reads `outputs/calibration.json`** (`lambda, tau, theta_velocity, cluster_threshold, space, stress_model, mode_gated_clusters`) — never hard-codes thresholds. Counterfactual banner = `first_alert(timeline, "RED")` on the v2 timeline.
5. `python -m daraarvec.evaluate --real` runs v1 raw baseline (`outputs/raw_baseline/`) and v2 lens (`outputs/`) on identical data/splits and writes `outputs/ablation.md`.

## Phase 6 — Advanced Signals (2026-12-16) — `daraarvec/signals/`
Pure vector arithmetic on Param2 embeddings; no new model, no training. Run `python -m daraarvec.signals.demo` → `outputs/phase6/` (JSON contracts + `signals_demo.html` static render).

| Module | Function(s) | Couples to |
|---|---|---|
| `jerk.py` | `drift_jerk(hours, s)` → (ds/dt, d²s/dt²) via rolling quadratic LS; `apply_jerk(timeline, structural=)` → `JerkPoint`s; AMBER→RED when d²s/dt² > `JERK_THETA`, rising, ds/dt > 0, ≥3 structural reports in window; `jerk_shading` | Phase 2 timeline (input only) |
| `confidence.py` | `neighborhood_confidence(S, labels)`: k-NN (k=7) weighted label entropy; `confidence_score = agree·(1 − ½·H_norm)`; `confidence_badge` HIGH/CONTESTED/LOW | `cluster.pairwise_similarity` — same S passed to `cluster_reports(S=)` |
| `recurrence.py` | `recurrence_days(...)` per (asset, mode): flagged days ∪ near-miss days inside the flagged span; `annotate_recurrence(clusters)`; `recurrence_severity` (≥2 days → AMBER, ≥3 → +1 level, never GREEN→RED) | extends `cluster.Cluster` (`recurrence_count`, `recurrence_days`) |
| `evidential.py` | `nudge`, `clamp_drift` (≤20° from PRD anchor), `AnchorStore.update` (η/(1+0.5n) decay, jsonl + npz before/after/delta log), `review_alert(...)` single action, `serve()` POST /review, `demo_loop()` | active anchors file (demo writes a working copy) |
| `shadow.py` | `pressure_curve` (hourly Collapse Pressure), `dtw_mean_abs` (±12 h band), `shadow_similarity` = √(corr⁺ · exp(−DTW/0.10)), `running_shadow_index`, `first_shadow_flag` (≥48 h history, held 6 h) | streams from `synth/shadow_streams.py` (reuses Phase 4 authored rows) |

Schema 7.2 (`schemas.ClassificationOutput`) adds `jerk`, `confidence_score`, `recurrence_count`.
