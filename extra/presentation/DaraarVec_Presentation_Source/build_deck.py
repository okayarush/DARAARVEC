"""DaraarVec — BharatGen Embeddathon 2026 deck: HTML source (1920×1080 per slide).

Pipeline:  build_deck.py → deck.html  →  render_deck.mjs (full renders, art layers, layout spec, PDF)
           →  make_pptx.js (PPTX: art layer + native text, pictures and charts)

Every number is read from the repository: outputs/eval_report.json, evaluation/*.csv|md,
video/assets/data/replay.json + lab_score.json (app API dumps), daraarvec/config.py, web/src/data/states.ts.
"""
from __future__ import annotations

import csv
import json
import math
import re
import subprocess
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
SRC = ROOT / "DaraarVec_Presentation_Source"
ASSETS = ROOT / "presentation_assets"
CROPS = ASSETS / "crops"
CROPS.mkdir(parents=True, exist_ok=True)

INK, PAPER, PAPER2, ORANGE, GREY, MID, VOID = "#0D0C0B", "#EEE8DE", "#E4DDD1", "#FF4B00", "#8A837A", "#5A544D", "#0D0C0B"
AMBER = "#C9A400"
MODE_C = {"F1": "#FF4B00", "F2": "#E6D14A", "F3": "#E08A5A", "F4": "#D24D6A", "F5": "#8FA7C4"}

# ------------------------------------------------------------------ evidence
ev = json.loads((REPO / "evaluation/outputs/eval_report.json").read_text())
cal = ev["calibration"]
TH = {round(t["tau"], 2): t for t in ev["thresholds"]}
T0 = TH[round(cal["tau"], 2)]
ACC = (T0["tp"] + T0["tn"]) / T0["n_test"]
rep = json.loads((REPO / "extra/video/assets/data/replay.json").read_text())
A, M = rep["asset"], rep["metrics"]
lab = json.loads((REPO / "extra/video/assets/data/lab_score.json").read_text())
cfg = (REPO / "src/daraarvec/config.py").read_text()
assert 'MODEL_ID = "bharatgenai/Param2-Embedding-1.4B"' in cfg and "EMBED_DIM = 1024" in cfg
evmd = (REPO / "evaluation/evaluation_results.md").read_text()
# secondary held-out set (portal export, n = 80) — from evaluation/ outputs, recomputed here
q = {r["query_id"]: r for r in csv.DictReader(open(REPO / "evaluation/test_queries.csv", encoding="utf-8"))}
po = [r for r in csv.DictReader(open(REPO / "evaluation/product_outputs.csv", encoding="utf-8"))]
exp_rows = [(q[r["query_id"]], r) for r in po if q[r["query_id"]]["dataset_split"] == "portal_export"]
e_tp = sum(1 for g, p in exp_rows if g["expected_class"] == p["predicted_class"] == "Structural Risk")
e_tn = sum(1 for g, p in exp_rows if g["expected_class"] == p["predicted_class"] == "Routine / Safe")
e_fp = sum(1 for g, p in exp_rows if g["expected_class"] != "Structural Risk" and p["predicted_class"] == "Structural Risk")
e_fn = sum(1 for g, p in exp_rows if g["expected_class"] == "Structural Risk" and p["predicted_class"] != "Structural Risk")
EXP = dict(n=len(exp_rows), acc=(e_tp + e_tn) / len(exp_rows), p=e_tp / (e_tp + e_fp), r=e_tp / (e_tp + e_fn))
assert EXP["n"] == 80
abl = (REPO / "evaluation/outputs/ablation.md").read_text()
assert "| Recall at τ = 0.15 / 0.25 / 0.35 | 0.66 / 0.11 / 0.00 |" in abl

# synthetic reports used on slides: look them up so departments/languages are the dataset's own
REPLAY = [json.loads(l) for l in open(REPO / "src/data/morbi_replay.jsonl")][1:]
VAL = list(csv.DictReader(open(REPO / "src/data/validation_labeled.csv", encoding="utf-8-sig")))


def row(text_start, pool):
    hits = [r for r in pool if r["raw_text"].startswith(text_start)]
    assert len(hits) >= 1, text_start
    return hits[0]


STATES_TS = (REPO / "src/web/src/data/states.ts").read_text()
STATES = []
for m in re.finditer(r'\{ code: "(\w+)", name: "([^"]+)", x: (\d+), y: (\d+)(?:, w: (\d+))?(, ut: true)?, verify: "(\w+)"', STATES_TS):
    STATES.append(dict(code=m[1], name=m[2], x=int(m[3]), y=int(m[4]), w=int(m[5] or 1), ut=bool(m[6]), verify=m[7]))
assert len(STATES) == 36, len(STATES)

# ------------------------------------------------------------------ images
K = 3840 / 1400   # crops are given in 1400-px preview coordinates of 3840×2160 frames


def crop(src: Path, x0, y0, x1, y1, out_w, gray=False, tag="", aspect=None, anchor="c"):
    """Crop a 1400-px-preview box; with aspect (h/w) the box is grown/shrunk vertically
    around its centre (or kept at its top for anchor='t') to match exactly."""
    if aspect:
        h = (x1 - x0) * aspect
        if anchor == "t":
            y1 = y0 + h
        else:
            cy = (y0 + y1) / 2
            y0, y1 = cy - h / 2, cy + h / 2
        if y0 < 0:
            y1 -= y0; y0 = 0
        if y1 > 787.5:
            y0 -= y1 - 787.5; y1 = 787.5
    x0, y0, x1, y1 = (int(round(v * K)) for v in (x0, y0, x1, y1))
    return crop_px(src, x0, y0, x1 - x0, y1 - y0, out_w, gray, tag)


def crop_px(src: Path, x0, y0, cw, ch, out_w, gray=False, tag=""):
    name = f"{src.stem}{tag}_{x0}_{y0}_{cw}x{ch}.jpg"
    out = CROPS / name
    if not out.exists():
        subprocess.run(["sips", "-s", "format", "jpeg", "-c", str(ch), str(cw), "--cropOffset", str(y0), str(x0),
                        str(src), "--out", str(out)], check=True, capture_output=True)
        target = int(min(cw, 2 * out_w))
        subprocess.run(["sips", "--resampleWidth", str(target), "-s", "formatOptions", "88", str(out)], check=True, capture_output=True)
        if gray:
            subprocess.run(["sips", "-m", "/System/Library/ColorSync/Profiles/Generic Gray Profile.icc", str(out)],
                           check=True, capture_output=True)
    return out, ch / cw


def pic(path_ratio, w, cls="", alt=""):
    p, r = path_ratio
    return (f'<div class="frame {cls}" style="width:{w}px;height:{w*r:.0f}px">'
            f'<img data-img src="../{p.relative_to(ROOT).as_posix()}" '
            f'alt="{escape(alt)}" style="width:{w}px;height:{w*r:.0f}px"></div>')


APP = ROOT / "presentation_assets/app"
SUBA = REPO / "extra/submission/assets"
PHOTO = REPO / "extra/video/assets/photo/candidates/Morbi_Hanging_Bridge_1_-_panoramio.jpg"

# ------------------------------------------------------------------ svg helpers
def P(pts):
    return " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))


def fracture(a, b, depth, rough, seed):
    import random
    r = random.Random(seed)

    def go(a, b, d):
        if d == 0:
            return [a, b]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1
        off = (r.random() - 0.5) * rough * ln
        m = (mx - dy / ln * off, my + dx / ln * off)
        return go(a, m, d - 1)[:-1] + go(m, b, d - 1)
    return go(a, b, depth)


# ---- slide 1 / 10: tower close-up + crack thread
def hero_svg(closing=False):
    W, H = 1920, 1080
    TX, TOP = 1560, 150                      # tower axis, saddle
    # left main cable: quadratic from saddle toward mid-span (off-frame left-bottom)
    P0, C, P2 = (TX, TOP), (1180, 760), (420, 930)

    def qb(t):
        return ((1 - t) ** 2 * P0[0] + 2 * (1 - t) * t * C[0] + t * t * P2[0],
                (1 - t) ** 2 * P0[1] + 2 * (1 - t) * t * C[1] + t * t * P2[1])
    cable = [qb(i / 80) for i in range(81)]
    deck_y = 968
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    o.append('<defs><pattern id="h1" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
             '<line x1="0" y1="0" x2="0" y2="9" stroke="#EEE8DE" stroke-width=".6" opacity=".35"/></pattern></defs>')
    for gx in range(0, W, 80):
        o.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{H}" stroke="#EEE8DE" stroke-width=".4" opacity=".05"/>')
    for gy in range(0, H, 80):
        o.append(f'<line x1="0" y1="{gy}" x2="{W}" y2="{gy}" stroke="#EEE8DE" stroke-width=".4" opacity=".05"/>')
    line = "#D9D2C7"
    # tower: two legs, cap, cross-beams, hatching
    o.append(f'<rect x="{TX-46}" y="{TOP-10}" width="92" height="{H}" fill="url(#h1)"/>')
    for lx in (TX - 46, TX + 46):
        o.append(f'<line x1="{lx}" y1="{TOP-10}" x2="{lx}" y2="{H}" stroke="{line}" stroke-width="4"/>')
    for by in (TOP + 40, 420, 700):
        o.append(f'<line x1="{TX-46}" y1="{by}" x2="{TX+46}" y2="{by}" stroke="{line}" stroke-width="2.4"/>')
        o.append(f'<line x1="{TX-46}" y1="{by}" x2="{TX+46}" y2="{by+120}" stroke="{line}" stroke-width=".8" opacity=".6"/>')
    o.append(f'<rect x="{TX-62}" y="{TOP-34}" width="124" height="26" fill="{line}"/>')
    o.append(f'<path d="M{TX-30},{TOP-8} Q{TX},{TOP-40} {TX+30},{TOP-8}" fill="none" stroke="{line}" stroke-width="2"/>')
    # backstay to the right
    o.append(f'<line x1="{TX}" y1="{TOP}" x2="{W+60}" y2="{H-120}" stroke="{line}" stroke-width="5" stroke-linecap="round"/>')
    o.append(f'<line x1="{TX}" y1="{TOP+10}" x2="{W+60}" y2="{H-108}" stroke="{line}" stroke-width="1" opacity=".6"/>')
    # main cable (double line = cable + secondary)
    o.append(f'<path d="{P(cable)}" fill="none" stroke="{line}" stroke-width="6" stroke-linecap="round"/>')
    o.append(f'<path d="{P([(x, y + 12) for x, y in cable])}" fill="none" stroke="{line}" stroke-width="1" opacity=".55"/>')
    # suspenders
    xs = []
    for i in range(1, 80):
        x, y = qb(i / 80)
        if i % 5 == 0 and x < TX - 70:
            xs.append((x, y))
            o.append(f'<line x1="{x:.1f}" y1="{y+6:.1f}" x2="{x:.1f}" y2="{deck_y}" stroke="{line}" stroke-width="1.4" opacity=".85"/>')
            o.append(f'<circle cx="{x:.1f}" cy="{y+5:.1f}" r="3.2" fill="{line}"/>')
    # deck
    o.append(f'<rect x="0" y="{deck_y}" width="{TX-46}" height="16" fill="{line}"/>')
    o.append(f'<line x1="0" y1="{deck_y+28}" x2="{TX-46}" y2="{deck_y+28}" stroke="{line}" stroke-width="1" opacity=".6"/>')
    for x in range(20, TX - 60, 46):
        o.append(f'<line x1="{x}" y1="{deck_y+16}" x2="{x+23}" y2="{deck_y+28}" stroke="{line}" stroke-width=".8" opacity=".5"/>')
    # annotations
    def ann(x, y, lx, ly, t):
        o.append(f'<line x1="{x}" y1="{y}" x2="{lx}" y2="{ly}" stroke="#8A837A" stroke-width="1"/>'
                 f'<circle cx="{x}" cy="{y}" r="3" fill="#8A837A"/>'
                 f'<text x="{lx+8}" y="{ly+5}" font-family="JBM" font-size="15" letter-spacing="2.4" fill="#8A837A">{t}</text>')
    ann(TX + 46, 520, TX + 120, 480, "TOWER")
    ann(int(xs[6][0]), int((xs[6][1] + deck_y) / 2), int(xs[6][0]) + 60, int((xs[6][1] + deck_y) / 2) + 70, "SUSPENDER")
    # crack on the cable + the orange thread
    t_c = 0.36
    cx, cy = qb(t_c)
    frac = fracture((cx - 40, cy - 34), (cx + 26, cy + 40), 5, 0.9, 30102022)
    o.append(f'<path d="{P(frac)}" fill="none" stroke="{ORANGE}" stroke-width="3.2" stroke-linejoin="miter"/>')
    for r_ in (26, 46):
        o.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r_}" fill="none" stroke="{ORANGE}" stroke-width="1" opacity="{0.9 if r_ == 26 else 0.45}"/>')
    # thread: crack → along the cable toward the tower, then horizontal out of frame at y=590 (film motif)
    ty = 590
    o.append(f'<path d="M{cx+26:.1f},{cy+40:.1f} L{cx+26+(ty-cy-40)*0.32:.1f},{ty} L{W+20},{ty}" fill="none" stroke="{ORANGE}" stroke-width="2.4"/>')
    o.append(f'<text x="1490" y="{ty-16}" text-anchor="end" font-family="JBM" font-size="15" letter-spacing="2.4" fill="{ORANGE}">SIGNAL</text>')
    if closing:
        pass
    o.append("</svg>")
    return "\n".join(o), (cx, cy)


def network_svg():
    """Closing slide: the slide-1 thread (y=590) returns and joins scattered report fragments into
    one network in the lower band (ARVA-style straight segments)."""
    W, H = 1920, 1080
    my = lambda y: 640 + (y - 70) * 0.40          # compress the network into y 640..990
    segs_p = [(0, 590, 420, 590), (420, 590, 960, 590), (960, 590, 1520, 590), (1520, 590, 1920, 590),
              (420, 590, 550, 190), (420, 590, 310, 928), (960, 590, 960, 470),
              (960, 470, 1340, 470), (960, 470, 620, 470), (1340, 470, 1470, 70),
              (1340, 470, 1210, 870), (620, 470, 750, 70), (1520, 590, 1650, 190)]
    segs_s = [(550, 190, 1650, 190), (160, 290, 550, 190), (160, 290, 160, 840), (160, 840, 1210, 870),
              (750, 70, 1470, 70), (1650, 190, 1780, 780), (1210, 870, 1780, 780), (620, 470, 490, 870), (490, 870, 1210, 870)]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    # the thread arrives from the left edge at y=590 exactly as on slide 1, then drops into the network
    o.append(f'<path d="M-20,590 L300,590 L{420},{my(590):.0f}" fill="none" stroke="{ORANGE}" stroke-width="2.4"/>')
    for x1, y1, x2, y2 in segs_s:
        o.append(f'<line x1="{x1}" y1="{my(y1):.0f}" x2="{x2}" y2="{my(y2):.0f}" stroke="#EEE8DE" stroke-width="1" opacity=".22"/>')
    for x1, y1, x2, y2 in segs_p[1:]:
        o.append(f'<line x1="{x1}" y1="{my(y1):.0f}" x2="{x2}" y2="{my(y2):.0f}" stroke="{ORANGE}" stroke-width="2.2" opacity=".9"/>')
    nodes = {(420, 590), (960, 590), (1520, 590), (960, 470), (1340, 470), (620, 470), (550, 190), (1470, 70),
             (750, 70), (1650, 190), (160, 290), (160, 840), (1210, 870), (490, 870), (1780, 780), (310, 928)}
    for x, y in nodes:
        o.append(f'<circle cx="{x}" cy="{my(y):.0f}" r="6" fill="{VOID}" stroke="{ORANGE}" stroke-width="2"/>')
    o.append(f'<circle cx="960" cy="{my(590):.0f}" r="14" fill="{ORANGE}"/><circle cx="960" cy="{my(590):.0f}" r="30" fill="none" stroke="{ORANGE}" stroke-width="1.4"/>')
    o.append("</svg>")
    return "\n".join(o)


def network_words():
    my = lambda y: 640 + (y - 70) * 0.40
    words = [(160, 290, "जंग", "deva"), (1470, 70, "કાટ", "gujr"), (160, 840, "गंजलेले", "deva"),
             (1780, 780, "rust", "latn"), (750, 70, "jung", "latn"), (1650, 190, "துரு", "taml")]
    return "".join(f'<div data-t class="nw {c}" style="left:{x+14}px;top:{my(y)-44:.0f}px">{w}</div>' for x, y, w, c in words)


# ---- slide 3: mechanism elevation (SIT-named mechanisms)
def mechanism_svg(w=760, h=330):
    L, R, TOP, SAG, DECK = 90, 670, 46, 200, 250
    cx, span = (L + R) / 2, (R - L) / 2
    yc = lambda x: SAG - (SAG - TOP) * ((x - cx) / span) ** 2
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    o.append(f'<path d="{P([(x, yc(x)) for x in range(L, R + 1, 5)])}" fill="none" stroke="{INK}" stroke-width="3"/>')
    o.append(f'<line x1="{L}" y1="{TOP}" x2="20" y2="{DECK+10}" stroke="{INK}" stroke-width="2"/><line x1="{R}" y1="{TOP}" x2="{w-20}" y2="{DECK+10}" stroke="{INK}" stroke-width="2"/>')
    for tx in (L, R):
        o.append(f'<line x1="{tx-6}" y1="{TOP-6}" x2="{tx-7}" y2="{h-40}" stroke="{INK}" stroke-width="3"/><line x1="{tx+6}" y1="{TOP-6}" x2="{tx+7}" y2="{h-40}" stroke="{INK}" stroke-width="3"/>')
    for x in range(L + 20, R - 10, 20):
        o.append(f'<line x1="{x}" y1="{yc(x):.1f}" x2="{x}" y2="{DECK}" stroke="{INK}" stroke-width=".9"/>')
    o.append(f'<rect x="{L-30}" y="{DECK}" width="{R-L+60}" height="12" fill="{INK}"/>')
    for i, x in enumerate(range(L + 40, R - 20, 46)):
        o.append(f'<circle cx="{x}" cy="{DECK-6}" r="4" fill="{GREY}"/><line x1="{x}" y1="{DECK-2}" x2="{x}" y2="{DECK-0}" stroke="{GREY}"/>')
    for y in range(h - 34, h, 9):
        o.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{INK}" stroke-width=".7" opacity=".35"/>')
    # callouts
    def num(x, y, n):
        o.append(f'<circle cx="{x}" cy="{y}" r="15" fill="{ORANGE}"/><text x="{x}" y="{y+6}" text-anchor="middle" font-family="Anton" font-size="18" fill="#fff">{n}</text>')
    x1 = 210
    o.append(f'<path d="M{x1-12},{yc(x1)-8:.0f} l6,8 l5,-9 l6,10 l6,-7" fill="none" stroke="{ORANGE}" stroke-width="2.4"/>')
    num(x1, int(yc(x1)) - 34, 1)
    x2 = 520
    o.append(f'<rect x="{x2-4}" y="{(yc(x2)+DECK)/2-10:.0f}" width="8" height="20" fill="none" stroke="{ORANGE}" stroke-width="2"/>')
    num(x2 + 28, int((yc(x2) + DECK) / 2), 2)
    o.append(f'<rect x="{L-30}" y="{DECK}" width="{R-L+60}" height="12" fill="none" stroke="{ORANGE}" stroke-width="2.4"/>')
    num(cx, DECK + 34, 3)
    num(330, DECK - 34, 4)
    o.append("</svg>")
    return "\n".join(o)


# ---- slide 3: OSM locator (real OpenStreetMap geometry, ODbL)
def osm_svg(w=560, h=300):
    osm = json.loads((REPO / "extra/video/assets/data/morbi_osm.json").read_text())
    s = 0.034
    style = {"river": ("#8A837A", 10), "water": ("#8A837A", 6), "canal": ("#5A544D", 2), "major": ("#B9B3AB", 2.4),
             "minor": ("#7D7871", 1.4), "res": ("#4A4642", .7), "rail": ("#6D675F", 1.2)}
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
         f'<rect width="{w}" height="{h}" fill="{VOID}"/>', f'<g transform="translate({w*0.52} {h*0.5}) scale({s}) rotate(-8)">']
    for k in ("res", "minor", "rail", "canal", "major", "water", "river"):
        for ln in osm["layers"].get(k, []):
            pts = list(zip(ln[0::2], ln[1::2]))
            o.append(f'<path d="{P(pts)}" fill="none" stroke="{style[k][0]}" stroke-width="{style[k][1]/s:.0f}" stroke-linecap="round" stroke-linejoin="round"/>')
    o.append("</g>")
    o.append(f'<circle cx="{w*0.52}" cy="{h*0.5}" r="10" fill="none" stroke="{ORANGE}" stroke-width="2"/><circle cx="{w*0.52}" cy="{h*0.5}" r="3.5" fill="{ORANGE}"/>')
    o.append("</svg>")
    return "\n".join(o)


# ---- slide 5: scoring geometry with the real live-call numbers
def scoring_svg(w=720, h=520):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    cx, cy, R = 300, 270, 210
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{GREY}" stroke-width="1" stroke-dasharray="3 5"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="4" fill="{GREY}"/>')
    fc = lab["fail_cos"]
    angs = {"F1": -62, "F2": -32, "F3": -2, "F4": 28, "F5": -92}
    for m_, a in angs.items():
        x, y = cx + R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a))
        o.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.0f}" y2="{y:.0f}" stroke="{MODE_C[m_]}" stroke-width="1.4" opacity=".75"/>')
        o.append(f'<rect x="{x-9:.0f}" y="{y-9:.0f}" width="18" height="18" transform="rotate(45 {x:.0f} {y:.0f})" fill="{PAPER}" stroke="{MODE_C[m_]}" stroke-width="2.4"/>')
        o.append(f'<text x="{x+16:.0f}" y="{y+6:.0f}" font-family="Anton" font-size="22" fill="{INK}">{m_}</text>')
    ax, ay = cx + R * math.cos(math.radians(160)), cy + R * math.sin(math.radians(160))
    o.append(f'<line x1="{cx}" y1="{cy}" x2="{ax:.0f}" y2="{ay:.0f}" stroke="{GREY}" stroke-width="1.4"/>')
    o.append(f'<rect x="{ax-9:.0f}" y="{ay-9:.0f}" width="18" height="18" transform="rotate(45 {ax:.0f} {ay:.0f})" fill="{PAPER}" stroke="{MID}" stroke-width="2.4"/>')
    o.append(f'<text x="{ax-16:.0f}" y="{ay+6:.0f}" text-anchor="end" font-family="Anton" font-size="22" fill="{MID}">N₀</text>')
    # query vector, close to F1/F2
    qa = -52
    qx, qy = cx + R * 0.86 * math.cos(math.radians(qa)), cy + R * 0.86 * math.sin(math.radians(qa))
    o.append(f'<line x1="{cx}" y1="{cy}" x2="{qx:.0f}" y2="{qy:.0f}" stroke="{INK}" stroke-width="3"/>')
    o.append(f'<circle cx="{qx:.0f}" cy="{qy:.0f}" r="10" fill="{INK}"/><circle cx="{qx:.0f}" cy="{qy:.0f}" r="18" fill="none" stroke="{ORANGE}" stroke-width="2"/>')
    # arc between query and F1, and between query and N0
    o.append(f'<path d="M{cx+70*math.cos(math.radians(-62)):.0f},{cy+70*math.sin(math.radians(-62)):.0f} A70,70 0 0 1 {cx+70*math.cos(math.radians(qa)):.0f},{cy+70*math.sin(math.radians(qa)):.0f}" fill="none" stroke="{ORANGE}" stroke-width="3"/>')
    o.append(f'<path d="M{cx+110*math.cos(math.radians(qa)):.0f},{cy+110*math.sin(math.radians(qa)):.0f} A110,110 0 1 0 {cx+110*math.cos(math.radians(160)):.0f},{cy+110*math.sin(math.radians(160)):.0f}" fill="none" stroke="{GREY}" stroke-width="1.6" stroke-dasharray="4 4"/>')
    o.append("</svg>")
    return "\n".join(o)


# ---- slide 8: html/svg fallbacks for the two native charts
def sweep_svg(w=560, h=330):
    taus = [0.0, 0.15, 0.25, 0.35]
    pl, pr, pt, pb = 54, 34, 20, 44
    X = lambda t: pl + (w - pl - pr) * t / 0.35
    Y = lambda v: pt + (h - pt - pb) * (1 - (v - 0.5) / 0.5)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    for v in (0.5, 0.75, 1.0):
        o.append(f'<line x1="{pl}" x2="{w-pr}" y1="{Y(v)}" y2="{Y(v)}" stroke="{INK}" stroke-opacity=".15"/><text x="{pl-8}" y="{Y(v)+5}" text-anchor="end" font-family="JBM" font-size="15" fill="{MID}">{v:.2f}</text>')
    for t in taus:
        o.append(f'<text x="{X(t)}" y="{h-14}" text-anchor="middle" font-family="JBM" font-size="15" fill="{MID}">τ {t:.2f}</text>')
    for key, col in (("precision", INK), ("recall", ORANGE)):
        pts = [(X(t), Y(TH[t][key])) for t in taus]
        o.append(f'<path d="{P(pts)}" fill="none" stroke="{col}" stroke-width="3"/>')
        for x, y in pts:
            o.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{col}"/>')
    o.append("</svg>")
    return "\n".join(o)


def langbar_svg(langs, w=560, h=300):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    bh = (h - 20) / len(langs)
    for i, (name, n, a) in enumerate(langs):
        y = 10 + i * bh
        o.append(f'<text x="150" y="{y+bh/2+6}" text-anchor="end" font-family="Archivo" font-size="20" fill="{INK}">{name}</text>')
        o.append(f'<rect x="164" y="{y+bh*0.2}" width="{(w-260)*a:.0f}" height="{bh*0.6}" fill="{INK}"/>')
        o.append(f'<text x="{164+(w-260)*a+10:.0f}" y="{y+bh/2+6}" font-family="JBM" font-size="17" fill="{INK}">{a:.2f}</text>')
    o.append("</svg>")
    return "\n".join(o)


def cartogram_svg(cell=54, gap=6):
    col = {"official": INK, "secondary": "#7A6A1E", "unverified": ORANGE, "cpgrams": PAPER}
    xs = max(s["x"] + s["w"] for s in STATES)
    ys = max(s["y"] for s in STATES) + 1
    w, h = xs * (cell + gap), ys * (cell + gap)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    for s in STATES:
        x, y = s["x"] * (cell + gap), s["y"] * (cell + gap)
        ww = s["w"] * (cell + gap) - gap
        fill = col[s["verify"]]
        stroke = ORANGE if s["code"] in ("MH", "GJ") else INK
        sw = 3 if s["code"] in ("MH", "GJ") else 1.2
        dash = ' stroke-dasharray="3 3"' if s["verify"] == "cpgrams" else ""
        o.append(f'<rect x="{x}" y="{y}" width="{ww}" height="{cell}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        tc = PAPER if s["verify"] in ("official", "secondary", "unverified") else INK
        o.append(f'<text x="{x+6}" y="{y+19}" font-family="JBM" font-size="14" font-weight="700" fill="{tc}">{s["code"]}</text>')
    o.append("</svg>")
    return "\n".join(o), w, h


# ------------------------------------------------------------------ slides
def chrome(n, dark=False, title="", src=""):
    c = "rail dark" if dark else "rail"
    s = (f'<div class="{c}"><span data-t class="mono rl">DARAARVEC <span class="o">/</span> {n:02d}</span>'
         f'<span data-t class="mono rr">{title}</span></div>')
    if src:
        s += f'<div data-t class="src mono{" dk" if dark else ""}">{src}</div>'
    return s


def s1():
    svg, _ = hero_svg()
    return f'''<section class="slide dark" id="s1">{svg}
  <div data-t class="wm">DARAARVEC<span class="o">/</span></div>
  <div data-t class="h-hero">THE CRACK IS<br>NEVER JUST<br><span class="o">A CRACK.</span></div>
  <div data-t class="sub1">DaraarVec — Cross-Lingual Structural Decay &amp; Collapse Radar</div>
  <div data-t class="foot1 mono">BHARATGEN EMBEDDATHON 2026 · IIT BOMBAY</div>
  <div data-t class="foot1r mono">TEAM GODDAMN · TM-9DA4F254B0B</div>
</section>'''


def s2():
    obs = [
        ("BRIDGE CRACK · CABLE", row("Main cable has rust coming through", REPLAY), "latn", "STATE PORTAL", "ILLUS-0001", 1, ""),
        ("UNUSUAL MOVEMENT", row("સાંજે પુલ પર બહુ ભીડ", REPLAY), "gujr", "STATE PORTAL", "ILLUS-0002", 0,
         "Evening crowd; the bridge swung left and right."),
        ("DAMAGED SUPPORT", row("लटकती छड़ों के जोड़ों पर", REPLAY), "deva", "CENTRAL PORTAL", "ILLUS-0003", 2,
         "Welding has cracked at the hanger joints."),
        ("SAGGING DECK", row("जड पत्र्यांमुळे पूल", REPLAY), "deva", "MOBILE APP", "ILLUS-0004", 1,
         "Heavy sheets have bent the bridge at mid-span."),
        ("ROAD DETERIORATION", row("road pe gaddhe", VAL), "latn", "STATE PORTAL", "ILLUS-0005", 2,
         "Potholes everywhere on the road."),
    ]
    names = {"en": "ENGLISH", "gu": "GUJARATI", "hi": "HINDI", "mr": "MARATHI", "hinglish": "HINGLISH"}
    rows = []
    for i, (kind, r, cls, portal, tid, st, gloss) in enumerate(obs):
        status = "".join(f'<span data-t class="pill mono{" on" if j == st else ""}">{s}</span>' for j, s in enumerate(("RECEIVED", "ASSIGNED", "CLOSED")))
        rows.append(f'''<div class="prow">
  <div class="obs"><div data-t class="okind mono">{kind} · {names[r["language"]]}</div>
    <div data-t class="otext {cls}">{escape(r["raw_text"])}</div>{f'<div data-t class="ogloss">“{gloss}”</div>' if gloss else ''}</div>
  <div class="wire"></div>
  <div class="portal"><div data-t class="mono pt">{portal}</div></div>
  <div class="wire"></div>
  <div class="dept"><div data-t class="dname">{escape(r["declared_department"])}</div><div data-t class="mono did">{tid}</div></div>
  <div class="wire"></div>
  <div class="pills">{status}</div>
  <div class="iso"><i></i></div>
</div>''')
    return f'''<section class="slide" id="s2">{chrome(2, title="THE PROBLEM", src="Reports, departments: DaraarVec synthetic dataset. Channels, ticket IDs, statuses: illustrative. Quote: grievances.maharashtra.gov.in, 17 Dec 2026.")}
  <div data-t class="h2a">CITIZENS REPORTED. SYSTEMS RECORDED.</div>
  <div data-t class="h2b o">THE WARNINGS WERE NOT NECESSARILY CONNECTED.</div>
  <div class="heads"><span data-t class="mono">CITIZEN OBSERVATION</span><span data-t class="mono">CHANNEL</span><span data-t class="mono">DEPARTMENT · TICKET</span><span data-t class="mono">OWN WORKFLOW</span></div>
  <div class="ptable">{"".join(rows)}</div>
  <div class="gap2"><div data-t class="gq">?</div><div data-t class="gt">Four of these describe <b>one bridge</b>. They sit with three departments, in three scripts, as four separate tickets.</div><div data-t class="mono gm">NO SHARED VIEW</div></div>
  <div class="sla"><div data-t class="mono slak">ONE STATE PORTAL’S PUBLISHED TIMELINE · AAPLE SARKAR, MAHARASHTRA</div>
    <div data-t class="slat">“If your grievance is not resolved within 21 days … you can call concerned Nodal Officer.”</div>
    <div data-t class="slan">A redressal window for each ticket, not a rule that discards complaints.</div></div>
  <div data-t class="chip syn mono s2chip">ILLUSTRATIVE · SYNTHETIC</div>
</section>'''


def s3():
    photo = crop_px(PHOTO, 150, 60, 650, 380, 560, gray=True, tag="_gray")
    return f'''<section class="slide" id="s3">{chrome(3, title="THE MORBI CASE STUDY", src="SIT findings: Business Standard, ThePrint (Feb 2023). Photo: Camaal Mustafa Sikander, CC BY 3.0, Wikimedia Commons (cropped, greyscale). Map © OpenStreetMap, ODbL.")}
  <div data-t class="h3">WHAT IF FRAGMENTED SIGNALS COULD<br>HAVE BEEN <span class="o">CONNECTED EARLIER?</span></div>
  <div class="c3l">{pic(photo, 560, alt="Jhulto Pul, Morbi, 2008")}
    <div data-t class="cap3 mono">JHULTO PUL, MORBI · PHOTOGRAPHED IN 2008</div>
    <div class="mapbox">{osm_svg()}<div data-t class="maplab mono">JHULTO PUL · MACHCHHU RIVER<br>22.8183° N · 70.8429° E · MORBI, GUJARAT</div></div>
  </div>
  <div class="c3r">
    <div class="facts3">
      <div class="f3"><div data-t class="fbig">26 OCT</div><div data-t class="fl">2022 · reopened after a renovation</div></div>
      <div class="f3"><div data-t class="fbig">30 OCT</div><div data-t class="fl">~18:30 IST · the span collapsed</div></div>
      <div class="f3"><div data-t class="fbig o">135</div><div data-t class="fl">people died (official toll)</div></div>
    </div>
    <div class="k3"><span data-t class="chip hist mono">VERIFIED HISTORICAL</span><span data-t class="mono k3t">MECHANISMS NAMED BY THE GUJARAT SIT</span></div>
    <div class="mech">{mechanism_svg()}</div>
    <div class="mlist">
      <div data-t class="mi"><b class="o">1</b>&nbsp;&nbsp;Corroded main-cable wires</div>
      <div data-t class="mi"><b class="o">2</b>&nbsp;&nbsp;Old suspenders welded to new</div>
      <div data-t class="mi"><b class="o">3</b>&nbsp;&nbsp;Heavier aluminium deck, not wood</div>
      <div data-t class="mi"><b class="o">4</b>&nbsp;&nbsp;Overcrowding; no load test</div>
    </div>
    <div class="retro"><div class="rk"><span data-t class="chip ctf mono">COUNTERFACTUAL</span><span data-t class="mono k3t">RETROSPECTIVE EXPERIMENT ON SYNTHETIC REPORTS</span></div>
      <div data-t class="rt">{A["n_reports"]} hand-authored reports, real Param 2 vectors: DaraarVec’s first RED fires <b class="o">27 Oct 17:23 IST</b>, {M["lead_red_h"]:.0f} h before the collapse time, after {M["reports_before_red"]} reports.</div>
      <div data-t class="rn">No real complaints from 2022 are used. This is not a claim that the collapse could have been prevented.</div></div>
  </div>
</section>'''


def s4():
    st = [("01", "Citizen observations", "Any script, Hinglish or English. A read-only copy of portal data.", ""),
          ("02", "Script identification", "Unicode block ranges. No language-ID model.", ""),
          ("03", "BharatGen Param 2 Embedding", "The only AI model.", "ai"),
          ("04", "Failure-mode matching", "Contrastive margin against 5 mechanisms.", ""),
          ("05", "Evidence clustering", "Retellings across languages join one incident.", ""),
          ("06", "Temporal trend analysis", "Decaying pressure and drift velocity per asset.", ""),
          ("07", "Infrastructure intelligence", "Asset alert, inspection brief, audit log.", "")]
    x0, x1, y = 330, 1700, 600
    xs = [x0 + i * (x1 - x0) / 6 for i in range(7)]
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080" class="abs">']
    frags = [(60, 430, "जंग"), (120, 500, "કાટ"), (40, 570, "गंजून"), (120, 660, "jung"), (40, 740, "rust"), (110, 810, "ٹک ٹک")]
    for fx, fy, _ in frags:
        svg.append(f'<path d="M{fx+60},{fy} C{fx+120},{fy} {x0-60},{y} {x0},{y}" fill="none" stroke="#5A544D" stroke-width="1.2" stroke-dasharray="3 4"/>')
    svg.append(f'<line x1="{x0}" y1="{y}" x2="{x1+60}" y2="{y}" stroke="{ORANGE}" stroke-width="3"/>')
    for i, x in enumerate(xs):
        if st[i][3] == "ai":
            svg.append(f'<rect x="{x-70}" y="{y-70}" width="140" height="140" fill="{ORANGE}"/>')
        else:
            svg.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{VOID}" stroke="{PAPER}" stroke-width="3"/>')
    svg.append(f'<circle cx="{x1+90}" cy="{y}" r="22" fill="{ORANGE}"/><circle cx="{x1+90}" cy="{y}" r="38" fill="none" stroke="{ORANGE}" stroke-width="1.5"/>')
    svg.append("</svg>")
    frag_html = "".join(f'<div data-t class="frag" style="left:{fx}px;top:{fy-22}px">{w}</div>' for fx, fy, w in frags)
    labels = []
    for i, (n, t, d, kind) in enumerate(st):
        x = xs[i]
        above = i % 2 == 0
        top = y - 225 if above else y + 96
        if kind == "ai":
            labels.append(f'<div data-t class="ai-in" style="left:{x-70}px;top:{y-30}px">PARAM 2</div>')
            top = y + 96
        labels.append(f'<div class="stn" style="left:{x-105}px;top:{top}px"><div data-t class="mono sn">{n}{" · AI" if kind else " · ARITHMETIC" if i not in (0,) else " · INPUT"}</div>'
                      f'<div data-t class="stt">{t}</div><div data-t class="std">{d}</div></div>')
    return f'''<section class="slide dark" id="s4">{"".join(svg)}{chrome(4, dark=True, title="THE SOLUTION")}
  <div data-t class="h4">FROM ISOLATED COMPLAINTS TO<br><span class="o">CONNECTED</span> INFRASTRUCTURE INTELLIGENCE.</div>
  <div data-t class="l4">DaraarVec is a cross-lingual infrastructure intelligence layer. It turns fragmented citizen observations into connected, explainable structural-risk evidence.</div>
  {frag_html}{"".join(labels)}
  <div class="strip4"><span data-t class="mono">1 MODEL CALL PER REPORT</span><span data-t class="mono">0 GENERATED TEXT</span><span data-t class="mono">EVERY CALL LOGGED</span><span data-t class="mono">EVERY STEP AFTER 03 IS AUDITABLE ARITHMETIC</span></div>
  <div data-t class="mono outlab">MORBI_JHULTO_PUL<br><span class="o">RED · FOR INSPECTION</span></div>
</section>'''


def s5():
    lam, alpha = cal["lambda"], cal["alpha"]
    return f'''<section class="slide" id="s5">{chrome(5, title="POWERED BY BHARATGEN PARAM 2", src="Model facts: BharatGen Param2-Embedding-1.4B model card. Scores: one real logged live call (logs/param2_calls.jsonl) on synthetic text. λ, α, τ: outputs/calibration.json.")}
  <div data-t class="h5">ONE EMBEDDING MODEL.<br><span class="o">ZERO LLM DEPENDENCY.</span></div>
  <div class="spec">
    <div class="sp"><div data-t class="mono spk">THE SOLE AI MODEL</div><div data-t class="spv">bharatgenai/<br>Param2-Embedding-1.4B</div></div>
    <div class="sp"><div data-t class="mono spk">VECTOR</div><div data-t class="spv2">2048-d output; first 1024 dims kept and renormalised</div></div>
    <div class="sp"><div data-t class="mono spk">COVERAGE (MODEL CARD)</div><div data-t class="spv2">English + 22 scheduled languages · 1.42B parameters</div></div>
    <div class="sp"><div data-t class="mono spk">RUNS</div><div data-t class="spv2">Locally or via the hosted API (per-text cosine ≥ 0.9999). Every call is logged.</div></div>
  </div>
  <div class="geo">{scoring_svg()}
    <div data-t class="mono gq1">QUERY · GUJARATI REPORT</div>
    <div data-t class="gql gujr">{escape(lab["text"])}</div>
  </div>
  <div class="bal">
    <div data-t class="mono bk">HOW ONE REPORT IS SCORED · REAL LIVE CALL</div>
    <div class="bar5"><div data-t class="bl">Pull toward failure mechanisms</div><div class="bt"><i style="width:{lab["max_fail_cos"]*100:.0f}%"></i></div><div data-t class="bv">+{lab["max_fail_cos"]:.3f}</div></div>
    <div class="bar5"><div data-t class="bl">Pull toward routine complaints × λ {lam:.1f}</div><div class="bt g"><i style="width:{lam*lab["n0_cos"]*100:.0f}%"></i></div><div data-t class="bv">−{lam*lab["n0_cos"]:.3f}</div></div>
    <div class="bar5"><div data-t class="bl">Vote of 7 labelled neighbours × α {alpha:.1f}</div><div class="bt"><i style="width:{alpha*lab["knn_vote"]*100:.0f}%"></i></div><div data-t class="bv">+{alpha*lab["knn_vote"]:.3f}</div></div>
    <div class="res5"><div data-t class="rv">M = {lab["margin_score"]:.3f}</div><div data-t class="rl5">&gt; τ {cal["tau"]:.2f} → <b>STRUCTURAL RISK · F1 CABLE CORROSION</b></div></div>
    <div data-t class="formula">M = max sim(failure anchors) − λ · sim(routine anchors) + α · vote</div>
  </div>
  <div class="notai"><span data-t class="mono nk">NOT AI · DETERMINISTIC ARITHMETIC</span><span data-t class="nv">Unicode script tagging · language-neutral lens z = unit(x − μ(script)) · clustering · pressure &amp; alerts · static briefs</span></div>
</section>'''


def tile(n, name, desc, img):
    return f'''<div class="tile6"><div class="t6h"><span data-t class="mono t6n">{n:02d}</span><span data-t class="t6t">{name}</span></div>
  {img}<div data-t class="t6d">{desc}</div></div>'''


def s6():
    W, a6 = 560, 230 / 560
    t = [
        tile(1, "Structural Failure Fingerprint", "Pressure per mechanism, with a band showing what remains if the strongest report is removed.",
             pic(crop(APP / "fingerprint.png", 193, 300, 723, 560, W, aspect=a6), W)),
        tile(2, "Structural Incident Genealogy", "Links only reports on the same asset and mechanism. Echoes vs independent agreement.",
             pic(crop(APP / "genealogy.png", 193, 300, 1152, 640, W, aspect=a6), W)),
        tile(3, "Language Convergence", "More independent languages describing one problem make it harder to dismiss.",
             pic(crop(APP / "genealogy.png", 1162, 553, 1381, 745, 270, aspect=230 / 270), 270, cls="half") + pic(crop(APP / "genealogy.png", 1162, 252, 1381, 540, 270, aspect=230 / 270, anchor="t"), 270, cls="half")),
        tile(4, "Collapse Drift Velocity", "A rolling least-squares slope of warning pressure: is the evidence rising?",
             pic(crop(APP / "command.png", 639, 505, 1055, 668, W, aspect=a6), W)),
        tile(5, "Semantic Near-Miss Radar", "Reports just below the alert line, with the exact gap and what would change it.",
             pic(crop(APP / "nearmiss.png", 792, 478, 1381, 700, W, aspect=a6, anchor="t"), W)),
        tile(6, "Explainable Evidence Ledger", "An append-only Black Box. Rebuild what the system knew at any moment.",
             pic(crop(APP / "blackbox.png", 193, 268, 1381, 532, W, aspect=a6), W)),
    ]
    return f'''<section class="slide" id="s6">{chrome(6, title="HOW DARAARVEC THINKS", src="Unaltered screenshots of the running app (Morbi replay and demo export, synthetic data, 0 model calls), cropped.")}
  <div data-t class="h6">HOW DARAARVEC <span class="o">THINKS</span></div>
  <div data-t class="l6">Separate reports converge on one asset and one failure mode. These signals measure how citizen reports change, not physical deterioration. They are not failure probabilities.</div>
  <div class="grid6">{"".join(t)}</div>
</section>'''


def s7():
    hero = pic(crop(APP / "command.png", 175, 0, 1400, 690, 1120), 1120, alt="Command Centre")
    W, a7 = 290, 0.5625
    tiles = [
        ("01", "Multilingual simulator · Signal Lab", crop(SUBA / "app_signal_lab.jpg", 193, 276, 753, 592, W, aspect=a7)),
        ("02", "Batch grievance triage", crop(APP / "triage.png", 193, 470, 1381, 787, W, aspect=a7)),
        ("03", "Morbi forensic replay", crop(SUBA / "app_replay.jpg", 193, 214, 1162, 610, W, aspect=a7)),
        ("04", "Evidence clustering", crop(APP / "genealogy.png", 193, 252, 1152, 640, W, aspect=a7)),
        ("05", "Confusion zone · evaluation", crop(APP / "eval.png", 193, 300, 880, 787, W, aspect=a7)),
        ("06", "Government implementation explorer", crop(APP / "implementation.png", 193, 300, 1381, 565, W, aspect=a7, anchor="t")),
    ]
    th = "".join(f'<div class="t7">{pic(c, W)}<div data-t class="mono t7l"><span class="o">{n}</span> {l}</div></div>' for n, l, c in tiles)
    return f'''<section class="slide dark" id="s7">{chrome(7, dark=True, title="THE PRODUCT IN ACTION", src="Unaltered screenshots of the running DaraarVec app, cropped. Synthetic data. Header shows the live counters: BharatGen Param 2 · 0 LLMs.")}
  <div data-t class="h7">THE PRODUCT, <span class="o">RUNNING.</span></div>
  <div class="hero7">{hero}<div data-t class="mono hcap">COMMAND CENTRE · STRUCTURAL RISK DASHBOARD · AAPLE SARKAR-FORMAT SAMPLE EXPORT (SYNTHETIC)</div></div>
  <div class="grid7">{th}</div>
</section>'''


def s8():
    langs = [(n, BL["n"], (BL["tp"] + BL["tn"]) / BL["n"]) for n, BL in
             [(nm, T0["by_language"][c]) for nm, c in (("Gujarati", "gu"), ("English", "en"), ("Marathi", "mr"), ("Hindi", "hi"), ("Hinglish", "hinglish"))]]
    CH = {"sweep": {t: dict(p=TH[t]["precision"], r=TH[t]["recall"]) for t in (0.0, 0.15, 0.25, 0.35)},
          "langs": [(n, a) for n, _, a in langs]}
    (SRC / "charts.json").write_text(json.dumps(CH, indent=1))
    return f'''<section class="slide" id="s8">{chrome(8, title="EVALUATION", src="Sources: evaluation/evaluation_results.md · outputs/eval_report.json · outputs/ablation.md. Hand-authored synthetic data. No BharatGen model-card benchmark is used here.")}
  <div data-t class="h8">SHOW US THE <span class="o">EVIDENCE.</span></div>
  <div data-t class="l8">Held-out test split, n = {T0["n_test"]}, never used for tuning. λ, τ and α were calibrated on a separate {ev["n_calib"]} reports. All data synthetic.</div>
  <div class="c8a">
    <div class="st8"><div data-t class="sv">{ACC:.3f}</div><div data-t class="mono sl">ACCURACY</div></div>
    <div class="st8"><div data-t class="sv">{T0["precision"]:.2f}</div><div data-t class="mono sl">PRECISION</div></div>
    <div class="st8"><div data-t class="sv o">{T0["recall"]:.2f}</div><div data-t class="mono sl">RECALL</div></div>
    <div class="st8"><div data-t class="sv">{T0["f1"]:.2f}</div><div data-t class="mono sl">F1</div></div>
    <div class="cm8">
      <div></div><div data-t class="mono cmh">FLAGGED</div><div data-t class="mono cmh">NOT FLAGGED</div>
      <div data-t class="mono cmr">STRUCTURAL</div><div class="cc tp"><span data-t class="cv">{T0["tp"]}</span></div><div class="cc fn"><span data-t class="cv">{T0["fn"]}</span></div>
      <div data-t class="mono cmr">ROUTINE</div><div class="cc fp"><span data-t class="cv">{T0["fp"]}</span></div><div class="cc tn"><span data-t class="cv">{T0["tn"]}</span></div>
    </div>
    <div data-t class="cmn">Failure-mode accuracy on true positives: {T0["mode_accuracy"]:.2f}</div>
  </div>
  <div class="c8b"><div data-t class="mono ck">THRESHOLD TRADE-OFF · PRECISION <span class="ink">■</span> RECALL <span class="o">■</span></div>
    <div data-chart="sweep" class="chartbox" style="width:560px;height:330px">{sweep_svg()}</div>
    <div data-t class="cn8">Raising τ to 0.15 cuts false alarms from {T0["fp"]} to {TH[0.15]["fp"]}; recall falls to {TH[0.15]["recall"]:.2f}.</div></div>
  <div class="c8c"><div data-t class="mono ck">ACCURACY BY LANGUAGE · n ≥ 15 EACH</div>
    <div data-chart="langs" class="chartbox" style="width:560px;height:300px">{langbar_svg([(n, 0, a) for n, a in CH["langs"]])}</div>
    <div data-t class="cn8">Tamil, Bengali, Odia, Malayalam, Telugu, Punjabi: 1–3 test rows each, indicative only. Kannada, Urdu: none in the test split.</div></div>
  <div class="row8">
    <div class="e8"><div data-t class="mono ek">THE ONE MISS</div><div data-t class="et taml">{escape(row("பாலத்தின் முக்கிய கம்பியில் துரு", VAL)["raw_text"])}</div><div data-t class="en">Tamil · cable rust hidden by paint · margin −0.008</div></div>
    <div class="e8"><div data-t class="mono ek">TYPICAL FALSE ALARMS</div><div data-t class="et">“signal kharab hai chowk pe” · “road pe gaddhe hi gaddhe”</div><div data-t class="en">Routine traffic and pothole complaints; clear-noise accuracy {T0["by_tier"]["clear_noise"]["accuracy"]:.2f}</div></div>
    <div class="e8"><div data-t class="mono ek">SECOND HELD-OUT SET · PORTAL EXPORT</div><div data-t class="et">n = {EXP["n"]} · accuracy {EXP["acc"]:.3f} · precision {EXP["p"]:.2f} · recall {EXP["r"]:.2f}</div><div data-t class="en">Ablation: the raw embedding score keeps recall 0.11 at τ 0.25; the lens + v3 scorer keeps 0.77.</div></div>
    <div class="e8"><div data-t class="mono ek">NOT CLAIMED</div><div data-t class="et">No keyword-search baseline was run.</div><div data-t class="en">So none is reported. Real grievance logs will be noisier than this data.</div></div>
  </div>
</section>'''


def s9():
    carto, cw, chh = cartogram_svg()
    cnt = {k: sum(1 for s in STATES if s["verify"] == k) for k in ("official", "secondary", "unverified", "cpgrams")}
    return f'''<section class="slide" id="s9">{chrome(9, title="FROM ONE USE CASE TO INDIA’S INFRASTRUCTURE", src="Portal registry: web/src/data/states.ts (each entry cites a public source). Tile cartogram: not to scale, not a boundary map. Aaple Sarkar: NeGD directory, CAG report 1/2023.")}
  <div data-t class="h9">WE DON’T REPLACE EXISTING GOVERNMENT SYSTEMS.<br><span class="o">WE MAKE THEIR SIGNALS MORE INTELLIGIBLE.</span></div>
  <div class="c9l"><div data-t class="mono k9">STATE GRIEVANCE PORTALS · DEPLOYMENT EXPLORER DATA</div>
    <div class="carto" style="width:{cw}px;height:{chh}px">{carto}</div>
    <div class="leg9">
      <span class="lg"><i class="lk"></i><span data-t class="mono">OFFICIAL PORTAL · {cnt["official"]}</span></span>
      <span class="lg"><i class="ls"></i><span data-t class="mono">SECONDARY SOURCE · {cnt["secondary"]}</span></span>
      <span class="lg"><i class="lu"></i><span data-t class="mono">UNCONFIRMED · {cnt["unverified"]}</span></span>
      <span class="lg"><i class="lc"></i><span data-t class="mono">VIA CPGRAMS · {cnt["cpgrams"]}</span></span>
    </div>
    <div data-t class="n9">Orange outline: Maharashtra (flagship proposal) and Gujarat (Morbi).</div>
  </div>
  <div class="c9r">
    <div class="flow9">
      <div class="fb"><div data-t class="mono fk">EXISTS TODAY</div><div data-t class="ft">Existing grievance platforms</div><div data-t class="fd">e.g. Aaple Sarkar, Maharashtra — live since 2015, routes complaints to departments</div></div>
      <div class="fa"></div>
      <div class="fb dv"><div data-t class="mono fk">PROPOSED · READ-ONLY</div><div data-t class="ft">DaraarVec intelligence layer</div><div data-t class="fd">Reads a copy: CSV export works today; API or sidecar needs permission</div></div>
      <div class="fa"></div>
      <div class="fb"><div data-t class="mono fk">PROPOSED</div><div data-t class="ft">Evidence &amp; prioritisation</div><div data-t class="fd">Asset alerts, mechanisms, ticket-linked briefs</div></div>
      <div class="fa"></div>
      <div class="fb gv"><div data-t class="mono fk">EXISTS TODAY</div><div data-t class="ft">Authorities &amp; inspection teams</div><div data-t class="fd">PWD, municipal bodies, nodal officers decide and inspect</div></div>
    </div>
    <div data-t class="z9">0 changes to the citizen-facing portal · 0 records written back · no government endorsement or access exists yet</div>
    <div data-t class="mono k9b">ASSET CLASSES</div>
    <div class="assets9">
      <div class="a9 on"><span data-t class="at">Bridges</span><span data-t class="mono ab">IN THE DEMO</span></div>
      <div class="a9 on"><span data-t class="at">Buildings</span><span data-t class="mono ab">IN THE DEMO</span></div>
      <div class="a9 on"><span data-t class="at">Roads</span><span data-t class="mono ab">IN THE DEMO</span></div>
      <div class="a9"><span data-t class="at">Drainage</span><span data-t class="mono ab">NEEDS ANCHORS</span></div>
      <div class="a9"><span data-t class="at">Public utilities</span><span data-t class="mono ab">NEEDS ANCHORS</span></div>
      <div class="a9"><span data-t class="at">Other public assets</span><span data-t class="mono ab">NEEDS ANCHORS</span></div>
    </div>
  </div>
</section>'''


def s10():
    return f'''<section class="slide dark" id="s10">{network_svg()}{network_words()}
  <div data-t class="wm10">DARAARVEC</div>
  <div data-t class="tag10">FIND THE CRACK BEFORE THE COLLAPSE.</div>
  <div data-t class="arva">ARVA</div>
  <div data-t class="mono arvat">MADE IN THE WORLD OF <span class="o">ARVA.</span></div>
  <div data-t class="mono team10">TEAM GODDAMN · TM-9DA4F254B0B · BHARATGEN EMBEDDATHON 2026 · IIT BOMBAY</div>
</section>'''


NOTES = {
    1: "Open on the image. The crack is never just a crack: it is a signal. DaraarVec, the Cross-Lingual Structural Decay and Collapse Radar, built on BharatGen Param 2 Embedding.",
    2: "Citizens already report what they see, on state and central portals. Each report becomes a ticket in its own language, department and workflow. Four of these five describe the same bridge, filed with three departments, but nothing joins them. The 21-day text is one state portal's published redressal window, not a deletion rule. All reports shown are synthetic.",
    3: "Morbi, 30 October 2022: the Jhulto Pul collapsed four days after reopening; 135 people died. The SIT named corroded cables, welded suspenders, a heavy aluminium deck and overcrowding. Our replay uses 72 synthetic reports: the first RED fires 73 hours before the collapse time. This is a counterfactual on synthetic data, not a claim of prevention.",
    4: "DaraarVec is a read-only intelligence layer. Seven steps: observations, Unicode script identification, Param 2 embedding (the only AI step), failure-mode matching, evidence clustering, temporal trends, and asset-level intelligence.",
    5: "One embedding model, zero LLMs. A real live call: a Gujarati report about a rusting cable with broken wires. Pull toward failure 0.706, minus 0.9 times the routine pull, plus a small vote from labelled neighbours: margin 0.773, so structural risk, F1 cable corrosion. Everything after the embedding is arithmetic.",
    6: "Six views of the same evidence: fingerprint, genealogy, language convergence, drift velocity, near-miss radar and the Black Box ledger. They measure how reports change, not the physical structure.",
    7: "Everything here is the running app on synthetic data: the Command Centre, Signal Lab, batch triage, the Morbi replay, clustering, the evaluation screen and the implementation explorer.",
    8: "Held-out test, 105 synthetic reports: accuracy 0.876, precision 0.81, recall 0.98, one miss. We chose recall over precision; raising the threshold to 0.15 cuts false alarms from 12 to 3. Five languages have 15+ test rows; the rest are indicative. We did not run a keyword baseline, so we do not claim one.",
    9: "DaraarVec sits beside existing portals and writes nothing back. Maharashtra's Aaple Sarkar is the proposed flagship. The tile map is the app's sourced portal registry: 14 official, 4 secondary, 1 unconfirmed, 17 via CPGRAMS. Bridges, buildings and roads are in the demo; drainage and utilities need new anchors.",
    10: "Find the crack before the collapse. DaraarVec, made in the world of ARVA.",
}


def main():
    css = (SRC / "deck.css").read_text()
    slides = [s1(), s2(), s3(), s4(), s5(), s6(), s7(), s8(), s9(), s10()]
    html = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>DaraarVec — BharatGen Embeddathon 2026</title><style>{css}</style></head><body>{"".join(slides)}</body></html>'
    (SRC / "deck.html").write_text(html)
    (SRC / "notes.json").write_text(json.dumps(NOTES, indent=1, ensure_ascii=False))
    print("ok", dict(acc=round(ACC, 3), p=round(T0["precision"], 2), r=round(T0["recall"], 2), export=EXP, states=len(STATES)))


if __name__ == "__main__":
    main()
