# DaraarVec — Project Information
*BharatGen Embeddathon 2026 · IIT Bombay · companion to `DaraarVec_Project_Information.pdf` (the primary deliverable, 3 pages, A3 landscape)*

## 1. Project name
**DaraarVec — Cross-Lingual Structural Decay & Collapse Radar**

> An embedding-powered intelligence layer that connects multilingual citizen grievances into actionable infrastructure-risk signals.

## 2. Problem statement
Citizens already report visible infrastructure distress, such as rusting cables, sagging decks and swaying spans, through state and central grievance portals. These reports arrive in many languages and scripts, go to different departments and are handled as separate tickets. Related observations of one developing failure are rarely joined into a single picture of structural risk, so an emerging pattern on one asset can go unrecognised. DaraarVec connects them, using BharatGen Param 2 Embedding as its only AI model.

**Context (verified historical).** The Jhulto Pul suspension footbridge in Morbi, Gujarat, collapsed at about 18:30 IST on 30 Oct 2022, four days after reopening; 135 people died. We do **not** claim that citizen complaints about this bridge existed, or that the collapse could have been prevented. All reports in this project are synthetic.

## 3. Intended users
**Primary:** municipal corporations and urban local bodies · Public Works Departments · infrastructure monitoring authorities · grievance redressal departments · district administrators and nodal officers.
**Secondary:** structural engineers and inspection teams · maintenance and technical teams · citizens, as the source of the observations.

Flow: Citizen → existing grievance platform (unchanged) → DaraarVec (read-only) → government authority → engineering inspection.
DaraarVec supports prioritisation and investigation. It does **not** replace qualified physical inspection.

## 4. Languages tested
All test data is **synthetic** (hand-authored, labelled). Accuracy is on the held-out test split (n = 105) at the calibrated threshold.

| Language | Script | Held-out test rows | Status | Accuracy |
|---|---|---|---|---|
| Gujarati | Gujarati | 25 | Evaluated | 0.96 |
| Hindi | Devanagari | 23 | Evaluated | 0.83 |
| English | Latin | 17 | Evaluated | 0.94 |
| Marathi | Devanagari | 15 | Evaluated | 0.93 |
| Hinglish (code-mixed) | Latin | 15 | Evaluated | 0.80 |
| Tamil · Bengali · Odia · Malayalam · Telugu · Punjabi | various | 1–3 each | Indicative only | — |
| Kannada · Urdu | Kannada · Perso-Arabic | 0 | In calibration/demo data only | — |
| 11 other scheduled languages | — | 0 | Untested (supported by Param 2) | — |

## How it works (as implemented)
1. Read-only CSV ingest (`intel/ingest.py`). 2. Unicode script tagging, no language-ID model (`script_tag.py`). 3. **BharatGen `Param2-Embedding-1.4B`, the only AI model**: 2048-d output, first 1024 dimensions kept and re-normalised (`embed.py`). 4. Language-neutral lens `z = unit(x − μ_script)`. 5. Contrastive margin `M = max_i s_i(z) − λ·max_j cos(z, r_j) + α·vote(z)` (λ 0.90, α 0.10, τ 0.00). 6. Mode-gated clustering, cos ≥ 0.60. 7. Asset intelligence: genealogy, Language Convergence Index, fingerprint, coverage. 8. Noisy-OR collapse pressure (β 0.30, 24 h half-life; AMBER 0.35 / RED 0.65) and drift velocity. 9. Human review: triage, near-miss radar, inspection brief, Black Box audit log.
No LLM, no second model, no generated text.

## Results (DaraarVec's own, synthetic data)
- Held-out test (n = 105): precision **0.81**, recall **0.98**, F1 **0.89**, accuracy **0.876** (TP 52 · FP 12 · FN 1 · TN 40). Failure-mode accuracy on true positives: 1.00.
- Morbi replay (72 synthetic reports, real Param 2 vectors, **counterfactual**): first RED at 27 Oct 17:23 IST, 73 h before the collapse time, after 15 reports.
- *Published by BharatGen, not our result:* MTEB(Indic, v1) 79.97 at 2048-d and 79.93 at 1024-d (model card).

**Limitations:** the data is synthetic and the sample is small. The 12 false alarms are mostly routine civic complaints. Single-link clustering under-counts independent overload reports. The system measures what people report, not structural capacity, and it never labels an asset “safe”.

## 50-word description
DaraarVec is a read-only intelligence layer for existing grievance portals. Using BharatGen Param 2 Embedding as its sole AI model, it reads citizen complaints in Indian languages, scores them against five structural failure modes, links retellings across languages and departments, and surfaces evidence-backed infrastructure risks for qualified engineers to inspect.

---
Sources: `outputs/eval_report.json`, `GET /api/replay` (`video/assets/data/replay.json`), `data/*.csv`, Param2-Embedding-1.4B model card. Rebuild: `python3 submission/source/build.py && node submission/source/render.mjs`.
