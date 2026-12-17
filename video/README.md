# DaraarVec — product film

**Current cut:** `renders/daraarvec_film_v4_arva.mp4`. It is 1920×1080, 30 fps, exactly 2660 frames (88.7 s), H.264 High (yuv420p) with AAC 320 kb/s stereo at 48 kHz, and it plays without this project.
`renders/daraarvec_film_v3_elevenlabs.mp4` is the 77.7 s ElevenLabs cut prior to the ARVA ending. `renders/daraarvec_film_v2_reported.mp4` is kept as the temporary macOS `say`-voice cut. `renders/daraarvec_film_final.mp4` is the earlier 60 s cut, kept unchanged. `renders/daraarvec_film_v1.mp4` is the first cut.

## Structure (frames are in `assets/timeline.json`)

| # | Act | s | What is on screen |
|---|---|---|---|
| 01 | Tragedy | 0–9 | Real OpenStreetMap geometry of Morbi pushes in to the Jhulto Pul, then becomes a schematic elevation drawing and a single fracture line. Card: "135 LIVES LOST." |
| 02 | They had already reported it | 9–29 | Four shots. (1) The real public Aaple Sarkar homepage beside an **illustrative** ticket: "THEY DID REPORT IT." (2) Aaple Sarkar, CPGRAMS and SWAGAT (name only), each with an illustrative acknowledged ticket, then the desks separate: "BUT EVERY WARNING BECAME JUST ANOTHER TICKET." (3) Aaple Sarkar's own published 21-day text, a 21-day ruler, and a structural-risk line that grows on its own clock. (4) A wall of 54 **synthetic** replay tickets across 6 departments resolves to one asset: "THE DATA EXISTED. THE CONNECTION DIDN'T." |
| 03 | Reveal | 29–42 | A signal-orange line joins 10 reports in arrival order. "THE WARNINGS WERE NEVER SILENT. THEY WERE JUST NEVER CONNECTED." Then 6 frames of silence and the DARAARVEC identity: "DARAARVEC DOESN'T REPLACE THESE PLATFORMS. IT CONNECTS THE WARNINGS THEY ALREADY HOLD." |
| 04 | Product | 42–54 | **Real app footage.** A live Gujarati report is typed, the script is tagged, **one live Param 2 call** is made, then margin scoring, cross-language neighbours, Incident Genealogy, Fingerprint & Drift, and the Inspection Brief. |
| 05 | Proof | 54–64 | Precision, recall, F1, accuracy, the confusion matrix and per-language accuracy, followed by the same numbers live in the app. |
| 06 | Retro + Implementation | 64–72 | The real Replay playing GREEN → RED, with provenance chips. Then the real Implementation screen (Maharashtra × Aaple Sarkar, labelled as a proposal). |
| 07 | Manifesto | 72–78 | "THE NEXT WARNING SHOULDN'T GO UNCONNECTED." Then the wordmark and "FIND THE CRACK BEFORE THE COLLAPSE." |
| 08 | ARVA Signature | 78–89 | The `y=590` signal-orange thread reignites, branches at `18°` into an architectural network, and pulls back to reveal `DARAARVEC` as one node. After 6 frames of silence, a `-18°` diagonal sweep reveals `ARVA` — "MADE IN THE WORLD OF ARVA." / "WE BUILD WHAT CONNECTS WHAT'S NEXT." |

## Where every claim comes from

`python3 scripts/verify_claims.py` re-derives each number from the app's `outputs/` and API dumps. It also fails if a digit appears in the compositions without a source.

- **Evaluation (Act 05):** `outputs/eval_report.json`, at the calibrated v3 threshold (τ 0.00, λ 0.90), on the held-out test split of **synthetic** labelled data (n = 105).
  - TP 52 · FP 12 · FN 1 · TN 40.
  - Precision 0.81 · recall 0.98 · F1 0.89 · accuracy 0.876.
- **Replay (Act 06):** `GET /api/replay` from an app instance started with the current calibration.
  - First RED: 27 Oct 17:23 IST, 73 h before the collapse time, after 15 reports.
  - Labelled COUNTERFACTUAL, on synthetic data.
- **Live call (Act 04):** the sentence `પુલના મુખ્ય કેબલ પર કાટ લાગ્યો છે, બે તાર તૂટી ગયા છે` (hand-authored, synthetic) was scored live.
  - Result: Gujarati · Structural Risk · F1 · M = 0.773.
  - The call appears in `logs/param2_calls.jsonl` (provider `api`) and on screen as "1 calls".
- **Grievance portals (Act 02):** `scripts/capture_portals.mjs` captured the public homepages once, on 17 Dec 2026, at 3840×2160. There was no login and nothing was submitted. Element boxes and text are in `footage/portals/portals.json`.
  - Aaple Sarkar (grievances.maharashtra.gov.in) states: "If your grievance is not resolved within 21 days. As per Section-B, Sr No-6 of Govt Resolution dated August 24, 2016 you can call concerned Nodal Officer". It also says a token number is generated on submission and the grievance is addressed "within a period of 21 working days". `verify_claims.py` checks the 21-day figure and the GR citation against this captured text.
  - The film presents the 21-day window as **one state portal's published timeline**. It doesn't say any portal deletes or ignores complaints, and it doesn't tie the window to Morbi or Gujarat.
  - CPGRAMS (pgportal.gov.in): only the header wordmark is shown. Its 21-day maximum (DARPG OM, 23 Aug 2024) postdates 2022, so it isn't cited.
  - SWAGAT (Gujarat) is shown **by name only**. Its site serves a CAPTCHA to automated browsers, and no disposal period could be verified.
  - Every ticket, token and status is an **ILLUSTRATIVE** card in DaraarVec's own design, with IDs `ILLUS-000n`, never a portal's format. The ticket texts are rows of the synthetic dataset. Crops show portal identity and published text only, never people. A "NO ENDORSEMENT" label stays on screen.
  - Nothing claims that Morbi citizens filed these complaints on any particular portal.
- **Historical facts used:** the collapse on 30 Oct 2022 at about 18:30 IST and the 135 lives lost.
- **Not used:** BharatGen's MTEB score. It isn't in the repository, so it was left out rather than guessed.
- **Footage:** unaltered Chromium screencast frames (3840×2160) of the running app. The only changes are virtual camera crops and zooms (`assets/edl.json`) and the labelled overlays.

## Rebuild

```bash
cd video && npm install
# 1. data + footage (needs the app): API on :8001 with current calibration, UI build served on :5180
(cd .. && .venv/bin/uvicorn server.app:app --port 8001) &
(cd ../web && npx vite build --outDir ../video/footage/_appbuild --emptyOutDir) && node scripts/serve_app.mjs &
for e in meta eval replay presets; do curl -s localhost:8001/api/$e > assets/data/$e.json; done
node scripts/capture.mjs                    # all shots; or name some: node scripts/capture.mjs replay eval
node scripts/capture_portals.mjs            # public portal homepages (read-only; then copy the PNGs used to public/portals/)
# 2. everything else
./scripts/render.sh
```

Supporting scripts:
- `scripts/sheet_range.mjs` and `scripts/review_sheet.sh` make the contact sheets used for picking in-points and for review.
- `npm run studio` opens Remotion Studio.

## Voiceover

`audio/vo_lines/vo1..11.wav` are generated with **ElevenLabs** (`Nishant - Professional Indian English`, voice ID `j33FKwn3yd055HQ1DQKY`, model `eleven_v4_turbo`) via `scripts/make_elevenlabs_vo.py` (reads `ELEVENLABS_API_KEY` from the environment or `video/.env`). The temporary macOS `say` (Rishi, en-IN) guide tracks from `scripts/make_temp_vo.sh` are backed up in `audio/vo_lines_say/`. The film also works without sound, because all the text is on screen. To regenerate or replace lines, pick one of the two options below, then run `../.venv/bin/python scripts/mix.py` and render:
- Overwrite the nine line files, which are placed at the start times in `assets/vo_cues.json`.
- Or drop in one full-length `audio/vo.wav` and set `"full_track": true` in that file.

| line | starts | slot |
|---|---|---|
| "October 30th, 2022. Morbi, Gujarat. A suspension bridge collapsed. 135 lives were lost." | 0.7 s | ≤ 9 s |
| "Citizens do report what they see. On public grievance portals, every warning becomes a ticket." | 9.9 s | ≤ 8 s |
| "But a ticket has its own lifecycle. The structural risk doesn't wait." | 18.4 s | ≤ 5.5 s |
| "The data existed. The connection didn't." | 25.2 s | ≤ 4.5 s |
| "The warnings were never silent. They were just never connected." | 30.1 s | ≤ 3.9 s (silence at 34.0 s) |
| "Introducing DaraarVec. It doesn't replace these platforms. It connects the warnings they already hold." | 34.5 s | ≤ 7 s |
| "Powered by BharatGen Param 2 Embedding, it connects citizen reports across languages, and turns fragmented grievances into actionable infrastructure intelligence." | 43.1 s | ≤ 10.6 s |
| "Not just an AI concept. A system built to be measured." | 54.3 s | ≤ 9 s |
| "We replay the evidence to explore earlier intervention, alongside India's existing grievance systems." | 64.4 s | ≤ 7 s |
| "A world built to see what others miss." | 78.4 s | ≤ 3.6 s (silence at 82.3 s) |
| "Made in the world of Arva. We build what connects what's next." | 83.2 s | ≤ 4.8 s |

## Credits and licences

- **Map data:** © OpenStreetMap contributors (ODbL), credited on screen.
- **Portal stills:** public homepages of Aaple Sarkar (Government of Maharashtra) and CPGRAMS (DARPG, Government of India), shown as captured and dated evidence. No endorsement is implied, and the film says so on screen.
- **Score and sound design:** original, synthesized in `scripts/build_score.py`; no samples.
- **Fonts:** Anton, Archivo, JetBrains Mono and Noto, all under the SIL OFL.
- **Photo:** none in the cut. `assets/photo/candidates/` holds four CC BY 3.0 Wikimedia Commons photos (Camaal Mustafa Sikander, 2008) for review only. They are 800×500, and the side-view photo shows the operator's signage.
