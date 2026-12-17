"""Generate audio/vo_lines/vo1..9.wav with ElevenLabs.
Reads ELEVENLABS_API_KEY from env or .env in the current directory.
Optional env vars:
  ELEVEN_VOICE_ID (default j33FKwn3yd055HQ1DQKY - Nishant)
  ELEVEN_MODEL    (default eleven_v4_turbo)
  STABILITY       (default 0.30)
  SPEED           (e.g. 1.08)
  ONLY            (e.g. 3,5 to regenerate selected lines)
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import wave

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
    "A world built to see what others miss.",
    "Made in the world of Arva. We build what connects what's next.",
]
MAX = [9.0, 8.0, 5.5, 4.5, 3.9, 7.0, 10.5, 9.0, 7.0, 3.6, 4.8]


def load_api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("ELEVENLABS_API_KEY="):
                    val = s.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    sys.exit("ELEVENLABS_API_KEY not found in environment or .env")


def trim(pcm: bytes, sr: int, thresh: int = 300, pad_ms: int = 60) -> bytes:
    """Strip leading/trailing silence so the cue time is when the voice actually starts."""
    n = len(pcm) // 2
    if n == 0:
        return pcm
    s = struct.unpack(f"<{n}h", pcm)
    i = next((k for k in range(n) if abs(s[k]) > thresh), 0)
    j = next((k for k in range(n - 1, -1, -1) if abs(s[k]) > thresh), n - 1)
    pad = int(sr * pad_ms / 1000)
    i, j = max(0, i - pad), min(n, j + pad)
    return pcm[2 * i : 2 * j]


def mp3_to_pcm48k(mp3_bytes: bytes) -> tuple[bytes, int]:
    comp_dir = os.path.join("node_modules", "@remotion", "compositor-darwin-arm64")
    ffmpeg = os.path.join(comp_dir, "ffmpeg")
    env = os.environ.copy()
    env["DYLD_LIBRARY_PATH"] = comp_dir
    with tempfile.TemporaryDirectory() as tmp:
        in_mp3 = os.path.join(tmp, "in.mp3")
        out_wav = os.path.join(tmp, "out.wav")
        with open(in_mp3, "wb") as f:
            f.write(mp3_bytes)
        subprocess.run(
            [ffmpeg, "-y", "-i", in_mp3, "-ac", "1", "-ar", "48000", "-sample_fmt", "s16", out_wav],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(out_wav, "rb") as w:
            return w.readframes(w.getnframes()), w.getframerate()


def tts_request(key: str, voice: str, payload: dict, output_format: str) -> bytes:
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format={output_format}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as r:
        return r.read()


def synthesize_line(key: str, voice: str, model: str, settings: dict, idx: int) -> tuple[bytes, int]:
    text = LINES[idx - 1]
    base_payload = {
        "text": text,
        "model_id": model,
        "voice_settings": settings,
    }
    ctx_payload = dict(base_payload)
    if idx > 1:
        ctx_payload["previous_text"] = LINES[idx - 2]
    if idx < len(LINES):
        ctx_payload["next_text"] = LINES[idx]

    for payload in (ctx_payload, base_payload):
        try:
            pcm = tts_request(key, voice, payload, "pcm_44100")
            return pcm, 44100
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code in (400, 403, 422) and ("pcm" in body.lower() or "output_format" in body.lower() or "tier" in body.lower()):
                mp3 = tts_request(key, voice, payload, "mp3_44100_128")
                return mp3_to_pcm48k(mp3)
            if payload is ctx_payload and ("previous_text" in body or "next_text" in body or e.code in (400, 422)):
                continue
            raise RuntimeError(f"ElevenLabs API error ({e.code}) on vo{idx}: {body}") from e
    raise RuntimeError(f"Failed to synthesize vo{idx}")


def main() -> None:
    key = load_api_key()
    voice = os.environ.get("ELEVEN_VOICE_ID", "j33FKwn3yd055HQ1DQKY")
    model = os.environ.get("ELEVEN_MODEL", "eleven_v4_turbo")
    only = {int(x) for x in os.environ.get("ONLY", "").split(",") if x.strip()}
    settings: dict[str, object] = {
        "stability": float(os.environ.get("STABILITY", "0.30")),
        "similarity_boost": 0.80,
        "use_speaker_boost": True,
    }
    if os.environ.get("SPEED"):
        settings["speed"] = float(os.environ["SPEED"])

    os.makedirs("audio/vo_lines", exist_ok=True)
    report = []
    for idx in range(1, len(LINES) + 1):
        if only and idx not in only:
            continue
        raw_pcm, sr = synthesize_line(key, voice, model, settings, idx)
        pcm = trim(raw_pcm, sr)
        with wave.open(f"audio/vo_lines/vo{idx}.wav", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm)
        dur = len(pcm) / 2 / sr
        report.append((idx, dur, MAX[idx - 1]))
        status = "OK" if dur <= MAX[idx - 1] else "TOO LONG"
        print(f"vo{idx}: {dur:.2f}s (max {MAX[idx - 1]}s) {status}")

    if any(d > m for _, d, m in report):
        sys.exit("Some lines are too long: regenerate them with ONLY=<n> SPEED=1.08..1.15, or ask the user.")


if __name__ == "__main__":
    main()
