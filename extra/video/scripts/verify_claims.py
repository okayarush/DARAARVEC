"""Verifies that every number on screen is sourced. Exit code 1 on any mismatch.

1. Re-derives film_data.json values from the app's own outputs/ files (not from the API dumps) and compares.
2. Lists every digit literal that appears inside JSX text in compositions/*.tsx; each must be in ALLOWED_LITERALS
   (historical facts or structural labels), anything else fails.
Run: python3 scripts/verify_claims.py
"""
import json
import re
import sys
from pathlib import Path

ok = True
fd = json.load(open("assets/film_data.json"))
rep = json.load(open("../../evaluation/outputs/eval_report.json"))
cal = next(t for t in rep["thresholds"] if t.get("calibrated"))
calib = json.load(open("../../evaluation/outputs/calibration.json"))


def check(name, got, want):
    global ok
    good = got == want
    ok &= good
    print(f"{'OK ' if good else 'BAD'} {name}: film={got} source={want}")


e = fd["eval"]
for k in ("tp", "fp", "fn", "tn"):
    check(f"eval.{k}", e[k], cal[k])
check("eval.precision", e["precision"], round(cal["precision"], 2))
check("eval.recall", e["recall"], round(cal["recall"], 2))
check("eval.f1", e["f1"], round(cal["f1"], 2))
check("eval.accuracy", e["accuracy"], round((cal["tp"] + cal["tn"]) / rep["n_test"], 3))
check("eval.n_test", e["n_test"], rep["n_test"])
check("eval.synthetic", e["synthetic"], rep["synthetic_data"])
check("calibration.tau", fd["calibration"]["tau"], calib["tau"])
check("calibration.lambda", fd["calibration"]["lambda"], calib["lambda"])
check("model", fd["model"], rep["model_id"])

rp = json.load(open("assets/data/replay.json"))
check("replay.first_red", fd["replay"]["first_red"], rp["metrics"]["first_red"])
check("replay.lead_red_h", fd["replay"]["lead_red_h"], rp["metrics"]["lead_red_h"])
check("replay.params.tau (live server used v3 calibration)", rp["params"]["tau"], calib["tau"])
check("replay.params.lam", rp["params"]["lam"], calib["lambda"])
lab = json.load(open("assets/data/lab_score.json"))
check("lab.margin", fd["lab"]["margin"], round(lab["margin_score"], 3))
check("lab.class", fd["lab"]["classification"], lab["classification"])

# historical facts / labels allowed as literals (source noted)
# Act 02 "already reported": the 21-day window and the GR citation must match the text captured from the public
# Aaple Sarkar homepage (footage/portals/portals.json, written by scripts/capture_portals.mjs).
portal = json.load(open("footage/portals/portals.json"))
pend = portal["mh_home_en"]["boxes"]["pending"]["text"]
days = int(re.search(r"const DAYS = (\d+)", Path("compositions/Act02Reported.tsx").read_text()).group(1))
for claim, needle in ((f"DAYS={days}", f"within {days} days"), ("GR 24 AUG 2016", "August 24, 2016"), ("PART B, SR 6", "Section-B, Sr No-6")):
    good = needle in pend
    ok &= good
    print(("OK " if good else "BAD"), f"portal text: {claim!r} ← {needle!r} in captured Aaple Sarkar homepage")

ALLOWED_LITERALS = {
    "GR DATED 24 AUG 2016 · PART B, SR 6 · AS QUOTED ON THE PORTAL": "checked above against the captured portal text",
    "OCTOBER 30, 2022": "historical (README 'VERIFIED HISTORICAL')", "135 LIVES LOST.": "historical",
    "30 OCT 2022 · ~18:30 IST": "historical (app replay meta)", "COLLAPSE · 30 OCT 2022 · ~18:30 IST": "historical",
    "22.8183° N · 70.8429° E": "OSM origin of the Jhulto Pul (assets/data/morbi_osm.json)",
    "JHULTO PUL SUSPENSION BRIDGE · 30 OCT 2022 · ~18:30 IST": "historical",
    "PARAM 2 ·": "model name", "+1 CALL": "logs/param2_calls.jsonl entry at capture time",
    "HARMONIC MEAN": "", "SOLE MODEL: BHARATGEN PARAM 2 EMBEDDING": "credit line, model name", "BHARATGEN PARAM2-EMBEDDING-1.4B": "model id",
}
pat = re.compile(r">([^<>{}=;()&?\[\]\n]*\d[^<>{}=;()&?\[\]\n]*)<")   # JSX text only, not code
for p in sorted(Path("compositions").glob("*.tsx")):
    for m in pat.finditer(p.read_text()):
        s = m.group(1).strip()
        if not s:
            continue
        allowed = any(a in s or s in a for a in ALLOWED_LITERALS)
        ok &= allowed
        print(f"{'OK ' if allowed else 'BAD'} literal in {p.name}: {s!r}")
print("ALL CLAIMS SOURCED" if ok else "UNSOURCED CLAIMS FOUND")
sys.exit(0 if ok else 1)
