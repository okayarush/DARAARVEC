"""Mixes audio/score.wav + audio/sfx.wav + voiceover → audio/mix.wav (48 kHz stereo, exactly the film length).

Voiceover: either audio/vo_lines/vo1..N.wav placed at assets/vo_cues.json offsets (default; the temporary macOS
voice from scripts/make_temp_vo.sh), or one full-length audio/vo.wav when vo_cues.json has "full_track": true.
The music is ducked ~7 dB under the voice. Also writes audio/vo.wav (the placed VO alone) for reference.
Run: ../.venv/bin/python scripts/mix.py   (needs only NumPy)
"""
import json
import os
import wave

import numpy as np

SR = 48000
TL = json.load(open("assets/timeline.json"))
N = int(TL["total"] / TL["fps"] * SR)


def read(path):
    with wave.open(path) as w:
        assert w.getsampwidth() == 2, path
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768
        x = x.reshape(-1, w.getnchannels()).T
        if w.getframerate() != SR:                       # linear resample (only for user-supplied VO)
            n = int(x.shape[1] * SR / w.getframerate())
            x = np.stack([np.interp(np.linspace(0, x.shape[1] - 1, n), np.arange(x.shape[1]), c) for c in x])
    return np.vstack([x, x]) if x.shape[0] == 1 else x[:2]


def fit(x):
    out = np.zeros((2, N)); out[:, :min(N, x.shape[1])] = x[:, :N]; return out


score, sfx = fit(read("audio/score.wav")), fit(read("audio/sfx.wav"))
cues = json.load(open("assets/vo_cues.json"))
vo = np.zeros((2, N))
if cues.get("full_track"):
    vo = fit(read("audio/vo.wav"))
else:
    for i, c in enumerate(cues["cues"], 1):
        p = f"audio/vo_lines/vo{i}.wav"
        if os.path.exists(p):
            x = read(p); a = int(c * SR); L = min(N - a, x.shape[1]); vo[:, a:a + L] += x[:, :L]
vo_peak = np.abs(vo).max()
if vo_peak > 0:
    vo = vo / vo_peak * 0.9

# sidechain-style ducking: smoothed VO envelope → gain on music
envv = np.abs(vo).max(0)
k = int(0.12 * SR); envv = np.convolve(envv, np.ones(k) / k, "same")
duck = 1 - 0.55 * np.clip(envv / 0.08, 0, 1)
mix = score * duck * 0.85 + sfx * 0.8 + vo * 0.95
mix = mix / max(1e-9, np.abs(mix).max()) * 0.95            # peak -0.45 dBFS
rms = np.sqrt((mix ** 2).mean())
print(f"mix peak {np.abs(mix).max():.3f}  rms {20 * np.log10(rms):.1f} dBFS  duration {mix.shape[1] / SR:.3f}s")


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())


write("audio/mix.wav", mix)
if not cues.get("full_track"):
    write("audio/vo.wav", vo)
os.makedirs("public/audio", exist_ok=True)
import shutil
shutil.copyfile("audio/mix.wav", "public/audio/mix.wav")
print("wrote audio/mix.wav (+ public/audio/mix.wav for Remotion)")
