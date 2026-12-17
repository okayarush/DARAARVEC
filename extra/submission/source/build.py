"""Builds the DaraarVec 3-page project dossier (HTML) from repository evidence.

Every number on the pages is read here from the repo's own outputs:
  outputs/eval_report.json           held-out test split (synthetic labelled data, n=105)
  video/assets/data/replay.json      GET /api/replay dump (synthetic Morbi replay, real Param 2 vectors)
  data/validation_labeled.csv, data/aaple_sarkar_morbi_export.labels.csv, data/morbi_replay.jsonl
  daraarvec/config.py                model id, embed dim, alert thresholds
  Param2-Embedding-1.4B model card   published benchmark (BharatGen's own evaluation, not ours)

Run:  python3 submission/source/build.py   (then node submission/source/render.mjs)
"""
from __future__ import annotations

import collections
import csv
import json
import math
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT.parent
SUB = ROOT / "submission"
SRC = SUB / "source"
DIA = SUB / "diagrams"
DIA.mkdir(exist_ok=True)

INK, PAPER, ORANGE, GREY, MID = "#0D0C0B", "#EEE8DE", "#FF4B00", "#8A837A", "#5A544D"
AMBER = "#C9A400"

# ---------------------------------------------------------------- evidence
ev = json.loads((REPO / "evaluation/outputs/eval_report.json").read_text())
cal = ev["calibration"]
T0 = [t for t in ev["thresholds"] if abs(t["tau"] - cal["tau"]) < 1e-9][-1]
acc = (T0["tp"] + T0["tn"]) / (T0["tp"] + T0["fp"] + T0["fn"] + T0["tn"])
rep = json.loads((REPO / "extra/video/assets/data/replay.json").read_text())
A, M = rep["asset"], rep["metrics"]
cfg = (REPO / "src/daraarvec/config.py").read_text()
assert 'MODEL_ID = "bharatgenai/Param2-Embedding-1.4B"' in cfg and "EMBED_DIM = 1024" in cfg
assert "STRESS_AMBER = 0.35" in cfg and "STRESS_RED = 0.65" in cfg and "PRESSURE_BETA = 0.30" in cfg


def lang_counts(path, key="language"):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    c = collections.Counter()
    for r in rows:
        c[(r[key], r.get("split", "test"))] += 1
    return c


val = lang_counts(REPO / "src/data/validation_labeled.csv")
exp = lang_counts(REPO / "src/data/aaple_sarkar_morbi_export.labels.csv")
replay_rows = [json.loads(l) for l in open(REPO / "src/data/morbi_replay.jsonl")][1:]
rpl = collections.Counter(r["language"] for r in replay_rows)

# collapse time and the replay timeline (hours since 26 Oct 00:00 IST)
T_START = datetime.fromisoformat("2022-10-26T00:00:00+05:30")
COLLAPSE = datetime.fromisoformat(rep["meta"]["collapse"])


def h(ts):
    return (datetime.fromisoformat(ts) - T_START).total_seconds() / 3600


# ---------------------------------------------------------------- helpers
K = 3840 / 1400  # crop coordinates were measured on 1400-px previews of 3840×2160 frames


def shot(src, x0, y0, x1, y1, w, cls="", alt=""):
    """Crop of a genuine 4K app frame (pixels unaltered apart from crop + downscale to ~3× print width).
    Coordinates in 1400-px preview space."""
    import subprocess
    x0, y0, x1, y1 = (int(round(v * K)) for v in (x0, y0, x1, y1))
    cw, ch = x1 - x0, y1 - y0
    out_dir = SUB / "assets" / "crops"
    out_dir.mkdir(exist_ok=True)
    name = f"{Path(src).stem}_{x0}_{y0}_{cw}x{ch}.jpg"
    out = out_dir / name
    if not out.exists():
        subprocess.run(["sips", "-c", str(ch), str(cw), "--cropOffset", str(y0), str(x0),
                        str(SUB / "assets" / src), "--out", str(out)], check=True, capture_output=True)
        subprocess.run(["sips", "-Z", str(int(min(max(cw, ch), 3 * w * max(cw, ch) / cw))),
                        "-s", "formatOptions", "85", str(out)], check=True, capture_output=True)
    hgt = ch * w / cw
    return (f'<div class="shot {cls}" style="width:{w:.0f}px;height:{hgt:.0f}px">'
            f'<img src="../assets/crops/{name}" alt="{escape(alt)}" style="width:100%;height:100%;left:0;top:0"></div>')


def pct(x, d=2):
    return f"{x:.{d}f}"


# ---------------------------------------------------------------- SVG: hero bridge
def bridge_svg():
    W, H = 1000, 500
    L, R, TOP, SAG = 175, 825, 70, 262
    span = (R - L) / 2
    cx = (L + R) / 2

    def ycab(x):
        return SAG - (SAG - TOP) * ((x - cx) / span) ** 2

    def ydeck(x):
        return 318 + 7 * (1 - ((x - cx) / span) ** 2) if L <= x <= R else 318

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="bridge">']
    o.append('<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
             'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#0D0C0B" '
             'stroke-width="0.7" opacity=".55"/></pattern></defs>')
    # construction grid
    for gx in range(50, W, 50):
        o.append(f'<line x1="{gx}" y1="20" x2="{gx}" y2="470" class="grid"/>')
    for gy in range(20, 480, 50):
        o.append(f'<line x1="20" y1="{gy}" x2="{W-20}" y2="{gy}" class="grid"/>')
    # river
    for i, y in enumerate((402, 416, 432, 450, 470)):
        d = " ".join(f"{'M' if k == 0 else 'L'}{x},{y + 2.2*math.sin(x/37 + i*1.7):.1f}"
                     for k, x in enumerate(range(20, W - 19, 10)))
        o.append(f'<path d="{d}" class="water" opacity="{0.75 - i*0.12:.2f}"/>')
    # ground, abutments, anchors
    o.append(f'<path d="M20,334 L120,334 L140,392 L20,392 Z" fill="url(#hatch)" class="thin"/>')
    o.append(f'<path d="M{W-20},334 L{W-120},334 L{W-140},392 L{W-20},392 Z" fill="url(#hatch)" class="thin"/>')
    o.append(f'<rect x="44" y="322" width="34" height="14" class="solid"/>')
    o.append(f'<rect x="{W-78}" y="322" width="34" height="14" class="solid"/>')
    # piers + towers
    for tx in (L, R):
        o.append(f'<rect x="{tx-20}" y="330" width="40" height="70" fill="url(#hatch)" class="thin"/>')
        o.append(f'<line x1="{tx-9}" y1="{TOP-8}" x2="{tx-11}" y2="330" class="tower"/>')
        o.append(f'<line x1="{tx+9}" y1="{TOP-8}" x2="{tx+11}" y2="330" class="tower"/>')
        for by in (TOP + 4, 150, 230):
            o.append(f'<line x1="{tx-10}" y1="{by}" x2="{tx+10}" y2="{by}" class="thin"/>')
        o.append(f'<rect x="{tx-13}" y="{TOP-14}" width="26" height="8" class="solid"/>')
    # backstays
    o.append(f'<line x1="{L}" y1="{TOP}" x2="61" y2="322" class="cable"/>')
    o.append(f'<line x1="{R}" y1="{TOP}" x2="{W-61}" y2="322" class="cable"/>')
    # main cable
    d = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{ycab(x):.1f}" for i, x in enumerate(range(L, R + 1, 5)))
    o.append(f'<path d="{d}" class="cable"/>')
    # suspenders
    for x in range(L + 26, R - 20, 26):
        o.append(f'<line x1="{x}" y1="{ycab(x):.1f}" x2="{x}" y2="{ydeck(x):.1f}" class="hanger"/>')
    # deck
    dd = " ".join(f"{'M' if i == 0 else 'L'}{x},{ydeck(x):.1f}" for i, x in enumerate(range(118, W - 117, 6)))
    o.append(f'<path d="{dd}" class="deck"/>')
    o.append(f'<path d="{dd}" class="deck2" transform="translate(0,7)"/>')
    # crack on the main cable
    cxk = 566
    cy = ycab(cxk)
    o.append(f'<path d="M{cxk-10},{cy-2} l5,5 l4,-7 l4,8 l4,-6 l5,4" class="crack"/>')
    o.append(f'<circle cx="{cxk+1}" cy="{cy}" r="15" class="ring"/>')
    o.append(f'<circle cx="{cxk+1}" cy="{cy}" r="26" class="ring" opacity=".45"/>')
    # signal network: from the crack into five scripts (words are from the synthetic replay reports)
    nodes = [
        (318, 128, "जंग", "HI", "Devanagari", "deva"),
        (420, 64, "કાટ", "GU", "Gujarati", "gujr"),
        (540, 150, "गंजलेले", "MR", "Devanagari", "deva"),
        (676, 52, "rust", "EN", "Latin", "latn"),
        (735, 98, "jung", "HINGLISH", "Latin", "latn"),
    ]
    for (nx, ny, *_r) in nodes:
        mx, my = (nx + cxk) / 2 + (nx - cxk) * 0.15, (ny + cy) / 2 + 30
        o.append(f'<path d="M{cxk+1},{cy-4} Q{mx:.0f},{my:.0f} {nx},{ny}" class="sig"/>')
    pairs = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 2), (2, 4), (1, 3)]
    for a, b in pairs:
        o.append(f'<line x1="{nodes[a][0]}" y1="{nodes[a][1]}" x2="{nodes[b][0]}" y2="{nodes[b][1]}" class="sig2"/>')
    for (nx, ny, word, code, script, cls) in nodes:
        o.append(f'<circle cx="{nx}" cy="{ny}" r="9" class="nodering"/><circle cx="{nx}" cy="{ny}" r="4.5" class="node"/>')
        if code == "HINGLISH":
            o.append(f'<text x="{nx-14}" y="{ny-2}" class="nw {cls}" text-anchor="end">{word}</text>')
            o.append(f'<text x="{nx-15}" y="{ny+13}" class="nm" text-anchor="end">{code} · {script.upper()}</text>')
        else:
            o.append(f'<text x="{nx+14}" y="{ny-2}" class="nw {cls}">{word}</text>')
            o.append(f'<text x="{nx+15}" y="{ny+13}" class="nm">{code} · {script.upper()}</text>')
    # annotations
    ann = [(250, ycab(250), 232, 62, "MAIN CABLE"),
           (L + 26*13, ydeck(L+26*13) - 30, 420, 372, "SUSPENDERS"),
           (300, ydeck(300) + 4, 255, 372, "DECK"),
           (R + 11, 200, 905, 200, "TOWER"),
           ]
    for (ax, ay, lx, ly, lab) in ann:
        o.append(f'<line x1="{ax:.0f}" y1="{ay:.0f}" x2="{lx}" y2="{ly}" class="lead"/>'
                 f'<circle cx="{ax:.0f}" cy="{ay:.0f}" r="2" fill="#0D0C0B"/>')
        anchor = "start"
        o.append(f'<text x="{lx + (4 if anchor == "start" else -4)}" y="{ly + (4 if ly > 300 else -5)}" '
                 f'class="ann" text-anchor="{anchor}">{lab}</text>')
    o.append(f'<text x="{cxk+32}" y="{cy+30}" class="ann orange">FRACTURE → SIGNAL</text>')
    o.append(f'<text x="30" y="492" class="ann">MACHCHHU RIVER</text>')
    o.append(f'<text x="{W-30}" y="492" class="ann" text-anchor="end">ELEVATION · ILLUSTRATIVE · NOT TO SCALE</text>')
    # dimension line
    o.append(f'<line x1="{L}" y1="34" x2="{R}" y2="34" class="lead"/><line x1="{L}" y1="28" x2="{L}" y2="40" class="lead"/>'
             f'<line x1="{R}" y1="28" x2="{R}" y2="40" class="lead"/>'
             f'<text x="{cx}" y="27" class="ann" text-anchor="middle">SUSPENSION FOOTBRIDGE · MAIN SPAN</text>')
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- SVG: pressure timeline (real replay output)
def pressure_svg(w=440, hgt=196):
    pts = sorted([(r["hours"], r["pressure"]) for r in rep["hourly"]] +
                 [(t["hours"], t["pressure"]) for t in M["timeline"]])
    first = datetime.fromisoformat(M["timeline"][0]["t"])
    off = (first - T_START).total_seconds() / 3600  # hourly/timeline hours are relative to first report
    pts = [(x + off, y) for x, y in pts if x + off >= 0]
    xmax = h(rep["meta"]["collapse"])
    pl, pr, pt, pb = 34, 12, 14, 30
    X = lambda x: pl + (w - pl - pr) * x / xmax
    Y = lambda y: pt + (hgt - pt - pb) * (1 - y)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {hgt}" class="chart">']
    for yv in (0, 0.5, 1.0):
        o.append(f'<line x1="{pl}" x2="{w-pr}" y1="{Y(yv):.1f}" y2="{Y(yv):.1f}" class="cg"/>'
                 f'<text x="{pl-6}" y="{Y(yv)+3:.1f}" class="ct" text-anchor="end">{yv:.1f}</text>')
    for lv, lab, c in ((0.35, "AMBER 0.35", AMBER), (0.65, "RED 0.65", ORANGE)):
        o.append(f'<line x1="{pl}" x2="{w-pr}" y1="{Y(lv):.1f}" y2="{Y(lv):.1f}" stroke="{c}" stroke-dasharray="4 3" stroke-width="1"/>'
                 f'<text x="{pl+4}" y="{Y(lv)-4:.1f}" class="ct">{lab}</text>')
    for d, lab in enumerate(("26 OCT", "27", "28", "29", "30 OCT")):
        x = X(24 * d)
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(0):.1f}" y2="{Y(0)+4:.1f}" class="cg"/>'
                 f'<text x="{x+2:.1f}" y="{hgt-14}" class="ct">{lab}</text>')
    area = f"M{X(pts[0][0]):.1f},{Y(0):.1f} " + " ".join(f"L{X(x):.1f},{Y(y):.1f}" for x, y in pts) + f" L{X(pts[-1][0]):.1f},{Y(0):.1f} Z"
    line = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(pts))
    o.append(f'<path d="{area}" fill="{ORANGE}" opacity=".12"/><path d="{line}" fill="none" stroke="{INK}" stroke-width="1.6"/>')
    # report rug
    for r in rep["rows"]:
        x = X(h(r["timestamp"]))
        structural = r["classification"].startswith("Structural")
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(0)+6:.1f}" y2="{Y(0)+11:.1f}" stroke="{ORANGE if structural else GREY}" stroke-width="1"/>')
    fr = h(M["first_red"])
    fr_p = [t for t in M["timeline"] if t["t"] == M["first_red"]][0]["pressure"]
    o.append(f'<circle cx="{X(fr):.1f}" cy="{Y(fr_p):.1f}" r="4.5" fill="{ORANGE}" stroke="{PAPER}" stroke-width="2"/>')
    o.append(f'<text x="{X(fr)+6:.1f}" y="{Y(fr_p)+16:.1f}" class="ct b">FIRST RED · 27 OCT 17:23</text>')
    xc = X(xmax)
    o.append(f'<line x1="{xc:.1f}" x2="{xc:.1f}" y1="{pt-4}" y2="{Y(0):.1f}" stroke="{INK}" stroke-width="1.4"/>'
             f'<text x="{xc-4:.1f}" y="{pt+4}" class="ct b" text-anchor="end">COLLAPSE 30 OCT ~18:30</text>')
    o.append(f'<line x1="{X(fr):.1f}" x2="{xc:.1f}" y1="{Y(0.12):.1f}" y2="{Y(0.12):.1f}" stroke="{INK}" stroke-width=".8" marker-end="url(#ar)"/>'
             f'<text x="{(X(fr)+xc)/2:.1f}" y="{Y(0.12)-4:.1f}" class="ct" text-anchor="middle">{M["lead_red_h"]:.0f} h</text>')
    o.insert(1, f'<defs><marker id="ar" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L6,3 L0,6 z" fill="{INK}"/></marker></defs>')
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- SVG: nearest neighbours of one live report (real cosines)
def convergence_svg(w=330, hgt=214):
    """Radial plot: the live Gujarati query at the centre; its 5 nearest labelled reports from lab_score.json.
    Radius = 1 − cosine (lens space). Angles are only for legibility."""
    lab = json.loads((REPO / "extra/video/assets/data/lab_score.json").read_text())
    nb = lab["neighbours"]
    names = {"pa": "Punjabi", "gu": "Gujarati", "hi": "Hindi", "te": "Telugu", "mr": "Marathi", "en": "English"}
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {hgt}" class="chart">']
    cx, cy, S = 168, 100, 170
    for r in (0.25, 0.5):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r*S:.0f}" fill="none" stroke="{GREY}" stroke-width=".6" stroke-dasharray="2 3"/>')
        o.append(f'<text x="{cx + r*S*0.71 + 2:.0f}" y="{cy + r*S*0.71 + 8:.0f}" class="ct">cos {1-r:.2f}</text>')
    angs = [-160, -70, 175, 145, -20]
    for (n, a) in zip(nb, angs):
        rr = (1 - n["cos"]) * S
        x, y = cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))
        mode_c = ORANGE if n["gold"] == "F1" else AMBER
        o.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{INK}" stroke-width=".8"/>')
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{mode_c}" stroke="{PAPER}" stroke-width="1.5"/>')
        anchor = "end" if x < cx else "start"
        dx = -8 if anchor == "end" else 8
        o.append(f'<text x="{x+dx:.1f}" y="{y+3:.1f}" class="ct b" text-anchor="{anchor}">{names.get(n["language"], n["language"])} {n["cos"]:.3f}</text>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="7" fill="{INK}"/><circle cx="{cx}" cy="{cy}" r="12" fill="none" stroke="{ORANGE}" stroke-width="1.2"/>')
    o.append(f'<text x="{cx}" y="{cy+26}" class="ct b" text-anchor="middle">QUERY · GUJARATI</text>')
    ly = hgt - 10
    o.append(f'<circle cx="14" cy="{ly-3}" r="4.5" fill="{ORANGE}"/><text x="22" y="{ly}" class="ct">gold F1 cable</text>')
    o.append(f'<circle cx="108" cy="{ly-3}" r="4.5" fill="{AMBER}"/><text x="116" y="{ly}" class="ct">gold F2 joint</text>')
    o.append(f'<text x="{w-8}" y="{ly}" class="ct b" text-anchor="end">RADIUS = 1 − cos</text>')
    o.append("</svg>")
    return "\n".join(o), lab


# ---------------------------------------------------------------- language atlas
LANGS = [
    # code, English, autonym, script, css-class
    ("gu", "Gujarati", "ગુજરાતી", "Gujarati", "gujr"),
    ("hi", "Hindi", "हिन्दी", "Devanagari", "deva"),
    ("en", "English", "English", "Latin", "latn"),
    ("mr", "Marathi", "मराठी", "Devanagari", "deva"),
    ("hinglish", "Hinglish", "Hinglish", "Latin (code-mixed)", "latn"),
    ("ta", "Tamil", "தமிழ்", "Tamil", "taml"),
    ("bn", "Bengali", "বাংলা", "Bengali", "beng"),
    ("or", "Odia", "ଓଡ଼ିଆ", "Odia", "orya"),
    ("ml", "Malayalam", "മലയാളം", "Malayalam", "mlym"),
    ("te", "Telugu", "తెలుగు", "Telugu", "telu"),
    ("pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi", "guru"),
    ("kn", "Kannada", "ಕನ್ನಡ", "Kannada", "knda"),
    ("ur", "Urdu", "اردو", "Perso-Arabic", "arab"),
    ("as", "Assamese", "অসমীয়া", "Bengali–Assamese", "beng"),
    ("ne", "Nepali", "नेपाली", "Devanagari", "deva"),
    ("kok", "Konkani", "कोंकणी", "Devanagari", "deva"),
    ("mai", "Maithili", "मैथिली", "Devanagari", "deva"),
    ("doi", "Dogri", "डोगरी", "Devanagari", "deva"),
    ("brx", "Bodo", "बड़ो", "Devanagari", "deva"),
    ("sa", "Sanskrit", "संस्कृतम्", "Devanagari", "deva"),
    ("ks", "Kashmiri", "کٲشُر", "Perso-Arabic", "arab"),
    ("sd", "Sindhi", "سنڌي", "Perso-Arabic", "arab"),
    ("mni", "Manipuri", "ꯃꯤꯇꯩꯂꯣꯟ", "Meitei Mayek", "mtei"),
    ("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "Ol Chiki", "olck"),
]
BL = T0["by_language"]


def tier(code):
    n = BL.get(code, {}).get("n", 0)
    if n >= 15:
        return 1
    if n >= 1:
        return 2
    if val.get((code, "calib"), 0) or exp.get((code, "test"), 0) or rpl.get(code, 0):
        return 3
    return 4


TIER_NAME = {1: "Evaluated · held-out n ≥ 15", 2: "Indicative · held-out n ≤ 3",
             3: "In calibration / demo data · no held-out result", 4: "Model-supported · untested in DaraarVec"}


def atlas_tiles():
    out = []
    for code, en, auto, script, cls in LANGS:
        t = tier(code)
        b = BL.get(code)
        if b:
            ok = b["tp"] + b["tn"]
            stat = f'{ok}/{b["n"]} correct'
        elif t == 3:
            stat = "no test rows"
        else:
            stat = "untested"
        out.append(f'<div class="tile t{t}"><div class="auto {cls}">{auto}</div>'
                   f'<div class="tname">{en}</div><div class="tmeta">{script}</div>'
                   f'<div class="tstat">{stat}</div></div>')
    return "\n".join(out)


def lang_table():
    rows = []
    for code, en, auto, script, cls in LANGS[:13]:
        b = BL.get(code)
        held = b["n"] if b else 0
        cal_n = val.get((code, "calib"), 0)
        demo = exp.get((code, "test"), 0)
        rp = rpl.get(code, 0)
        evidence = f"test {held} · calib {cal_n} · demo {demo} · replay {rp}"
        t = tier(code)
        if b:
            a = (b["tp"] + b["tn"]) / b["n"]
            bar = (f'<span class="bar"><i style="width:{a*100:.0f}%"></i></span>'
                   f'<b>{a:.2f}</b> <span class="muted">({b["tp"]+b["tn"]}/{b["n"]})</span>')
            status = "Evaluated" if t == 1 else "Indicative only"
        else:
            bar = '<span class="muted">—</span>'
            status = "Not evaluated"
        rows.append(f'<tr class="r{t}"><td><b>{en}</b></td><td>{script}</td><td class="mono">{evidence}</td>'
                    f'<td>{status}</td><td class="accc">{bar}</td></tr>')
    rows.append('<tr class="r4"><td><b>11 others</b></td><td>various</td><td class="mono">none</td>'
                '<td>Untested</td><td><span class="muted">Param 2 supports them; DaraarVec has no data</span></td></tr>')
    return "\n".join(rows)


# ---------------------------------------------------------------- assemble
def main():
    bridge = bridge_svg()
    press = pressure_svg()
    conv, lab = convergence_svg()
    for name, svg in (("bridge_signal", bridge), ("replay_pressure", press), ("embedding_convergence", conv)):
        (DIA / f"{name}.svg").write_text(svg)

    tiers = collections.Counter(tier(c) for c, *_ in LANGS)
    ev_langs = [en for c, en, *_ in LANGS if tier(c) == 1]
    ind_langs = [en for c, en, *_ in LANGS if tier(c) == 2]
    data_langs = [en for c, en, *_ in LANGS if tier(c) == 3]

    by_tier = T0["by_tier"]
    tier_rows = "".join(
        f'<tr><td>{k.replace("_", " ")}</td><td class="mono">{v["n"]}</td><td><span class="bar"><i style="width:{v["accuracy"]*100:.0f}%"></i></span> <b>{v["accuracy"]:.2f}</b></td></tr>'
        for k, v in by_tier.items())

    V = {
        "BRIDGE": bridge, "PRESSURE": press, "CONVERGENCE": conv,
        "ATLAS": atlas_tiles(), "LANGTABLE": lang_table(), "TIERROWS": tier_rows,
        "P": pct(T0["precision"]), "R": pct(T0["recall"]), "F1": pct(T0["f1"]), "ACC": f"{acc:.3f}",
        "TP": T0["tp"], "FP": T0["fp"], "FN": T0["fn"], "TN": T0["tn"], "NTEST": T0["n_test"],
        "NCAL": ev["n_calib"], "NTESTLANGS": len([k for k in BL if k != "hinglish"]), "NALERTS": T0["tp"] + T0["fp"], "MODEACC": pct(T0["mode_accuracy"]),
        "LAMBDA": pct(cal["lambda"]), "TAU": pct(cal["tau"]), "ALPHA": pct(cal["alpha"]),
        "LEADRED": f'{M["lead_red_h"]:.0f}', "LEADAMBER": f'{M["lead_amber_h"]:.0f}',
        "BEFORERED": M["reports_before_red"], "NREP": A["n_reports"], "NSTRUCT": A["n_structural"],
        "NCLUST": A["n_clusters"], "NSCRIPTS": len(A["scripts"]), "NLANGREPLAY": len(rpl),
        "NDEPTS": len(rep["conventional"]["departments"]),
        "EVLANGS": ", ".join(ev_langs), "INDLANGS": ", ".join(ind_langs), "DATALANGS": ", ".join(data_langs),
        "NT1": tiers[1], "NT2": tiers[2], "NT3": tiers[3], "NT4": tiers[4],
        "LABM": f'{lab["margin_score"]:.3f}', "LABMAX": f'{lab["max_fail_cos"]:.3f}', "LABN0": f'{lab["n0_cos"]:.3f}',
        "LABVOTE": f'{lab["knn_vote"]:.1f}', "LABTEXT": lab["text"],
        "SHOT_LAB_VERDICT": shot("app_signal_lab.jpg", 193, 276, 753, 592, 350, alt="Signal Lab verdict"),
        "SHOT_LAB_NEIGH": shot("app_signal_lab.jpg", 764, 505, 1381, 675, 372, alt="Signal Lab nearest reports"),
        "SHOT_GENEALOGY": shot("app_genealogy.jpg", 193, 78, 1152, 612, 400, alt="Incident Genealogy"),
        "SHOT_INSPECTION": shot("app_inspection.jpg", 210, 305, 985, 640, 372, alt="Inspection Brief"),
        "SHOT_EVAL": shot("app_precision_recall.jpg", 193, 236, 1381, 787, 560, alt="Precision & Recall screen"),
        "SHOT_REPLAY": shot("app_replay.jpg", 193, 214, 1381, 700, 560, alt="Morbi replay evidence bridge"),
        "SHOT_EVAL_SMALL": shot("app_precision_recall.jpg", 193, 410, 880, 745, 306, alt="Precision & Recall beeswarm"),
        "SHOT_REPLAY_SMALL": shot("app_replay.jpg", 193, 214, 1162, 610, 306, alt="Morbi replay evidence bridge"),
        "SHOT_IMPL": shot("app_implementation.jpg", 193, 240, 1381, 412, 560, alt="Implementation screen"),
    }
    html = (SRC / "dossier.template.html").read_text()
    for k, v in V.items():
        html = html.replace("{{" + k + "}}", str(v))
    assert "{{" not in html, [l for l in html.splitlines() if "{{" in l][:3]
    (SRC / "dossier.html").write_text(html)
    (SRC / "facts.json").write_text(json.dumps({k: v for k, v in V.items() if not isinstance(v, str) or len(v) < 200},
                                               ensure_ascii=False, indent=1, default=str))
    print("ok", {k: V[k] for k in ("P", "R", "F1", "ACC", "LEADRED", "BEFORERED", "NT1", "NT2", "NT3", "NT4")})


if __name__ == "__main__":
    main()
