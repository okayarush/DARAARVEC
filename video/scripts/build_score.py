"""Original score + sound design for the DaraarVec film, synthesized from scratch with NumPy (no samples, no third-party audio).

Writes audio/score.wav (music) and audio/sfx.wav (hits, ticks, risers) — 48 kHz stereo, full film length, frame-locked to
assets/timeline.json. Run: python3 scripts/build_score.py
"""
import json
import wave

import numpy as np

SR = 48000
TL = json.load(open("assets/timeline.json"))
FPS = TL["fps"]
N = int(TL["total"] / FPS * SR)
rng = np.random.default_rng(30_10_2022)
f2s = lambda f: f / FPS                                  # frame → seconds
s2i = lambda s: int(round(s * SR))                       # seconds → sample index
t = np.arange(N) / SR


def lp(x, fc):
    """One-pole low-pass (fc may be an array for sweeps)."""
    a = np.exp(-2 * np.pi * np.broadcast_to(fc, x.shape) / SR)
    y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):                               # fine for a 60 s offline render
        acc = (1 - a[i]) * x[i] + a[i] * acc; y[i] = acc
    return y


def lp_fast(x, fc):
    """Static one-pole low-pass as an FFT convolution with its (truncated) impulse response."""
    a = np.exp(-2 * np.pi * fc / SR)
    K = int(np.ceil(np.log(1e-6) / np.log(a))) + 1
    h = (1 - a) * a ** np.arange(K)
    n = len(x) + K - 1; nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(h, nf), nf)[:len(x)]


def env(start, attack, hold, release, n=N):
    e = np.zeros(n); a, h, r = s2i(start), s2i(start + attack), s2i(start + attack + hold)
    end = min(n, s2i(start + attack + hold + release))
    if h > a: e[a:h] = np.linspace(0, 1, h - a) ** 2
    e[h:r] = 1
    if end > r: e[r:end] = np.linspace(1, 0, end - r) ** 1.6
    return e


def note(freq, start, dur, amp=1.0, attack=0.02, release=None, kind="sine", n=N):
    out = np.zeros(n); a = s2i(start); L = min(n - a, s2i(dur))
    if L <= 0: return out
    tt = np.arange(L) / SR
    if kind == "sine":
        w = np.sin(2 * np.pi * freq * tt)
    elif kind == "warm":   # soft additive saw, 6 partials, slight detune
        w = sum(np.sin(2 * np.pi * freq * k * tt * (1 + 0.0007 * k)) / k ** 1.4 for k in range(1, 7))
    elif kind == "bell":
        w = np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * freq * 2.76 * tt) * np.exp(-tt * 6)
    rel = release if release is not None else dur * 0.6
    e = np.minimum(1, tt / max(attack, 1e-3)) * np.where(tt > dur - rel, np.clip((dur - tt) / rel, 0, 1), 1)
    out[a:a + L] = w * e * amp
    return out


hz = lambda m: 440 * 2 ** ((m - 69) / 12)                 # MIDI → Hz

music = np.zeros((2, N)); sfx = np.zeros((2, N))
A = {k: (f2s(v[0]), f2s(v[1])) for k, v in TL["acts"].items()}


def add(buf, x, pan=0.0, gain=1.0):
    buf[0] += x * gain * np.sqrt(0.5 * (1 - pan)); buf[1] += x * gain * np.sqrt(0.5 * (1 + pan))


# ---------------------------------------------------------------- 01 TRAGEDY: near silence, 40 Hz room tone, one low swell
noise = rng.standard_normal(N)
room = lp_fast(noise, 180) * 0.5
room_env = env(0.0, 3.0, A["tragedy"][1] - 1.0, 1.0)
add(music, room * room_env * 0.05, -0.2); add(music, room[::-1] * room_env * 0.05, 0.2)
add(music, np.sin(2 * np.pi * 40 * t) * env(0.5, 4, 3.0, 2.5) * 0.10)
swell = note(hz(38), 4.0, 6.0, 0.10, attack=3.0, release=2.5, kind="warm") + note(hz(45), 4.2, 5.8, 0.06, attack=3.0, release=2.5, kind="warm")
add(music, lp_fast(swell, 500))
# nothing on "135": a deliberate gap — the swell releases just before the card
lost = f2s(TL["tragedy"]["lost"])
_a, _b = s2i(lost - 0.3), s2i(lost + 1.6)
music[:, _a:_b] *= np.linspace(1, 0.25, _b - _a)[None, :]

# ---------------------------------------------------------------- 02 REPORTED: restrained drone; stamps on each illustrative
# token/acknowledgement; one tick per day on the 21-day ruler (frame-locked to the on-screen marker); a low rumble that grows
# with the structural-risk line; dry grains as the wall of tickets lands; one muted accent when they resolve to one asset.
Q = TL["reported"]; q0, q1 = A["reported"]
drone_q = note(hz(38), q0, q1 - q0 + 0.4, 0.07, attack=3, release=0.6, kind="warm") + note(hz(45), q0 + 4, q1 - q0 - 3.6, 0.035, attack=4, release=0.6, kind="warm")
add(music, lp_fast(drone_q, 600))


def stamp(sec, pan=0.0, g=1.0):
    th = note(hz(33), sec, 0.18, 0.32 * g, attack=0.002, release=0.16)
    sn = lp_fast(rng.standard_normal(N), 2500) * env(sec, 0.001, 0.012, 0.07) * 0.22 * g
    add(sfx, th + sn, pan)


stamp(f2s(Q["token"]))
for k, fr in enumerate(Q["acks"]):
    stamp(f2s(fr), (k - 1) * 0.5, 0.8)
add(sfx, note(hz(28), f2s(Q["split"]), 1.1, 0.22, attack=0.004, release=0.9), 0)          # the desks separate


def bez(x1, y1, x2, y2):
    """CSS cubic-bezier easing y(x), as Remotion's Easing.bezier (Newton-free: dense sampling + interp)."""
    u = np.linspace(0, 1, 4001)
    bx = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u ** 2 * x2 + u ** 3
    by = 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3
    return lambda x: np.interp(x, bx, by)


eio = bez(0.65, 0, 0.35, 1)
xs = np.linspace(0, 1, 2001); days = eio(xs) * 21
for d in range(0, 22):
    sec = f2s(Q["dayStart"] + np.interp(d, days, xs) * (Q["dayEnd"] - Q["dayStart"]))
    big = d % 7 == 0
    add(sfx, note(2000 if big else 2600, sec, 0.035, 0.16 if big else 0.09, attack=0.001, release=0.03) + note(1000, sec, 0.05, 0.06, attack=0.001, release=0.04), 0.25 if d % 2 else -0.25)
add(sfx, note(hz(76), f2s(Q["dayEnd"]), 0.9, 0.05, kind="bell"), 0.2)                    # day 21
c0, c1 = f2s(Q["shot3"] + 20), f2s(Q["shot4"] - 8)
rum = lp_fast(rng.standard_normal(N), 90) * env(c0, c1 - c0, 0.0, 0.5) ** 1.5 * 0.9
add(music, rum, 0)
for i in range(54):                                                                       # tickets land
    st = f2s(Q["shot4"] + (i * 7) % 27)
    add(sfx, lp_fast(rng.standard_normal(N), rng.uniform(1500, 3500)) * env(st, 0.001, 0.01, 0.05) * 0.05, rng.uniform(-0.8, 0.8))
add(sfx, note(hz(62), f2s(Q["sameAsset"]), 1.4, 0.05, kind="bell") + note(hz(69), f2s(Q["sameAsset"]) + 0.05, 1.2, 0.04, kind="bell"), 0)
add(sfx, note(hz(31), f2s(Q["say1"]), 1.0, 0.2, attack=0.003, release=0.8))
for k in ("say2", "say3b", "say4b"):
    add(sfx, note(hz(31), f2s(Q[k]), 0.9, 0.16, attack=0.003, release=0.7))

# ---------------------------------------------------------------- 03 REVEAL: riser → 6-frame silence → sub impact + chord
R = TL["reveal"]; r0, rimp = f2s(R["lineStart"]) - 1.5, f2s(R["impact"])
L = s2i(f2s(R["silenceFrom"])) - s2i(r0)
sweep = np.zeros(N); seg = rng.standard_normal(L) * np.linspace(0, 1, L) ** 2.5
fc = np.linspace(300, 7000, L)
sweep[s2i(r0):s2i(r0) + L] = lp(seg, fc) * 0.35
add(sfx, sweep, 0.0)
rise = np.zeros(N); tt = np.arange(L) / SR
rise[s2i(r0):s2i(r0) + L] = np.sin(2 * np.pi * np.cumsum(np.linspace(110, 440, L)) / SR) * np.linspace(0, 0.12, L)
add(music, rise)
music[:, s2i(f2s(R["silenceFrom"])):s2i(rimp)] = 0; sfx[:, s2i(f2s(R["silenceFrom"])):s2i(rimp)] = 0
imp = np.zeros(N); Li = s2i(2.6); ti = np.arange(Li) / SR
imp[s2i(rimp):s2i(rimp) + Li] = np.sin(2 * np.pi * (38 + 60 * np.exp(-ti * 9)) * ti) * np.exp(-ti * 1.6) * 0.75
click = lp_fast(rng.standard_normal(N), 4000) * env(rimp, 0.001, 0.005, 0.06) * 0.5
add(sfx, imp); add(sfx, click)
add(sfx, note(hz(31), f2s(R["finalLine2"]), 1.0, 0.18, attack=0.003, release=0.8))       # "never connected"
for m, p in ((50, -0.3), (57, 0.3), (62, -0.1), (64, 0.15), (69, 0.0)):    # Dm(add9) bloom
    add(music, lp_fast(note(hz(m), rimp, A["reveal"][1] - rimp + 0.8, 0.055, attack=0.08, release=1.6, kind="warm"), 2200), p)

# ---------------------------------------------------------------- 04 PRODUCT: 96 bpm pulse, soft UI ticks on every real cut
p0, p1 = A["product"]; beat = 60 / 96
b = p0
bass_seq = [38, 38, 41, 43]
i = 0
while b < p1 - 0.05:
    add(music, note(hz(bass_seq[(i // 4) % 4]), b, beat * 0.9, 0.16, attack=0.005, release=beat * 0.6, kind="warm"), 0)
    add(music, lp_fast(rng.standard_normal(N), 6000) * env(b + beat / 2, 0.001, 0.01, 0.05) * 0.05, 0.4)  # off-beat hat
    b += beat; i += 1
pad_p = sum(note(hz(m), p0, p1 - p0 + 0.3, 0.03, attack=1.5, release=0.5, kind="warm") for m in (50, 57, 60, 65))
add(music, lp_fast(pad_p, 1800))
for _, fr in TL["product"][1:]:
    add(sfx, note(3200, f2s(fr), 0.04, 0.10, attack=0.001, release=0.035) + lp_fast(rng.standard_normal(N), 5000) * env(f2s(fr), 0.001, 0.004, 0.03) * 0.2, 0.2)
lab_call = f2s(TL["product"][0][1]) + 1.3                 # the live Param 2 call — a small rising "processing" chirp
add(sfx, note(880, lab_call, 0.08, 0.06, kind="bell") + note(1320, lab_call + 0.08, 0.1, 0.05, kind="bell"), -0.2)

# ---------------------------------------------------------------- 05 PROOF: music turns confident (F major colour), clean ticks on counter settle
P = TL["proof"]; s0, s1 = A["proof"]
for m, p in ((41, 0), (53, -0.2), (57, 0.2), (60, -0.1), (64, 0.1), (69, 0)):
    add(music, lp_fast(note(hz(m), s0, (s1 - s0) * 0.55, 0.045, attack=0.4, release=1.2, kind="warm"), 2600), p)
for m, p in ((46, 0), (58, -0.2), (62, 0.2), (65, -0.1), (69, 0.1)):
    add(music, lp_fast(note(hz(m), s0 + (s1 - s0) * 0.5, (s1 - s0) * 0.55, 0.045, attack=0.5, release=1.2, kind="warm"), 2600), p)
b = s0
while b < s1:
    add(music, note(hz(41 if b < s0 + 5 else 46), b, beat * 0.9, 0.12, attack=0.005, release=beat * 0.6, kind="warm"))
    b += beat
for fr in P["counters"] + [P["matrix"], P["insert"]]:
    add(sfx, note(1760, f2s(fr) + 0.5, 0.25, 0.07, kind="bell"), 0.1)
add(sfx, note(hz(29), f2s(P["title"]), 0.9, 0.25, attack=0.003, release=0.8), 0)

# ---------------------------------------------------------------- 06 RETRO: thins to a pulse, then builds
e0, e1 = A["retro"]
b = e0
while b < e1:
    k = (b - e0) / (e1 - e0)
    add(music, note(hz(38), b, beat * 0.5, 0.08 + 0.1 * k, attack=0.004, release=beat * 0.4))
    b += beat
build = sum(note(hz(m), e0 + 3, e1 - e0 - 3 + 0.4, 0.03, attack=4.5, release=0.3, kind="warm") for m in (50, 57, 62, 65))
add(music, lp_fast(build, 2000))
add(sfx, note(3200, f2s(TL["retro"]["impl"]), 0.04, 0.10, attack=0.001, release=0.035), 0.2)

# ---------------------------------------------------------------- 07 MANIFESTO: drop, then full resolve + logo hit, decay to silence
M = TL["manifesto"]; m0 = A["manifesto"][0]
add(sfx, note(hz(31), f2s(M["line1"]), 1.2, 0.3, attack=0.003, release=1.0))
add(sfx, note(hz(31), f2s(M["line2"]), 1.2, 0.3, attack=0.003, release=1.0))
hit = f2s(M["wordmark"])
Li = s2i(3.0); ti = np.arange(Li) / SR; imp2 = np.zeros(N)
imp2[s2i(hit):s2i(hit) + Li] = np.sin(2 * np.pi * (36 + 50 * np.exp(-ti * 10)) * ti) * np.exp(-ti * 1.3) * 0.7
add(sfx, imp2)
end = f2s(M["black"])
for m, p in ((38, 0), (50, -0.25), (57, 0.25), (62, -0.1), (66, 0.1), (69, 0), (74, 0.3)):   # D major resolve
    add(music, lp_fast(note(hz(m), hit, end - hit, 0.05, attack=0.05, release=end - hit - 0.2, kind="warm"), 3000), p)
add(sfx, note(hz(86), hit, 2.5, 0.05, kind="bell"), 0.3)
music[:, s2i(end):] = 0; sfx[:, s2i(end):] = 0

# ---------------------------------------------------------------- 08 ARVA: architectural build → 6-frame silence → sub impact + Dmaj9 signature
AR = TL["arva"]; a0, a1 = A["arva"]; asil, aimp = f2s(AR["silenceFrom"]), f2s(AR["impact"])
drone_a = note(hz(38), a0, asil - a0, 0.075, attack=1.2, release=0.3, kind="warm") + note(hz(45), a0 + 0.5, asil - a0 - 0.5, 0.045, attack=1.4, release=0.3, kind="warm")
add(music, lp_fast(drone_a, 750))
for k, sec in enumerate(np.linspace(f2s(AR["threadStart"]), f2s(AR["pullbackStart"]) + 1.2, 6)):
    add(sfx, note(2400 + k * 240, sec, 0.032, 0.08, attack=0.001, release=0.028) + lp_fast(rng.standard_normal(N), 4500) * env(sec, 0.001, 0.003, 0.025) * 0.14, (-0.5 + k * 0.2))
La = s2i(asil) - s2i(a0 + 0.5)
if La > 0:
    sw_a = lp(rng.standard_normal(La) * np.linspace(0, 1, La) ** 2.2, np.linspace(240, 4200, La)) * 0.22
    riser_a = np.zeros(N); riser_a[s2i(a0 + 0.5):s2i(a0 + 0.5) + La] = sw_a
    add(sfx, riser_a, 0.0)
    rs_a = np.zeros(N); rs_a[s2i(a0 + 0.5):s2i(a0 + 0.5) + La] = np.sin(2 * np.pi * np.cumsum(np.linspace(110, 293.66, La)) / SR) * np.linspace(0, 0.09, La)
    add(music, rs_a)
music[:, s2i(asil):s2i(aimp)] = 0; sfx[:, s2i(asil):s2i(aimp)] = 0
La_imp = min(N - s2i(aimp), s2i(3.2)); ti_a = np.arange(La_imp) / SR; imp_a = np.zeros(N)
imp_a[s2i(aimp):s2i(aimp) + La_imp] = np.sin(2 * np.pi * (34 + 55 * np.exp(-ti_a * 8.5)) * ti_a) * np.exp(-ti_a * 1.4) * 0.78
add(sfx, imp_a)
add(sfx, lp_fast(rng.standard_normal(N), 3800) * env(aimp, 0.001, 0.005, 0.06) * 0.45)
chord_dur = a1 - aimp
for m, p in ((38, 0), (45, -0.2), (50, 0.2), (54, -0.1), (57, 0.1), (64, 0.0)):
    add(music, lp_fast(note(hz(m), aimp, chord_dur, 0.055, attack=0.06, release=max(1.0, chord_dur - 0.8), kind="warm"), 2400), p)
add(sfx, note(hz(81), aimp, 2.2, 0.055, kind="bell"), -0.15)
add(sfx, note(hz(86), aimp + 0.18, 2.8, 0.06, kind="bell"), 0.15)

# ---------------------------------------------------------------- write
def write(path, x, peak):
    x = x / max(1e-9, np.abs(x).max()) * peak
    fade = s2i(0.02); x[:, :fade] *= np.linspace(0, 1, fade); x[:, -fade:] *= np.linspace(1, 0, fade)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())
    print(path, x.shape[1] / SR, "s")


write("audio/score.wav", music, 0.6)
write("audio/sfx.wav", sfx, 0.7)
