# Phase 4 — Synthetic Morbi dataset + sample CSV

> **PASTE INTO A NEW CLAUDE CODE SESSION:**
> You are building Phase 4 of DaraarVec in this directory. Read `PRD.md` (§2.1 SIT failure mechanisms, §5.1 anchors, §5.3, Modules 1, 2, 3, 5, §7.1) and `phases/00-overview.md` (shared schemas `GrievanceRecord` / `LabeledRecord`, file ownership), then this file. Create `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt`, and empty `__init__.py` files verbatim from the overview if absent. You produce static, hand-authored data files plus a deterministic generator/validator script. The product never generates text at runtime — these files are committed fixtures. Starts immediately; depends on nothing. Do not look at classifier scores while authoring (keeps Phase 5 evaluation honest). Finish by running the validator and printing the stats table.

## Scope
Author a clearly-labelled **synthetic reconstruction** of citizen reports around the Morbi Jhulto Pul (Oct 2022) plus generic municipal noise, in many Indian languages, and emit 5 files.

Authoring rules
- Texts are written by hand in natural citizen voice (lay words, spelling errors, code-mixing), **never** using anchor vocabulary verbatim ("oxidation", "resonance", "scour", "dead load" forbidden in non-English; limit in English).
- Each failure mode F1–F5 grounded in PRD §2.1 / §5.1 observables (rusted/painted-over wires, welded suspenders creaking, heavy aluminium sheets, crowd swaying, eroding pier base).
- Languages: Gujarati, Hindi, Marathi, Hinglish (romanized), English mandatory; ≥3 more of Bengali, Tamil, Telugu, Kannada, Malayalam, Punjabi, Odia, Urdu.
- Cross-lingual duplicates: same observation re-told in 2–4 languages, sharing a `duplicate_group` id (`DG01`…).
- Tiers (`LabeledRecord.tier`): `clear_failure`, `clear_noise`, `adversarial_near_miss` (gold label decided by intent, e.g. PRD's "bridge feels warmer underfoot" = Structural F4; "fewer people using the river shortcut" = Structural F4/F5 — document each gold choice), `emotional_nonstructural` (fear/anger with no physical observation → gold Routine, PRD §5.3).
- Disclosure: `data/README_SYNTHETIC.md` stating all records are fictional, hand-authored, token IDs fake; CSVs carry no comment lines (to stay parseable) — disclosure lives in the README and in `presets.json`/`morbi_replay.jsonl` meta.
- Reproducible: `daraarvec/synth/build_datasets.py` holds the authored rows as Python data and writes all files deterministically (fixed seed for timestamps/IDs). `python -m daraarvec.synth.build_datasets` regenerates byte-identical output. `python -m daraarvec.synth.validate` checks everything below.

## Interface contract (files)
All CSVs: UTF-8 (no BOM), comma, RFC-4180 quoting, header row, columns in the exact schema order.

| File | Columns / format | Size & mix |
|---|---|---|
| `data/aaple_sarkar_morbi_export.csv` | `GrievanceRecord` 6 columns only | 80 rows: 48 routine (60%), 32 structural (40%); ≥3 asset_ids (`MORBI_JHULTO_PUL` majority + e.g. `MORBI_MANI_MANDIR_ROAD`, `MORBI_NAGAR_PALIKA_BLDG`); ≥4 duplicate groups; timestamps Oct 20–30 2022 +05:30 |
| `data/aaple_sarkar_morbi_export.labels.csv` | `token_id` + the 6 `LabeledRecord` extra columns | one row per CSV row |
| `data/validation_labeled.csv` | full `LabeledRecord` (6 + 6 columns) | ≥200 rows, disjoint token_ids and texts from the export CSV; ~50/50 structural/routine; every F1–F5 ≥ 15 rows; ≥25 adversarial_near_miss; ≥20 emotional_nonstructural; `split` ≈ 50% calib / 50% test, stratified by tier × gold_failure_mode |
| `data/morbi_replay.jsonl` | line 1: `{"_meta": {"synthetic": true, "asset_id": "MORBI_JHULTO_PUL", "reopening": "2022-10-26T00:00:00+05:30", "collapse": "2022-10-30T18:30:00+05:30", "description": "..."}}`; then one `GrievanceRecord` + `gold_failure_mode`, `language`, `duplicate_group` per line, sorted by timestamp | 60–100 reports, Oct 26 00:00 → Oct 30 18:29, single asset; density and severity rising: Oct 26–27 mostly routine + isolated F1/F3; Oct 28 onward ≥2 distinct modes (F1, F2, F3, F4) recurring; Oct 29–30 F4 crowd/sway surge |
| `data/presets.json` | `{"_meta": {...synthetic...}, "clear_failure": [P], "clear_noise": [P], "adversarial_near_miss": [P]}`, P = `{"label": str, "language": str, "raw_text": str, "gold_label": str, "gold_failure_mode": str}` | 4–6 per tier, must include PRD's verbatim examples (Module 2), multiple languages |

Token IDs: `^GJ-2022-\d{5}$` for Morbi (Gujarat), unique across all files. `declared_department` from a small fixed set (Municipal Maintenance, Roads & Bridges, Tourism, Sanitation, Electrical, Traffic).

`validate` asserts: schema/column order, regex, tz offsets, uniqueness, mix percentages, per-mode minimums, replay sort order & date window, no text overlap between export/validation/replay, and that `daraarvec.script_tag.tag_script` (if Phase 1 exists; else skip with a warning) agrees with `language` for non-Latin rows.

## Inputs from other phases
None required. Optional: P1 `tag_script` for the validator self-check (skip if absent — do not stub).

## Non-goals
- Do not embed, score, or tune texts against Param2 outputs (no peeking at margins).
- Do not hard-code expected alert times or the counterfactual banner (computed by P2/Phase 6).
- No real citizen data, no scraping, no real names/phone numbers/addresses of private persons.
- No evaluation code (P5), no UI.
