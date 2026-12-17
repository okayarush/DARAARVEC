# Voiceover handoff: replace the temporary `say` voice with ElevenLabs

You are replacing the **temporary voiceover** in a finished 77.7 s product film with an ElevenLabs voice. You only change the voice. Do not change the picture, the timeline, the music or the wording of any line.

Work from `video/`, which is its own Remotion project, separate from the app in the parent directory. All paths below are relative to `video/`.

---

## 1. How the voiceover works now

- There are 9 separate line files, `audio/vo_lines/vo1.wav … vo9.wav`. `scripts/make_temp_vo.sh` made them with macOS `say -v Rishi`.
- `assets/vo_cues.json` gives each line's **start time in seconds**: line *i* starts at `cues[i-1]`.
- `scripts/mix.py` places each line at its cue and ducks the music under the voice. It then writes `audio/mix.wav` and copies it to `public/audio/mix.wav`, which the film plays.
- `mix.py` reads **16-bit PCM WAV** only and asserts this. Mono or stereo both work. Any sample rate works, because it resamples to 48 kHz, but **48 kHz or 44.1 kHz 16-bit is preferred**.

You don't need to edit `mix.py` or any composition.

## 2. The script: exact text, cue and maximum length

The **"spoken text"** column is what to send to ElevenLabs. It uses phonetic spellings, so speak it as written. The **max length** is a hard limit: a line that runs over talks across the next line or a scene change.

| file | cue (s) | max length | spoken text |
|---|---|---|---|
| vo1 | 0.7 | 9.0 s | October thirtieth, twenty twenty-two. Morbi, Gujarat. A suspension bridge collapsed. One hundred and thirty-five lives were lost. |
| vo2 | 9.9 | 8.0 s | Citizens do report what they see. On public grievance portals, every warning becomes a ticket. |
| vo3 | 18.4 | 5.5 s | But a ticket has its own lifecycle. The structural risk doesn't wait. |
| vo4 | 25.2 | 4.5 s | The data existed. The connection didn't. |
| vo5 | 30.1 | **3.9 s** | The warnings were never silent. They were just never connected. |
| vo6 | 34.5 | 7.0 s | Introducing Daraar-Vec. It doesn't replace these platforms. It connects the warnings they already hold. |
| vo7 | 43.1 | **10.5 s** | Powered by BharatGen Param 2 Embedding, it connects citizen reports across languages, and turns fragmented grievances into actionable infrastructure intelligence. |
| vo8 | 54.3 | 9.0 s | Not just an AI concept. A system built to be measured. |
| vo9 | 64.4 | 7.0 s | We replay the evidence to explore earlier intervention, alongside India's existing grievance systems. |

**The tight lines are vo5 and vo7.**
- **vo5:** the film cuts to 6 frames of total silence at 34.0 s, before the logo reveal, so this line must finish by then.
- **vo7:** the next act, with its own music hit, starts at 53.67 s.

**Pronunciation:**
- **DaraarVec:** "da-RAAR-vek", from the Hindi/Gujarati *darār*, "crack". Spell it `Daraar-Vec` in the text, as in the table.
- **BharatGen:** "BHA-rat-jen".
- **Param 2:** "PUH-rum two".
- **Morbi:** "MOR-bee".

**Tone:** calm, documentary and restrained. Lines 1–5 are about a real disaster in which 135 people died, so no hype and no "trailer voice". Lines 6–9 can lift slightly. An Indian-English voice suits the subject, but the choice is the user's.

**Wording rules:** the film is reviewed for factual accuracy, and every line matches text or claims shown on screen. **Do not reword, add or drop words.** If a line doesn't fit its slot, fix the delivery (speed), not the words. If a line truly can't fit, stop and ask the user.

## 3. Generate the lines

Prerequisites, from the user:
- An ElevenLabs API key, exported as `ELEVENLABS_API_KEY`. Never write the key into any file.
- A `voice_id`. Ask the user which voice to use; if they have none in mind, list the voices with `GET https://api.elevenlabs.io/v1/voices` and let them choose.
- Model: a current multilingual TTS model (for example `eleven_multilingual_v2`). Check the ElevenLabs docs for current model ids and `output_format` values.

Before generating, back up the temporary voice so it can be restored:

```bash
cd video
mkdir -p audio/vo_lines_say && cp audio/vo_lines/vo*.wav audio/vo_lines_say/
```

Then save this as `scripts/make_elevenlabs_vo.py`. It uses the Python standard library only. Run it with the project venv: `../.venv/bin/python scripts/make_elevenlabs_vo.py`.

```python
"""Generate audio/vo_lines/vo1..9.wav with ElevenLabs. Needs ELEVENLABS_API_KEY and ELEVEN_VOICE_ID in the env.
Optional: ELEVEN_MODEL (default eleven_multilingual_v2), ONLY=3,5 to regenerate selected lines, SPEED (e.g. 1.05)."""
import json, os, struct, sys, urllib.request, wave

LINES = [
    "October thirtieth, twenty twenty-two. Morbi, Gujarat. A suspension bridge collapsed. One hundred and thirty-five lives were lost.",
    "Citizens do report what they see. On public grievance portals, every warning becomes a ticket.",
    "But a ticket has its own lifecycle. The structural risk doesn't wait.",
    "The data existed. The connection didn't.",
    "The warnings were never silent. They were just never connected.",
    "Introducing Daraar-Vec. It doesn't replace these platforms. It connects the warnings they already hold.",
    "Powered by BharatGen Param 2 Embedding, it connects citizen reports across languages, and turns fragmented grievances into actionable infrastructure intelligence.",
    "Not just an AI concept. A system built to be measured.",
    "We replay the evidence to explore earlier intervention, alongside India's existing grievance systems.",
]
MAX = [9.0, 8.0, 5.5, 4.5, 3.9, 7.0, 10.5, 9.0, 7.0]
SR = 44100                                   # request raw 16-bit PCM at this rate and wrap it in a WAV ourselves

key, voice = os.environ["ELEVENLABS_API_KEY"], os.environ["ELEVEN_VOICE_ID"]
model = os.environ.get("ELEVEN_MODEL", "eleven_multilingual_v2")
only = {int(x) for x in os.environ.get("ONLY", "").split(",") if x}
settings = {"stability": 0.55, "similarity_boost": 0.75, "style": 0.15, "use_speaker_boost": True}
if os.environ.get("SPEED"):
    settings["speed"] = float(os.environ["SPEED"])


def trim(pcm: bytes, thresh=300, pad_ms=60) -> bytes:
    """Strip leading/trailing silence so the cue time is when the voice actually starts."""
    n = len(pcm) // 2
    s = struct.unpack(f"<{n}h", pcm)
    i = next((k for k in range(n) if abs(s[k]) > thresh), 0)
    j = next((k for k in range(n - 1, -1, -1) if abs(s[k]) > thresh), n - 1)
    pad = int(SR * pad_ms / 1000)
    i, j = max(0, i - pad), min(n, j + pad)
    return pcm[2 * i:2 * j]


os.makedirs("audio/vo_lines", exist_ok=True)
report = []
for idx, text in enumerate(LINES, 1):
    if only and idx not in only:
        continue
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_{SR}",
        data=json.dumps({"text": text, "model_id": model, "voice_settings": settings}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as r:
        pcm = trim(r.read())
    with wave.open(f"audio/vo_lines/vo{idx}.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
    dur = len(pcm) / 2 / SR
    report.append((idx, dur, MAX[idx - 1]))
    print(f"vo{idx}: {dur:.2f}s (max {MAX[idx - 1]}s) {'OK' if dur <= MAX[idx - 1] else 'TOO LONG'}")

if any(d > m for _, d, m in report):
    sys.exit("Some lines are too long: regenerate them with ONLY=<n> SPEED=1.05..1.15, or ask the user.")
```

Example:

```bash
export ELEVENLABS_API_KEY=...   # from the user; never commit or write to a file
export ELEVEN_VOICE_ID=...      # the user's chosen voice
../.venv/bin/python scripts/make_elevenlabs_vo.py
# fix a long line:   ONLY=5 SPEED=1.1 ../.venv/bin/python scripts/make_elevenlabs_vo.py
```

If the API rejects `pcm_44100`, which depends on the plan, either use another `pcm_*` rate and set `SR` to match, or ask for an MP3 and convert it to 16-bit WAV. Remotion's bundled ffmpeg can do the conversion:

```bash
D=node_modules/@remotion/compositor-darwin-arm64
DYLD_LIBRARY_PATH=$D $D/ffmpeg -y -i in.mp3 -ac 1 -ar 48000 -sample_fmt s16 audio/vo_lines/vo1.wav
```

## 4. Mix and render

```bash
../.venv/bin/python scripts/mix.py         # prints peak / RMS / duration (must say 77.667s)
npx remotion render compositions/index.ts Film renders/daraarvec_film_v3_elevenlabs.mp4 \
  --codec=h264 --crf=16 --audio-codec=aac --audio-bitrate=320k
```

- Render to a **new file name**. Keep `renders/daraarvec_film_v2_reported.mp4`, the say-voice cut, and `renders/daraarvec_film_final.mp4`, the old 60 s cut.
- The render takes several minutes. Run it in the background if your tool allows.
- Don't run `scripts/render.sh` for this. It rebuilds data and footage that haven't changed. It also regenerates the score, which is harmless, but isn't needed.

**Optional, small timing nudges:** if a line sounds early or late against the picture, adjust its value in `assets/vo_cues.json` by at most ±0.3 s. Then re-run `mix.py` and render again. Keep the end-of-line limits in section 2: vo5 must end by 34.0 s and vo7 by 53.6 s.

## 5. Verify before handing back

1. Every line printed `OK` (≤ max length).
2. `mix.py` reported a duration of `77.667s`.
3. Probe the render. Expect h264 1920×1080, `nb_frames=2330`, AAC 48 kHz stereo, duration ≈ 77.67 s:
   ```bash
   D=node_modules/@remotion/compositor-darwin-arm64
   DYLD_LIBRARY_PATH=$D $D/ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,sample_rate,channels -show_entries format=duration -of compact renders/daraarvec_film_v3_elevenlabs.mp4
   ```
4. Listen or spot-check:
   - "DaraarVec" is pronounced correctly in vo6.
   - Nothing overlaps around 34.0 s; the silence before the logo must be clean.
5. Update the voiceover section of `README.md`: the voice is now ElevenLabs (name the voice and model), and the `say` files are backed up in `audio/vo_lines_say/`. Don't put the API key anywhere.

**To roll back:** `cp audio/vo_lines_say/vo*.wav audio/vo_lines/ && ../.venv/bin/python scripts/mix.py`, then render again.

## Things you must not do

- Change line wording, add lines, or add claims, numbers or names.
- Edit `compositions/`, `assets/timeline.json`, `assets/film_data.json`, or anything outside `video/`.
- Overwrite the existing renders.
- Store or print the API key in files, logs or the README.
