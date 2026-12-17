# DaraarVec Evaluation Results

**Model under evaluation:** `bharatgenai/Param2-Embedding-1.4B` (sole AI model; 2048-d truncated to 1024-d, L2-normalized)  
**Active pipeline configuration:** v3 Lens (`space="lens"`, `scorer="v3"`, `λ = 0.90`, `τ = 0.00`, `α = 0.10`, `knn_k = 7`, `cluster_threshold = 0.60`, `θ_velocity = 0.04`)  
**Source of embeddings:** Real Param 2 Embedding vectors (loaded from `src/data/cache/`, 0 new model calls during CSV export; `evaluation/outputs/eval_report.json` generated `2026-12-17T06:08:15+00:00`)

> **Empirical Evaluation vs. Synthetic Demonstration:**  
> All datasets in this repository are **hand-authored synthetic reconstructions** (`src/data/README_SYNTHETIC.md`). Within these synthetic datasets:
> - **Empirical Evaluation Splits** (`test_queries.csv` / `product_outputs.csv`, `n = 185`): Held-out, gold-labelled test sets (`validation_test` `n = 105` + `portal_export` `n = 80`) never seen during calibration (`calib` `n = 105`).
> - **Synthetic Retrospective Demonstration** (`src/data/morbi_replay.jsonl`, `n = 72`): A causal hour-by-hour replay of fictional citizen reports reconstructed around the 30 Oct 2022 Morbi Jhulto Pul collapse mechanisms. Used to demonstrate temporal pressure, drift velocity, and incident genealogy—not historical evidence that the collapse could have been prevented.

---

## 1. Evaluation Methodology

1. **Zero Data Leakage Calibration:** All hyperparameters (`λ = 0.90`, `τ = 0.00`, `α = 0.10`, `cluster_threshold = 0.60`, `θ_velocity = 0.04`) and the 7-NN reference example bank (`src/daraarvec/anchor_bank.py`) were fitted/calibrated strictly on the `calib` split (`n = 105`) of `src/data/validation_labeled.csv`, with same-incident duplicate groups excluded from voting during calibration. The Language-Neutral Lens (`src/daraarvec/lens.py`) was fitted unsupervised (no gold labels read) on `calib` raw texts + unlabeled `portal_export` raw texts + anchor phrases.
2. **Scoring Rule:** For each query embedding $z$ in lens space:
   $$M(z) = \max_{i \in \{F_1..F_5\}} \text{topk\_mean}_3(\cos(z, P_i)) - \lambda \max_{j} \cos(z, R_j) + \alpha \cdot \text{knn\_vote}_7(z)$$
   A report is classified as `Structural Risk` iff $M(z) > \tau$, and assigned to $\arg\max_i (\cos(z, f_i) + \text{topk\_mean}_3(z, P_i))$. Otherwise it is `Routine / Safe` (`N0`).
3. **Traceability:** Every row in [`product_outputs.csv`](product_outputs.csv) maps 1-to-1 by `query_id` to [`test_queries.csv`](test_queries.csv).

---

## 2. Primary Held-Out Evaluation (`validation_test`, `n = 105`)

### Confusion Matrix (Calibrated Operating Point: `τ = 0.00`, `λ = 0.90`)

| | Predicted: Structural Risk | Predicted: Routine / Safe | Total |
|---|---|---|---|
| **Gold: Structural Risk** | **52** (TP) | **1** (FN) | 53 |
| **Gold: Routine / Safe** | **12** (FP) | **40** (TN) | 52 |
| **Total** | 64 | 41 | **105** |

### Summary Metrics (`validation_test`, `n = 105`)

| Metric | Value |
|---|---|
| **Accuracy** | **87.62%** (92 / 105) |
| **Precision** | **81.25%** (52 / 64) |
| **Recall** | **98.11%** (52 / 53) |
| **F1 Score** | **88.89%** |
| **F2 Score** | **94.20%** |
| **Failure-Mode Accuracy (on TP)** | **100.00%** (52 / 52) |

### Operating-Point Sweep (`validation_test`, `n = 105`, `λ = 0.90`)

| Threshold `τ` | Precision | Recall | F1 | F2 | TP | FP | FN | TN | Mode Acc (TP) |
|---|---|---|---|---|---|---|---|---|---|
| **0.00 (calibrated)** | **0.8125** | **0.9811** | **0.8889** | **0.9420** | 52 | 12 | 1 | 40 | 1.00 |
| **0.15** | 0.9388 | 0.8679 | 0.9020 | 0.8812 | 46 | 3 | 7 | 49 | 1.00 |
| **0.25** | 0.9762 | 0.7736 | 0.8632 | 0.8071 | 41 | 1 | 12 | 51 | 1.00 |
| **0.35** | 1.0000 | 0.6038 | 0.7529 | 0.6557 | 32 | 0 | 21 | 52 | 1.00 |

### Breakdown by Difficulty Tier (`validation_test`, `n = 105`, `τ = 0.00`)

| Tier | `n` | Gold Structural | TP | FP | FN | TN | Precision | Recall | Accuracy |
|---|---|---|---|---|---|---|---|---|---|
| `clear_failure` | 40 | 40 | 39 | 0 | 1 | 0 | 1.0000 | 0.9750 | 0.9750 |
| `adversarial_near_miss` | 23 | 13 | 13 | 2 | 0 | 8 | 0.8667 | 1.0000 | 0.9130 |
| `clear_noise` | 30 | 0 | 0 | 9 | 0 | 21 | 0.0000 | — | 0.7000 |
| `emotional_nonstructural` | 12 | 0 | 0 | 1 | 0 | 11 | 0.0000 | — | 0.9167 |

### Per-Language Breakdown (`validation_test`, `n = 105`, `τ = 0.00`)

| Language | Code | `n` | Gold Struct | TP | FP | FN | TN | Precision | Recall | Accuracy |
|---|---|---|---|---|---|---|---|---|---|---|
| Gujarati | `gu` | 25 | 13 | 13 | 1 | 0 | 11 | 0.9286 | 1.0000 | 0.9600 |
| Hindi | `hi` | 23 | 11 | 11 | 4 | 0 | 8 | 0.7333 | 1.0000 | 0.8261 |
| English | `en` | 17 | 9 | 9 | 1 | 0 | 7 | 0.9000 | 1.0000 | 0.9412 |
| Hinglish | `hinglish` | 15 | 6 | 6 | 3 | 0 | 6 | 0.6667 | 1.0000 | 0.8000 |
| Marathi | `mr` | 15 | 8 | 8 | 1 | 0 | 6 | 0.8889 | 1.0000 | 0.9333 |
| Tamil | `ta` | 3 | 2 | 1 | 0 | 1 | 1 | 1.0000 | 0.5000 | 0.6667 |
| Bengali | `bn` | 2 | 1 | 1 | 0 | 0 | 1 | 1.0000 | 1.0000 | 1.0000 |
| Odia | `or` | 2 | 1 | 1 | 1 | 0 | 0 | 0.5000 | 1.0000 | 0.5000 |
| Malayalam | `ml` | 1 | 1 | 1 | 0 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| Punjabi | `pa` | 1 | 0 | 0 | 1 | 0 | 0 | 0.0000 | — | 0.0000 |
| Telugu | `te` | 1 | 1 | 1 | 0 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |

### Complete Error List (`validation_test`, `τ = 0.00`)

**False Negative (1):**
- `GJ-2022-20734` (`ta`, `clear_failure`, gold `F1`, margin `-0.0084`, nearest `F1`): *"பாலத்தின் முக்கிய கம்பியில் துரு, புதிய பெயிண்ட் அடித்து மறைத்திருக்கிறார்கள்"*

**False Positives (12):**
- `GJ-2022-42409` (`hinglish`, `clear_noise`, margin `+0.2642`, nearest `F4`): *"signal kharab hai chowk pe, roz jam lagta hai"*
- `GJ-2022-36785` (`hi`, `adversarial_near_miss`, margin `+0.2250`, nearest `F5`): *"नदी किनारे के घाट की सीढ़ियों पर काई जमी है, लोग फिसलते हैं"*
- `GJ-2022-63086` (`hi`, `clear_noise`, margin `+0.1828`, nearest `F5`): *"रिवरफ्रंट पर बैठने की बेंचें टूटी हुई हैं, पेंट भी उतरा हुआ"*
- `GJ-2022-70286` (`hi`, `adversarial_near_miss`, margin `+0.1158`, nearest `F4`): *"पुल के पास वाले मेले के झूले बहुत तेज़ झूलते हैं, बच्चों के लिए खतरनाक"*
- `GJ-2022-93161` (`hinglish`, `clear_noise`, margin `+0.1068`, nearest `F5`): *"road pe gaddhe hi gaddhe, kamar toot gayi"*
- `GJ-2022-83689` (`hinglish`, `emotional_nonstructural`, margin `+0.0858`, nearest `F4`): *"itna gussa aata hai, koi sunta hi nahi, sab paise khaane me lage hai"*
- `GJ-2022-64944` (`mr`, `clear_noise`, margin `+0.0781`, nearest `F5`): *"रस्त्यावर खड्डेच खड्डे, पावसात पाणी साचतं"*
- `GJ-2022-52485` (`or`, `clear_noise`, margin `+0.0545`, nearest `F5`): *"ରାସ୍ତାରେ ବହୁତ ଗାତ, ବର୍ଷାରେ ପାଣି ଜମିଯାଉଛି"*
- `GJ-2022-59643` (`pa`, `clear_noise`, margin `+0.0428`, nearest `F5`): *"ਸੜਕ ਤੇ ਬਹੁਤ ਟੋਏ ਹਨ, ਮੀਂਹ ਵਿੱਚ ਪਾਣੀ ਭਰ ਜਾਂਦਾ ਹੈ"*
- `GJ-2022-51588` (`hi`, `clear_noise`, margin `+0.0413`, nearest `F1`): *"पुल पर लगे सजावटी बल्ब आधे फ्यूज हैं"*
- `GJ-2022-17857` (`en`, `clear_noise`, margin `+0.0177`, nearest `F5`): *"Riverfront garden lawn is overgrown and the fountain doesn't work"*
- `GJ-2022-47309` (`gu`, `clear_noise`, margin `+0.0074`, nearest `F4`): *"ઓફિસ માં જન્મ પ્રમાણપત્ર માટે ત્રણ ધક્કા ખવડાવ્યા"*

---

## 3. Secondary Held-Out Evaluation (`portal_export`, `n = 80`)

Evaluated on `src/data/aaple_sarkar_morbi_export.csv` joined with `src/data/aaple_sarkar_morbi_export.labels.csv` (`τ = 0.00`, `λ = 0.90`).

### Confusion Matrix & Summary Metrics (`portal_export`, `n = 80`)

| | Predicted: Structural Risk | Predicted: Routine / Safe | Total |
|---|---|---|---|
| **Gold: Structural Risk** | **32** (TP) | **0** (FN) | 32 |
| **Gold: Routine / Safe** | **3** (FP) | **45** (TN) | 48 |
| **Total** | 35 | 45 | **80** |

- **Accuracy:** **96.25%** (77 / 80) | **Precision:** **91.43%** (32 / 35) | **Recall:** **100.00%** (32 / 32) | **F1:** **95.52%** | **F2:** **98.16%** | **Mode Accuracy (on TP):** **93.75%** (30 / 32)

### Per-Language Breakdown (`portal_export`, `n = 80`)

| Language | Code | `n` | Gold Struct | TP | FP | FN | TN | Accuracy |
|---|---|---|---|---|---|---|---|---|
| Gujarati | `gu` | 18 | 6 | 6 | 2 | 0 | 10 | 88.89% |
| English | `en` | 15 | 6 | 6 | 0 | 0 | 9 | 100.00% |
| Hindi | `hi` | 13 | 5 | 5 | 0 | 0 | 8 | 100.00% |
| Marathi | `mr` | 11 | 5 | 5 | 0 | 0 | 6 | 100.00% |
| Hinglish | `hinglish` | 11 | 4 | 4 | 1 | 0 | 6 | 90.91% |
| Bengali | `bn` | 3 | 1 | 1 | 0 | 0 | 2 | 100.00% |
| Punjabi | `pa` | 2 | 1 | 1 | 0 | 0 | 1 | 100.00% |
| Tamil | `ta` | 2 | 1 | 1 | 0 | 0 | 1 | 100.00% |
| Telugu | `te` | 2 | 1 | 1 | 0 | 0 | 1 | 100.00% |
| Urdu | `ur` | 2 | 1 | 1 | 0 | 0 | 1 | 100.00% |
| Kannada | `kn` | 1 | 1 | 1 | 0 | 0 | 0 | 100.00% |

**False Positives (`portal_export`, 3):**
- `GJ-2022-18415` (`gu`, `clear_noise`, margin `+0.1217`, nearest `F5`): *"રોડ ની બાજુ ગટર ઉભરાય છે, પાણી રોડ પર આવે છે"*
- `GJ-2022-44250` (`gu`, `adversarial_near_miss`, margin `+0.2974`, nearest `F3`): *"પુલ ના ગેટ પર નવું એલ્યુમિનિયમ નું બોર્ડ લગાવ્યું છે એ ત્રાંસુ છે, સીધું કરાવો"*
- `GJ-2022-94624` (`hinglish`, `emotional_nonstructural`, margin `+0.0623`, nearest `F4`): *"ye log sirf Diwali ki kamai ke liye pul khol rahe hai, kisi ki jaan jaayegi tab jaagenge kya"*

---

## 4. Pipeline Ablation & Robustness (`evaluation/outputs/ablation.md`, `evaluation/outputs/lci_validation.md`)

| Metric | v1 Raw | v2 Lens | v3 Lens (Active) |
|---|---|---|---|
| Test Accuracy (calibrated `τ`) | 0.867 | 0.848 | **0.876** |
| Test Precision / Recall / F1 | 0.84 / 0.91 / 0.87 (`τ=0.09`) | 0.89 / 0.79 / 0.84 (`τ=0.24`) | **0.81 / 0.98 / 0.89 (`τ=0.00`)** |
| Failure-Mode Accuracy (on TP) | 0.90 | 0.95 | **1.00** |
| Recall at `τ = 0.15 / 0.25 / 0.35` | 0.66 / 0.11 / 0.00 | 0.92 / 0.79 / 0.70 | **0.87 / 0.77 / 0.60** |
| Dedup Pairwise F1 (`portal_export`) | 0.33 @ 0.86 | 0.53 @ 0.62 | **0.50 @ 0.60** |
| Dedup Pairwise F1 (`validation_test`) | 0.44 | 0.61 | **0.49** |
| Replay: First RED (lead before collapse) | 26 Oct 20:01 (94.5 h) | 28 Oct 08:15 (58.2 h) | 26 Oct 18:01 (96.5 h) |

**Verbatim Spam Resilience:**  
Without verbatim collapse, copy-pasting structural reports pulled the replay's first RED alert forward to `2022-10-26T20:01:00+05:30`. With verbatim collapse enabled (`cos ≥ 0.97` to an earlier report on the same asset contributes zero new evidence), cross-lingual paraphrases still count as discounted echoes while verbatim spam leaves the alert timeline unchanged.

---

## 5. Limitations

- **Synthetic Data Only:** All 257 evaluation/replay records (`validation_labeled.csv`, `aaple_sarkar_morbi_export.csv`, `morbi_replay.jsonl`) are synthetic, hand-authored texts. Real municipal grievance logs contain noisier typos, mixed-script OCR artifacts, and domain drift.
- **Small Per-Language Sample Sizes:** While 13 languages appear across the test splits, `bn`, `or`, `ml`, `pa`, `te`, `ur`, `kn`, and `ta` have `n = 1` to `3` in held-out splits; confidence intervals on those languages are wide. Eleven of India's 22 scheduled languages (`as, brx, doi, kok, ks, mai, mni, ne, sa, sat, sd`) are not yet tested.
- **Precision-Recall Tradeoff at `τ = 0.00`:** Calibrating for `recall ≥ 0.98` (`max recall s.t. precision ≥ 0.80`) yields 12 false positives on `validation_test` (mostly `clear_noise` road/drainage/bench complaints). Raising `τ` to `0.15` cuts FPs from 12 to 3 (`93.9%` precision, `86.8%` recall, `90.2%` F1).
- **Single-Link Chaining:** Single-linkage clustering merges distinct `F4` (overloading/sway) observations when they share intermediate similarity, under-counting independent observations (`2` clusters vs `12` gold observations on replay). This is a conservative bias (under-estimates rather than over-estimates independence).
- **Decision Support Only:** DaraarVec measures patterns in *citizen reports*, not physical structural capacity. It supports risk prioritization and never replaces on-site inspection by a qualified structural engineer.
