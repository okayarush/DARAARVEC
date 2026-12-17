# DaraarVec — BharatGen Embeddathon 2026 deck: sources and provenance

This file covers `DaraarVec_BharatGen_Embeddathon.pptx` and its PDF fallback `DaraarVec_BharatGen_Embeddathon.pdf`. Every number on the slides is read from the repository by `DaraarVec_Presentation_Source/build_deck.py`; none is typed by hand.

## 1. Images

| Slide | Image | Source | Licence / status |
|---|---|---|---|
| 3 | Jhulto Pul deck, Morbi (2008) | Camaal Mustafa Sikander, "Morbi Hanging Bridge 1" (Panoramio), via Wikimedia Commons: https://commons.wikimedia.org/wiki/File:Morbi_Hanging_Bridge_1_-_panoramio.jpg | CC BY 3.0. Cropped to remove the photographer's watermark and converted to greyscale. Taken in 2008, 14 years before the collapse. |
| 3 | Locator map of Morbi and the Machchhu river | OpenStreetMap geometry (`video/assets/data/morbi_osm.json`) | © OpenStreetMap contributors, ODbL |
| 6, 7 | App screenshots | The running DaraarVec app (`web/`), captured at 3840×2160 by `DaraarVec_Presentation_Source/capture_app.mjs` → `presentation_assets/app/`; Signal Lab verdict and replay RED state from `submission/assets/app_signal_lab.jpg`, `app_replay.jpg` | Our own software. Unaltered except for cropping. The app ran on synthetic data with 0 model calls during capture. |
| 1, 3, 4, 5, 9, 10 | Bridge elevation, mechanism diagram, pipeline, scoring geometry, tile cartogram, closing network | Drawn as SVG in `build_deck.py` | Original illustrations. The bridge drawings are schematic, not engineering drawings of the Jhulto Pul. |

## 2. Historical facts (slide 3)

| Fact on slide | Source |
|---|---|
| Jhulto Pul, Machchhu river, Morbi, Gujarat. Reopened 26 Oct 2022 after renovation; collapsed about 18:30 IST on 30 Oct 2022. | Widely reported; SIT coverage below |
| 135 people died (official toll) | Official Gujarat government figure. Some outlets report 141 (for example [Scroll](https://scroll.in/latest/1044227)), so the slide labels 135 as the *official* toll. |
| Mechanisms 1–4: corroded main-cable wires (reports cite 22 of 49 wires in one cable); old suspenders welded to new ones; aluminium deck replaced the wooden deck; overcrowding (about 300 people) and no load test before reopening | Gujarat Special Investigation Team (SIT) findings as reported in Feb 2023: [ThePrint](https://theprint.in/india/corroded-wires-welded-suspenders-behind-morbi-bridge-tragedy-sit-report/1384720); Business Standard (article 123021900854_1, Feb 2023); Outlook India; The Wire |

No real 2022 grievance or complaint is used or implied anywhere in the deck.

## 3. Government portal facts

| Fact | Source |
|---|---|
| "If your grievance is not resolved within 21 days … you can call concerned Nodal Officer" (slide 2) | Aaple Sarkar (Maharashtra) grievance portal, grievances.maharashtra.gov.in, text captured 17 Dec 2026 (`video/footage/portals/portals.json`). The full sentence cites Section-B, Sr No-6 of the Government Resolution dated 24 Aug 2016. The slide presents it as a redressal window for each ticket. It is not a rule that discards complaints. |
| Aaple Sarkar live since 2015 (slide 9) | `web/src/data/states.ts`, which cites the NeGD directory and CAG report 1/2023 |
| State portal tiles: 14 official, 4 secondary source, 1 unconfirmed, 17 via CPGRAMS (slide 9) | Counted from `web/src/data/states.ts` at build time. Each entry carries its own public source. The tile cartogram is deliberately not a boundary map (see the README design note). |

DaraarVec has no government partnership, endorsement, deployment or API access. Slide 9 marks the integration as **PROPOSED** and existing platforms as **EXISTS TODAY**.

## 4. Metrics

| Slide | Metric | File |
|---|---|---|
| 3 | Counterfactual replay: 72 synthetic reports; first RED 27 Oct 17:23 IST, 73 h before the collapse time, after 15 reports | `video/assets/data/replay.json` (dump of the app's `/api/replay`; real Param 2 vectors on synthetic text) |
| 5 | Worked example: 0.706 − 0.9 × 0.037 + 0.1 × 1.0 = 0.773 → Structural Risk, F1 | `video/assets/data/lab_score.json` (one live Param 2 call, logged in `logs/param2_calls.jsonl`); λ, α, τ from `outputs/calibration.json` |
| 8 | Held-out test, n = 105: accuracy 0.876, precision 0.81, recall 0.98, F1 0.89; confusion matrix 52 / 1 / 12 / 40; failure-mode accuracy 1.00; threshold sweep; per-language accuracy; the one miss; false positives | `outputs/eval_report.json`, `evaluation/evaluation_results.md` |
| 8 | Portal-export held-out set, n = 80: accuracy 0.963, precision 0.91, recall 1.00 | Recomputed from `evaluation/test_queries.csv` + `evaluation/product_outputs.csv` |
| 8 | Ablation: recall at τ 0.25 is 0.11 (raw embedding) vs 0.77 (lens + v3 scorer) | `outputs/ablation.md` |
| 5 | Param 2 facts: 1.42B parameters, English + 22 scheduled languages, 2048-d output | BharatGen `bharatgenai/Param2-Embedding-1.4B` model card. These are the publisher's facts. No model-card benchmark score is used as DaraarVec's evaluation. |

**Not available, therefore not shown:** a keyword-search baseline. None was run, and slide 8 says so.

**Small samples:** Tamil, Bengali, Odia, Malayalam, Telugu and Punjabi have 1–3 test rows each and are labelled indicative. Kannada and Urdu appear only in calibration and demo data.

## 5. Synthetic and illustrative material

- **All citizen reports in the deck are synthetic and hand-authored** (`data/validation_labeled.csv`, `data/morbi_replay.jsonl`, `data/aaple_sarkar_morbi_export.csv`). Token IDs are fake.
- **Slide 2:** the channel labels, ticket IDs (`ILLUS-000n`) and workflow statuses are illustrative. The departments are the ones declared in the synthetic dataset.
- **Slide 3:** the retrospective is a counterfactual on synthetic reports. It does not claim the collapse could have been prevented.
- **Slides 6–7:** the screenshots show the app running on the synthetic Morbi replay and the Aaple Sarkar-format sample export.
- **Slide 10:** the network is a design motif. Its word fragments are drawn from the synthetic report vocabulary.

## 6. Rebuilding

```
python3 DaraarVec_Presentation_Source/build_deck.py      # deck.html, notes.json, charts.json, crops
node    DaraarVec_Presentation_Source/render_deck.mjs     # renders, art layers, spec.json, PDF (Playwright)
node    DaraarVec_Presentation_Source/make_pptx.js        # PPTX (pptxgenjs)
```

**Fonts.** Install the fonts in `DaraarVec_Presentation_Source/fonts/` on the presenting machine: Anton, Archivo, JetBrains Mono, and Noto Sans Devanagari, Gujarati and Tamil, and Noto Naskh Arabic. Without them, PowerPoint or Keynote substitutes other fonts and line breaks may shift. The PDF embeds the fonts.
