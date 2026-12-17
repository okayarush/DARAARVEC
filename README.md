<p align="center">
  <img src="extra/assets/banner.svg" alt="DaraarVec — Cross-Lingual Structural Decay & Collapse Radar" width="100%" />
</p>

<h1 align="center">DARAARVEC</h1>

<p align="center">
  <strong>Cross-Lingual Structural Decay &amp; Collapse Radar</strong><br/>
  <em>THE COMPLAINT WAS FILED. THE WARNING WAS NEVER CONNECTED.</em>
</p>

<p align="center">
  An infrastructure intelligence layer that connects multilingual citizen grievances across existing government reporting systems to identify related structural failure patterns.
</p>

<p align="center">
  <strong>BharatGen Embeddathon 2026</strong> · <strong>Techfest 2026–27</strong> · <strong>IIT Bombay</strong>
</p>

<p align="center">
  <strong>Demo Video:</strong> <a href="https://youtu.be/5y3ZPF2Ymcg">https://youtu.be/5y3ZPF2Ymcg</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Model-BharatGen%20Param%202%201.4B-FF4B00?style=flat-square" alt="BharatGen Param 2 1.4B" />
  <img src="https://img.shields.io/badge/LLMs%20Used-0-0D0C0B?style=flat-square" alt="0 LLMs Used" />
  <img src="https://img.shields.io/badge/Python-3.11%2B-1A1816?style=flat-square" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Backend-FastAPI-1A1816?style=flat-square" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Frontend-React%2019%20%2B%20D3-1A1816?style=flat-square" alt="React 19 + D3" />
</p>

---

## The Problem

Citizens already report infrastructure hazards through national and state grievance portals (CPGRAMS, SWAGAT, Aaple Sarkar, CM helplines). Yet those observations arrive across **languages, scripts, departments, locations, and days**.

One citizen reports rusted cable runoff in Gujarati under *Tourism*; another reports deck bounce in Hinglish under *Municipal Services*; a third reports loose suspender bolts in Marathi under *PWD*. Each complaint is treated as an isolated administrative ticket, so converging warnings of a single structural failure are never connected.

<p align="center">
  <img src="extra/assets/problem_flow.svg" alt="Citizen reports to missing intelligence layer vs DaraarVec sidecar" width="100%" />
</p>

**Example — Same Physical Hazard (`F1` Cable Corrosion) Across Scripts:**

| Script / Language | Citizen Observation | Routed Portal Queue |
|---|---|---|
| Gujarati (`gu`) | *"પુલના મુખ્ય દોરડા પર કાટ લાગી ગયો છે, થોડા તાર તૂટી ગયા છે"* | Municipal / Heritage |
| Hindi (`hi`) | *"पुल की मोटी रस्सी पर जंग लगी है, कुछ तार टूटकर बाहर निकल आए हैं"* | Public Works |
| Hinglish (`hinglish`) | *"cable ko chhua to haath pe laal-bhura rang lag gaya, naya paint tha phir bhi"* | Painting / Maintenance |
| Tamil (`ta`) | *"பாலத்தின் கம்பியில் துரு பிடித்து சில கம்பிகள் அறுந்துள்ளன"* | General Grievance |

Without cross-lingual semantic alignment, these four tickets sit in separate queues and never trigger an asset-level structural review.

---

## The Solution

DaraarVec operates as a **read-only intelligence sidecar** over existing grievance exports and live portal streams:

1. **Cross-Lingual Semantic Alignment (BharatGen Param 2 Embedding):** Embeds every complaint—across Indic scripts, Hinglish, and English—into a shared 1024-dimensional unit vector space (`bharatgenai/Param2-Embedding-1.4B`).
2. **Language-Neutral Lens:** Removes per-script offsets and embedding anisotropy (`z = unit(x − μ_script)`) fitted unsupervised on unlabeled background text (`src/daraarvec/lens.py`).
3. **v3 Contrastive Failure Matching:** Scores each report against five engineering failure modes (`F1` Cable Corrosion, `F2` Joint & Suspender Fatigue, `F3` Excessive Dead Load, `F4` Overloading & Resonance, `F5` Foundation & Pier Scour) versus routine/cosmetic sub-types (`N0`), combining citizen-voice symptom prototypes and a 7-nearest-neighbour vote from the calibration split (`src/daraarvec/scoring.py`, `src/daraarvec/anchor_bank.py`).
4. **Evidence Clustering & Verbatim Spam Collapse:** Groups cross-lingual retellings of the same observation via mode-gated single-linkage clustering (`cos ≥ 0.60`), while collapsing copy-paste spam (`cos ≥ 0.97`) so repeated identical posts add zero artificial evidence (`src/daraarvec/cluster.py`, `src/daraarvec/pipeline.py`).
5. **Causal Temporal Analysis & Auditability:** Computes asset-level **Collapse Pressure** (noisy-OR with 24 h half-life, 96 h horizon, and `1/√k` echo discount), **Drift Velocity**, **Language Convergence Index (LCI)**, **Failure Fingerprints**, **Near-Miss Radar**, **Static Inspection Briefs**, and a **Black Box** append-only JSONL log (`src/daraarvec/intel/`).

---

## How It Works

<p align="center">
  <img src="extra/assets/architecture.svg" alt="DaraarVec Implemented v3 Pipeline Architecture" width="100%" />
</p>

| Stage | Method / Formula | Code Location |
|---|---|---|
| **1. CSV Ingest** | UTF-8 / UTF-16 detection, delimiter repair, quarantine (`ok` / `repaired` / `duplicate` / `quarantined`; no silent drops) | [`src/daraarvec/intel/ingest.py`](src/daraarvec/intel/ingest.py) |
| **2. Script Tagging** | Deterministic Unicode block ranges (12 Indic scripts + Latin English/Hinglish stopword rule; 0 ML) | [`src/daraarvec/script_tag.py`](src/daraarvec/script_tag.py) |
| **3. Embedding** | `bharatgenai/Param2-Embedding-1.4B` (2048-d truncated to 1024-d, L2-normalized), SHA-256 disk cache + JSONL call log | [`src/daraarvec/embed.py`](src/daraarvec/embed.py) |
| **4. Language-Neutral Lens** | `z = unit(x − μ_script)` with `shrink = 8.0`, fitted unsupervised on unlabeled background corpus | [`src/daraarvec/lens.py`](src/daraarvec/lens.py) |
| **5. v3 Contrastive Margin** | `M(z) = max_i topk_3(P_i) − 0.9·max_j cos(z, R_j) + 0.1·knn_vote_7(z)`; `Structural Risk` iff `M > 0.00` | [`src/daraarvec/scoring.py`](src/daraarvec/scoring.py) |
| **6. Incident Clustering** | Mode-gated single-linkage clustering (`cos ≥ 0.60`, `Δt ≤ 72 h`) + verbatim collapse (`cos ≥ 0.97`) | [`src/daraarvec/cluster.py`](src/daraarvec/cluster.py) |
| **7. Collapse Pressure & Drift** | Causal noisy-OR (`β = 0.30`, `t½ = 24 h`, `1/√k` echo discount); `AMBER ≥ 0.35`, `RED ≥ 0.65` or multi-mode velocity | [`src/daraarvec/drift.py`](src/daraarvec/drift.py), [`src/daraarvec/pipeline.py`](src/daraarvec/pipeline.py) |
| **8. Intelligence & Audit** | Genealogy, `LCI = V·(0.5+0.5D)·A·T`, jackknife Fingerprint, Near-Miss Radar, static Inspection Briefs, Black Box replay | [`src/daraarvec/intel/`](src/daraarvec/intel/) |

---

## Model Transparency

**BharatGen Param 2 Embedding (`bharatgenai/Param2-Embedding-1.4B`) is the sole AI model in DaraarVec.**  
A full audit of `src/daraarvec/` and `src/server/` confirms: **0 LLM calls, 0 secondary embedding models, 0 rerankers, 0 ML language detectors, and 0 runtime text generation.** Every step after `src/daraarvec/embed.py` is deterministic NumPy/Python arithmetic and static JSON templates.

### Every Model Call in the Application

| Model | Purpose | Input | Output | API / Code Location |
|---|---|---|---|---|
| `bharatgenai/Param2-Embedding-1.4B` | Embed live single-complaint queries (`POST /api/score`) | `list[str]` (1 citizen text) | `(1, 1024)` float32 unit vector | [`src/server/app.py`](src/server/app.py#L246) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |
| `bharatgenai/Param2-Embedding-1.4B` | Embed batch CSV / replay / upload records | `list[str]` (chunk size 16) | `(n, 1024)` float32 unit vectors | [`src/daraarvec/pipeline.py`](src/daraarvec/pipeline.py#L79) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |
| `bharatgenai/Param2-Embedding-1.4B` | Offline: build PRD failure anchors (`F1`–`F5`, `N0`) | Anchor descriptions + phrases | `src/data/anchors.npy` | [`src/daraarvec/anchors.py`](src/daraarvec/anchors.py#L58) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |
| `bharatgenai/Param2-Embedding-1.4B` | Offline: fit unsupervised Language-Neutral Lens | Unlabeled `calib` + `export` texts + anchors | `src/data/lens.npz`, `src/data/anchors_lens.npy` | [`src/daraarvec/lens.py`](src/daraarvec/lens.py#L125) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |
| `bharatgenai/Param2-Embedding-1.4B` | Offline: build v3 citizen-voice bank & `calib` 7-NN index | `SYMPTOMS`, `ROUTINE`, `calib` texts | `src/data/anchor_bank_lens.npz` | [`src/daraarvec/anchor_bank.py`](src/daraarvec/anchor_bank.py#L129) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |
| `bharatgenai/Param2-Embedding-1.4B` | Evaluation script (`python -m daraarvec.evaluate`) | Validation + export + replay texts | `evaluation/outputs/eval_report.json` | [`src/daraarvec/evaluate.py`](src/daraarvec/evaluate.py#L103) → [`src/daraarvec/embed.py`](src/daraarvec/embed.py#L194) |

Every call is logged to `src/logs/param2_calls.jsonl` (timestamp, provider, text count, caller) and surfaced live in the UI top bar (`GET /api/meta`, `GET /api/calls`). Bundled datasets (`morbi_replay.jsonl`, `aaple_sarkar_morbi_export.csv`, `validation_labeled.csv`) are pre-cached in `src/data/cache/`, so startup makes **0 model calls**.

### External APIs & Services Disclosure

- **Optional Hosted Param 2 HTTP API (`PARAM2_PROVIDER=api`):** `src/daraarvec/embed.py` posts `{"model", "input"}` via `httpx` with `Authorization: Bearer $PARAM2_API_KEY` (3 retries with exponential backoff; 4xx fails immediately).
- **Local Model Weights (`PARAM2_PROVIDER=local`, default):** Downloads `bharatgenai/Param2-Embedding-1.4B` via `transformers` (`AutoModel` / `AutoTokenizer` with `trust_remote_code=True`) on first uncached live call.
- **No Other Runtime External APIs:** The backend makes zero calls to OpenAI, Anthropic, ElevenLabs, Google, or external translation/geocoding services. The Implementation Guide page (`src/web/src/data/states.ts`) contains static reference hyperlinks to official Indian state grievance portals.

---

## Product Screenshots

All screenshots below are captured directly from the running DaraarVec application.

| Signal Lab (Live Cross-Lingual Scoring + 2D PCA) | Incident Genealogy (Cross-Lingual Echo & Convergence Graph) |
|---|---|
| ![Signal Lab](extra/assets/screenshots/signal_lab.jpg) | ![Incident Genealogy](extra/assets/screenshots/incident_genealogy.jpg) |
| *Scores any live complaint in any Indic script, Hinglish, or English against `F1`–`F5` and `N0`, projecting it onto the 2D PCA map alongside nearest calibration examples.* | *Links same-asset, same-mode reports across scripts: solid orange arcs show independent cross-lingual convergence (`Δt ≤ 72 h`); dashed arcs show discounted echoes.* |

| Failure Fingerprint & Collapse Drift | Morbi Forensic Replay (Synthetic Reconstruction) |
|---|---|
| ![Failure Fingerprint](extra/assets/screenshots/failure_fingerprint.jpg) | ![Morbi Replay](extra/assets/screenshots/morbi_replay.jpg) |
| *Per-mode pressure radar with leave-one-cluster-out jackknife bands, evidence status (`CORROBORATED` / `THIN` / `SINGLE OBSERVATION`), and hourly Collapse Drift ribbon.* | *Causal hour-by-hour replay over 72 synthetic reports reconstructed around the 30 Oct 2022 Morbi collapse mechanisms, with explicit provenance tags (`VERIFIED HISTORICAL`, `SYNTHETIC`, `RETROSPECTIVE EXPERIMENT`, `COUNTERFACTUAL`).* |

| Precision & Recall Audit | Printable Site Inspection Brief |
|---|---|
| ![Precision & Recall](extra/assets/screenshots/precision_recall.jpg) | ![Inspection Brief](extra/assets/screenshots/inspection_brief.jpg) |
| *Live Confusion Zone, threshold sweep, per-language/per-tier breakdowns, and named false positives/negatives from `evaluation/outputs/eval_report.json`.* | *Mechanism-ordered checklist linked to triggering ticket IDs, ending with the mandatory on-site structural engineer verification notice.* |

---

## Setup and Execution

### Prerequisites

- **Python:** 3.11+
- **Node.js:** 18+ (for building or developing the React frontend)
- **Package manager:** `uv` (recommended) or `pip`

### Repository Layout

```
README.md            this file
.env.example         variable names only (copy to .env)
requirements.txt     Python dependencies (requirements-local.txt adds torch/transformers/pytest)
api/index.py         Vercel entrypoint only; imports the app from src/
src/
  daraarvec/         core pipeline (embedding, lens, scoring, clustering, drift, intel)
  server/            FastAPI app
  web/               React + Vite front end
  data/              bundled synthetic datasets, anchors, lens, embedding cache
  scripts/  tests/   utilities and the pytest suite
evaluation/          test queries, product outputs, results; outputs/ holds raw eval reports
extra/               slides, demo video, screenshots, video source, submission docs, PRD
```

### 1. Installation

```bash
# Clone and enter the repository
cd DARAARVEC

# Python environment
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt

# Build the frontend static bundle (served by FastAPI at src/web/dist)
(cd web && npm install && npm run build)
```

### 2. Environment Variables & API Key Configuration

Copy `.env.example` to `.env` if you want to configure the hosted Param 2 API or skip background local model warm-up (real environment variables always override `.env`; never commit `.env`):

```bash
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `PARAM2_PROVIDER` | `local` | `local` loads `bharatgenai/Param2-Embedding-1.4B` via `transformers` (MPS/CUDA/CPU); `api` uses the hosted endpoint |
| `PARAM2_API_URL` | `—` | Hosted Param 2 endpoint URL (required when `PARAM2_PROVIDER=api`) |
| `PARAM2_API_KEY` | `—` | Bearer token for hosted API (read from env only, never logged or cached) |
| `PARAM2_API_MODEL` | `param2-embedding` | Model identifier sent in the JSON payload to the hosted endpoint |
| `DARAARVEC_WARM` | `1` | Set to `0` to skip background local model warm-up on server startup |

### 3. Run the Backend & Frontend

```bash
# Start FastAPI backend (serves API + built UI from src/web/dist)
# All Python commands run from src/. Use DARAARVEC_WARM=0 if running offline/with cached data only
cd src && ../.venv/bin/uvicorn server.app:app --port 8000
```

For frontend development with hot reload (proxies `/api` to `:8000`):

```bash
cd web && npm run dev
```

### 4. Access the Application & Run a Sample Query

- **Web UI:** Open `http://localhost:8000`
- **Sample Live Query (API):**

```bash
curl -s -X POST http://localhost:8000/api/score \
  -H "Content-Type: application/json" \
  -d '{"text": "પુલના મુખ્ય દોરડા પર કાટ લાગી ગયો છે, થોડા તાર તૂટી ગયા છે"}' | python3 -m json.tool
```

### 5. Run Tests

```bash
# 123 unit & integration tests with stubbed embeddings (0 network/model calls)
cd src
../.venv/bin/python -m pytest -q -m "not integration"

# Real Param 2 model integration tests (requires local model or API key)
../.venv/bin/python -m pytest -q -m integration
```

---

## Languages Tested

We strictly separate **model capability**, **script handling**, and **verified evaluation evidence**:

1. **Supported by Param 2 Embedding:** BharatGen Param 2 supports India's **22 scheduled languages + English**.
2. **Handled by DaraarVec Script Tagger (`src/daraarvec/script_tag.py`):** 12 Unicode script blocks (`Devanagari`, `Gujarati`, `Bengali`, `Gurmukhi`, `Oriya`, `Tamil`, `Telugu`, `Kannada`, `Malayalam`, `Arabic`, `Ol_Chiki`, `Meetei_Mayek`) plus `Latin` split into `English` / `Hinglish` via deterministic stopword rules.
3. **Actually Tested & Evaluated in DaraarVec:** **13 languages** across our synthetic datasets (`validation_labeled.csv`, `aaple_sarkar_morbi_export.csv`, `morbi_replay.jsonl`).

| Language | Code / Script | Test Evidence (`n` across `test` / `export` / `replay`) | Evaluation Status |
|---|---|---|---|
| Gujarati | `gu` / Gujarati | `test`: 25, `export`: 18, `replay`: 19 | **Evaluated** (Test Acc 96.0%, Recall 100%, `n=25`) |
| Hindi | `hi` / Devanagari | `test`: 23, `export`: 13, `replay`: 14 | **Evaluated** (Test Acc 82.6%, Recall 100%, `n=23`) |
| English | `en` / Latin | `test`: 17, `export`: 15, `replay`: 13 | **Evaluated** (Test Acc 94.1%, Recall 100%, `n=17`) |
| Hinglish | `hinglish` / Latin | `test`: 15, `export`: 11, `replay`: 11 | **Evaluated** (Test Acc 80.0%, Recall 100%, `n=15`) |
| Marathi | `mr` / Devanagari | `test`: 15, `export`: 11, `replay`: 10 | **Evaluated** (Test Acc 93.3%, Recall 100%, `n=15`) |
| Tamil | `ta` / Tamil | `test`: 3, `export`: 2, `replay`: 1 | **Evaluated (small `n`)** (Test Acc 66.7%, `n=3`; Export 100%, `n=2`) |
| Bengali | `bn` / Bengali | `test`: 2, `export`: 3, `replay`: 1 | **Evaluated (small `n`)** (Test Acc 100%, `n=2`; Export 100%, `n=3`) |
| Punjabi | `pa` / Gurmukhi | `test`: 1, `export`: 2, `replay`: 1 | **Evaluated (small `n`)** (Test `n=1` FP; Export 100%, `n=2`) |
| Telugu | `te` / Telugu | `test`: 1, `export`: 2, `replay`: 0 | **Evaluated (small `n`)** (Test Acc 100%, `n=1`; Export 100%, `n=2`) |
| Odia | `or` / Oriya | `test`: 2, `export`: 0, `replay`: 0 | **Evaluated (small `n`)** (Test Acc 50.0%, `n=2`) |
| Malayalam | `ml` / Malayalam | `test`: 1, `export`: 0, `replay`: 0 | **Evaluated (small `n`)** (Test Acc 100%, `n=1`) |
| Urdu | `ur` / Arabic | `calib`: 4, `export`: 2, `replay`: 2 | **Evaluated on `export` (`n=2`, 100%)**; not in `validation_test` |
| Kannada | `kn` / Kannada | `calib`: 2, `export`: 1, `replay`: 0 | **Evaluated on `export` (`n=1`, 100%)**; not in `validation_test` |

**Not Yet Tested (11 Scheduled Indian Languages):** Assamese (`as`), Bodo (`brx`), Dogri (`doi`), Konkani (`kok`), Kashmiri (`ks`), Maithili (`mai`), Manipuri (`mni`), Nepali (`ne`), Sanskrit (`sa`), Santali (`sat`), and Sindhi (`sd`) have **0** test cases in the repository.

---

## Evaluation and Results

> **Upstream Model vs. Product Evaluation:**  
> Any published MTEB / Indic embedding benchmarks for Param 2 belong to BharatGen's upstream model release and are not re-claimed here. All metrics below are **DaraarVec's own end-to-end classification, clustering, and replay measurements** using real Param 2 embeddings (`src/data/cache/`) on **synthetic, hand-authored datasets**. Full traceable outputs are in [`evaluation/test_queries.csv`](evaluation/test_queries.csv), [`evaluation/product_outputs.csv`](evaluation/product_outputs.csv), and [`evaluation/evaluation_results.md`](evaluation/evaluation_results.md).

<p align="center">
  <img src="extra/assets/evaluation_chart.svg" alt="DaraarVec Evaluation Chart: Ablation and Threshold Sweep" width="100%" />
</p>

### 1. Primary Held-Out Evaluation (`validation_test`, `n = 105`, `τ = 0.00`, `λ = 0.90`)

| Confusion Matrix | Pred: Structural Risk | Pred: Routine / Safe | | Key Metrics | Value |
|---|---|---|---|---|---|
| **Gold: Structural Risk** | **52** (TP) | **1** (FN) | | **Accuracy** | **87.62%** (92 / 105) |
| **Gold: Routine / Safe** | **12** (FP) | **40** (TN) | | **Precision / Recall** | **81.25%** / **98.11%** |
| **Total** | 64 | 41 | | **F1 / F2 / Mode Acc (TP)** | **88.89%** / **94.20%** / **100.0%** |

On the second held-out set (`portal_export`, `n = 80`, `τ = 0.00`): **Accuracy 96.25%** (77/80), **Precision 91.43%** (32/35), **Recall 100.00%** (32/32), **F1 95.52%**, **Mode Accuracy 93.75%** (30/32).

### 2. Hosted API vs. Local Model Parity

Measured on 17 Dec 2026 across all 72 `morbi_replay.jsonl` texts: after truncating the hosted 2048-d vectors to 1024-d, per-text cosine similarity to the local `bharatgenai/Param2-Embedding-1.4B` model is **≥ 0.9999**, pairwise-similarity correlation is **1.000**, and max pairwise difference is **0.002**.

### 3. Morbi Forensic Replay (Synthetic Demonstration, `n = 72`)

- **Verified Historical Facts:** Reopening on 26 Oct 2022, collapse on 30 Oct 2022 (~18:30 IST), and failure mechanisms named by the Gujarat SIT.
- **Synthetic Reconstruction:** 72 hand-authored multilingual citizen reports (`src/data/morbi_replay.jsonl`).
- **Observed Causal Output:** On the active v3 lens pipeline, the first `RED` alert triggers at `2022-10-26T18:01:00+05:30` (96.48 h before collapse, velocity trigger across `F1` + `F4`). On the v2 lens baseline (`evaluation/outputs/ablation.md`), first `RED` triggers at `2022-10-28T08:15:00+05:30` (58.2 h before collapse). *This is a retrospective synthetic demonstration, not evidence that the historical collapse could have been prevented.*

---

## Limitations and Credits

### Honest Limitations

- **Decision Support Only:** DaraarVec supports infrastructure-risk prioritization from citizen reports; **it does not measure structural capacity and does not replace on-site inspection by a qualified structural engineer**.
- **Silence Is Not Safety:** Assets with zero or few reports cannot be declared safe (`coverage.py` never labels an asset "safe").
- **Synthetic Evaluation:** All 257 evaluation and replay records are hand-authored (`src/data/README_SYNTHETIC.md`). Real municipal exports will contain noisier spelling, OCR errors, and unseen phrasing.
- **Operating-Point Tradeoff:** Calibrating for high recall (`98.11%` at `τ = 0.00`) produces 12 false positives on `validation_test` (mostly road/drainage/bench maintenance). Raising `τ` to `0.15` reduces FPs to 3 (`93.88%` precision, `86.79%` recall, `90.20%` F1).
- **Single-Link Chaining:** Single-linkage clustering merges distinct `F4` (overloading) observations (`2` clusters vs `12` gold observations on replay), conservatively under-counting independent observations.

### Credits

- **Embedding Model:** [BharatGen Param 2 Embedding (`bharatgenai/Param2-Embedding-1.4B`)](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B)
- **Backend & Data Science:** Python 3.11+, NumPy, Pandas, PyTorch, HuggingFace Transformers, FastAPI, Uvicorn, HTTPX, Pytest
- **Frontend & Visualization:** React 19, TypeScript, Vite, D3.js, Fontsource (Anton, Archivo, JetBrains Mono, Noto Sans Indic/Arabic families)
- **Synthetic Datasets:** Hand-authored for BharatGen Embeddathon 2026 (`src/daraarvec/synth/build_datasets.py`), grounded in publicly reported Gujarat SIT failure mechanisms for the 2022 Morbi bridge collapse.
