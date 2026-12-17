#!/bin/zsh
# TEMPORARY timing-guide voiceover using macOS `say` (Rishi, en-IN). Replace audio/vo.wav with a real recording
# (48 kHz, lines starting at the offsets in assets/vo_cues.json), then run: python3 scripts/mix.py && npm run render
set -e
cd "${0:A:h}/.."
mkdir -p audio/vo_lines
VOICE=${VOICE:-Rishi}; RATE=${RATE:-175}
lines=(
  "October thirtieth, twenty twenty-two. Morbi, Gujarat. A suspension bridge collapsed. One hundred and thirty-five lives were lost."
  "Citizens do report what they see. On public grievance portals, every warning becomes a ticket."
  "But a ticket has its own lifecycle. The structural risk doesn't wait."
  "The data existed. The connection didn't."
  "The warnings were never silent. They were just never connected."
  "Introducing Daraar-Vec. It doesn't replace these platforms. It connects the warnings they already hold."
  "Powered by BharatGen Param 2 Embedding, it connects citizen reports across languages, and turns fragmented grievances into actionable infrastructure intelligence."
  "Not just an AI concept. A system built to be measured."
  "We replay the evidence to explore earlier intervention, alongside India's existing grievance systems."
)
i=1; for l in "${lines[@]}"; do
  say -v $VOICE -r $RATE -o audio/vo_lines/vo$i.wav --data-format=LEI16@48000 "$l"; i=$((i+1)); done
echo done
