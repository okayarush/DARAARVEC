# DaraarVec — Cross-Lingual Structural Decay & Collapse Radar

A read-only sidecar for a grievance portal. It reads citizen complaints in any Indian script, Hinglish or English, and scores each one against five engineering failure mechanisms. It groups retellings of the same observation across languages. It then turns the evidence into asset-level alerts, inspection briefs and a replayable audit log.

**BharatGen Param 2 Embedding is the only AI model in the product.** The system uses no LLM, no second embedding model, no reranker and no ML language detection, and it generates no text. Everything after the embedding is deterministic arithmetic:
- Unicode script ranges;
- cosine similarity;
- NumPy PCA;
- graph rules;
- least squares;
- static JSON templates.

> All citizen reports in this repository are **synthetic** (see [data/README_SYNTHETIC.md](data/README_SYNTHETIC.md)). The Morbi collapse of 30 Oct 2022 is real. The reports around it are a hand-authored reconstruction. Nothing here shows that the collapse could have been prevented.

---

## Run it

```bash
# Python 3.11+, from the repo root
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
(cd web && npm install && npm run build)          # builds web/dist

.venv/bin/uvicorn server.app:app --port 8000       # serves API + UI at http://localhost:8000
```

To work on the frontend, run `cd web && npm run dev` (it proxies `/api` to `:8000`).

At startup the server runs two batches through the full pipeline:
- the Morbi replay (`replay`);
- the sample portal export (`demo`).

Both batches use the vector cache in `data/cache`, so a fresh checkout makes **0 model calls** for the bundled data. The model loads in a background thread for live scoring. Set `DARAARVEC_WARM=0` to skip that.

### Embedding provider

| env | default | meaning |
|---|---|---|
| `PARAM2_PROVIDER` | `local` | `local` runs `bharatgenai/Param2-Embedding-1.4B` through transformers (MPS/CUDA/CPU); `api` uses the hosted endpoint |
| `PARAM2_API_URL` | – | hosted endpoint (POST `{"model","input":[...]}`; accepts `data[].embedding` or `embeddings`) |
| `PARAM2_API_KEY` | – | Bearer token, read from the environment only and never logged |

Settings can also live in a local `.env` file. It is git-ignored and readable only by its owner, and real environment variables override it. `PARAM2_API_MODEL` sets the hosted model name and defaults to `param2-embedding`.

**Hosted vs local, measured on 17 Dec 2026 over the 72 replay texts.**
- The hosted endpoint returns 2048-d unit vectors.
- After the same truncation to 1024 dimensions, the per-text cosine to the local model is ≥ 0.9999.
- The pairwise-similarity correlation is 1.000, and the largest difference in any pairwise similarity is 0.002.
- Calibrated thresholds therefore carry over unchanged. The replay's first RED (28 Oct 08:15), precision/recall and the demo triage are identical under both providers.

API calls retry 3 times with exponential backoff. Authentication and request errors (4xx) fail at once instead of retrying. Cache keys carry a provider prefix, so vectors from different providers are never mixed. **If you switch to `api`,** check that the vectors match the local ones. If they don't, recalibrate:

```bash
python -m daraarvec.anchors build --force && python -m daraarvec.lens fit --force   # anchors + lens in the new space
python -m daraarvec.evaluate --real                                  # re-derive λ, τ, cluster threshold
python -m daraarvec.intel.validate                                   # LCI / per-mode validation
```

### Tests
```bash
.venv/bin/python -m pytest -q -m "not integration"   # 118 tests, stubbed embeddings, never touch the network
.venv/bin/python -m pytest -q -m integration         # real model
```

---

## Every Param 2 call is counted

- `daraarvec/embed.py` is the only module that turns text into vectors. Each batch it embeds is appended to `logs/param2_calls.jsonl` with:
  - timestamp;
  - provider;
  - number of texts;
  - cache hits and misses;
  - latency.
- The top bar shows calls this session and calls in the log over its lifetime. Click it to open the log.
- Each batch reports `model_calls` and `cache_hits` separately.

---

## How it works

| step | method | where |
|---|---|---|
| Script | Unicode block ranges, not a model | `script_tag.py` |
| Language-neutral lens | `z = unit(x − μ_script)` removes the per-script offset in Param 2 space | `lens.py` |
| Contrastive margin | `M = max cos(z, F₁..₅) − λ·cos(z, N₀)`; structural if `M > τ` | `scoring.py` |
| Incidents | mode-gated single-link clustering at cos ≥ 0.62 | `cluster.py` |
| Collapse pressure | noisy-OR, β = 0.30, 24 h half-life, 96 h horizon, echo discount 1/√k; AMBER ≥ 0.35, RED ≥ 0.65 | `drift.py` |
| Causal streaming | every alert is computed only from reports received up to that moment | `pipeline.py` |

Calibrated on the calibration split only: λ = 0.95, τ = 0.25, cluster threshold = 0.62, θ_velocity = 0.04. The values are in [outputs/calibration.json](outputs/calibration.json). On the held-out test split, precision is 0.91 and recall is 0.79. See [outputs/ablation.md](outputs/ablation.md) and the **Precision & Recall** screen.

### Intelligence layers (`daraarvec/intel/`)

**Incident Genealogy** (`genealogy.py`)
- Edges are drawn only between reports with the same asset *and* the same mechanism. Sharing an asset is never enough.
- *Echo* edges link reports inside one incident cluster.
- A *convergent* edge links independent clusters. It requires Δt ≤ 72 h and has weight cos·e^(−Δt/48 h).
- Each edge stores its cosine and Δt.

**Language Convergence Index** (`convergence.py`)

`LCI = V · (0.5 + 0.5·D) · A · T`, where:
- `V = 1 − e^(−n_eff/3)`, with `n_eff = Σ √|cluster|`;
- `D` is the Gini–Simpson diversity of originating scripts;
- `A` is the mean cosine from cluster centroids to the mode anchor;
- `T = e^(−IQR(t)/24 h)`.

**Failure Fingerprint** (`fingerprint.py`)
- Each mode has its own direction, `unit(fᵢ − n₀)`, and its own pressure curve.
- The confidence band is a leave-one-cluster-out jackknife.
- Slope is reported only when the window holds 3 or more points.
- Evidence states: NO EVIDENCE / SINGLE OBSERVATION / THIN / CORROBORATED.
- This measures *how reports change*, not the physical deterioration of the structure.

**Near-Miss Radar** (`nearmiss.py`)
- Covers reports with τ − 0.12 ≤ M < τ.
- For each, it shows the exact gap, the nearest mechanism, the N₀ penalty, and the corroboration that would change the result.

**Coverage** (`coverage.py`)
- States: ELEVATED / LOW REPORTED RISK / OBSERVED – NO STRUCTURAL SIGNAL / INSUFFICIENT OBSERVATIONS.
- An asset is **never** labelled "safe". Silence is not safety.

**Inspection brief** (`inspection.py`, `data/inspection_checklists.json`)
- Static checklists per mechanism, ordered by pressure.
- Each item links to the ticket IDs that triggered it.
- Every brief ends with a footer saying that on-site verification by a qualified structural engineer is required.

**Black Box** (`blackbox.py`)
- An append-only JSONL log of:
  - ingest;
  - embed;
  - score;
  - decision;
  - cluster;
  - state;
  - alert transitions;
  - officer actions.
- `reconstruct(asset, t)` rebuilds the state from the log alone. A test checks it against a rerun of the pipeline on the same prefix.

**CSV ingest** (`ingest.py`)
- Accepts UTF-8 (with or without BOM) and UTF-16, and detects the delimiter.
- Each row gets a status: ok / repaired / duplicate / quarantined.
- Rows whose embedding failed stay as `pending_embed`.
- **No row is dropped silently.** Quarantined and unscored rows can be exported.

### Validation findings (from [outputs/lci_validation.md](outputs/lci_validation.md))

- **A spam vulnerability, found and fixed.**
  - With only the 1/√k echo discount, re-posting reports verbatim pulled the first RED forward from 28 Oct 08:15 to 26 Oct 20:01.
  - A report with cos ≥ 0.97 to an earlier report on the same asset now adds no evidence. With that rule the first RED goes back to 08:15.
  - Cross-lingual retellings sit well below 0.97, so they still count, as discounted echoes.
- **Per-mode vs global direction.** Mode accuracy is 0.87 for argmax per-mode stress against 0.85 for anchor cosine. The fingerprint uses per-mode pressure. The asset alert still uses the calibrated global pressure.
- **Linkage.**
  - Complete linkage scores better on the replay (pairwise F1 0.70 vs 0.34) but worse on the calibration data (0.24 vs 0.36).
  - Single linkage stays, so that the replay, which is test data, is never used for tuning.
  - Known cost: chaining merges F4 reports, giving 2 clusters where gold has 12 independent observations. That under-counts independence, which is the conservative direction.

---

## Morbi replay: what is and is not claimed

The replay screen labels every panel with one of four kinds of provenance:

| chip | meaning |
|---|---|
| **VERIFIED HISTORICAL** | public facts only: reopening on 26 Oct 2022, collapse on 30 Oct ~18:30 IST, the mechanisms named by the SIT |
| **SYNTHETIC** | the 72 citizen reports (hand-authored) |
| **RETROSPECTIVE EXPERIMENT** | DaraarVec run causally over those reports |
| **COUNTERFACTUAL** | the alert timeline and the what-if sliders |

- On this synthetic reconstruction, the first RED transition is at **28 Oct 08:15 IST, 58 h before the collapse**. It fires after 6 corroborating reports.
- The banner takes this value from the Black Box. It is not hard-coded.
- The PRD's hypothesis of "28 Oct 14:20" is shown as a hypothesis, next to the measured value.
- The what-if simulator recomputes the alert time, precision and recall when τ, λ or the cluster threshold changes.

---

## Product walkthrough

COLLECT → CONNECT → ANALYSE → ANTICIPATE → ACT → PROOF, on the left rail:

1. **Command Centre**:
   - KPIs;
   - a schematic Morbi site plan, where each beacon's pulse period is 1 / pressure;
   - a coverage-aware asset register.
2. **Batch Triage**: upload a CSV, validate, embed, then a sorting animation. You get the structural / near-miss / routine / unscored queues, plus escalation (written to the Black Box) and CSV exports.
3. **Signal Lab**: score any sentence live and see where it lands in the lens PCA.
4. **Incident Genealogy**: a time × mechanism graph with a scrubber and edge provenance.
5. **Fingerprint & Drift**: per-mode radar with a jackknife band, plus the seismic ribbon.
6. **Near-Miss Radar**: a draggable τ ring and the review queue.
7. **Morbi Forensic Replay**: a symbolic evidence bridge, conventional queue vs DaraarVec, and the what-if.
8. **Inspection Brief**: printable as a one-page PDF.
9. **Black Box**: scrub to any instant to see the reconstructed state and evidence chain.
10. **Precision & Recall**: confusion zone, threshold curve, per-language and per-tier breakdown, named failures.

### Design notes
- "Concrete & Signal":
  - concrete `#EDE7DF`, void `#0D0C0B`, alert `#FF4B00`, signal `#E6D14A`;
  - type: Anton display, Archivo body, JetBrains Mono for data, Noto for Indic scripts;
  - every animation encodes data.
- `prefers-reduced-motion` is honoured.
- **No map of India is drawn.** A hand-traced national outline could misstate official boundaries, so the Command Centre uses a schematic, not-to-scale site plan of the Morbi assets. A licensed Survey of India base layer can be added for deployment.

---

## Known limitations

- **All evaluation data is synthetic.** n = 105 in the test split is small, and confidence intervals are wide.
- Recall on adversarial near-misses is 54%. Marathi recall is 50% (n = 15). Both are listed under *named failures* on the Precision & Recall screen.
- Single-link clustering under-counts independent F4 observations (see above).
- The pressure model measures **changes in what people report**. It does not measure structural capacity, and it cannot see an asset that nobody reports on. That is why it has coverage states and never says "safe".
- The asset alert uses the global stress direction. Per-mode pressure is used for explanation only.
- If the hosted Param 2 API returns vectors that differ from the local model's, recalibrate (see above). Do not reuse thresholds across providers.
