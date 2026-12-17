#!/bin/zsh
# Full rebuild of the film from sources. Footage capture is separate (needs the app running) — see README.
set -e
cd "${0:A:h}/.."
PY=../.venv/bin/python
python3 scripts/extract_data.py >/dev/null      # numbers + report texts → assets/film_data.json
node scripts/build_footage.mjs                   # EDL → public/footage (hard links to real screencast frames)
$PY scripts/build_score.py                       # original score + SFX
$PY scripts/mix.py                               # + voiceover → public/audio/mix.wav
$PY scripts/verify_claims.py | tail -1       # every on-screen number sourced
npx remotion render compositions/index.ts Film renders/daraarvec_film_v2_reported.mp4 --codec=h264 --crf=16 --audio-codec=aac --audio-bitrate=320k
