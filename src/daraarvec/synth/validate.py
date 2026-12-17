"""Phase 4 — validator for the SYNTHETIC Morbi dataset. Exit code 1 on any failed check.

    python -m daraarvec.synth.validate
"""
from __future__ import annotations

import csv
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from daraarvec.config import CLASS_ROUTINE, CLASS_STRUCTURAL, FAILURE_IDS
from daraarvec.synth import build_datasets as B

TOKEN_RE = re.compile(r"^GJ-2022-\d{5}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30$")
DEPTS = set(B.DEPTS.values())
TIERS = set(B.TIERS.values())
MANDATORY_LANGS = {"gu", "hi", "mr", "hinglish", "en"}
EXTRA_LANGS = {"bn", "ta", "te", "kn", "ml", "pa", "or", "ur"}
LANG_SCRIPT = {"gu": "Gujarati", "hi": "Devanagari", "mr": "Devanagari", "bn": "Bengali", "pa": "Gurmukhi",
               "or": "Oriya", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "ur": "Arabic",
               "en": "Latin", "hinglish": "Latin"}
FORBIDDEN = ("oxidation", "oxidised", "oxidized", "resonance", "resonant", "scour", "dead load", "deadload",
             "ऑक्सीडेशन", "रेज़ोनेंस", "रेजोनेंस", "स्कॉर", "डेड लोड", "ઓક્સિડેશન", "રેઝોનન્સ", "ડેડ લોડ")
EN_FORBIDDEN_MAX = 2

errors: list[str] = []
warnings: list[str] = []


def check(cond: bool, msg: str) -> bool:
    if not cond:
        errors.append(msg)
    return cond


def read_csv(path: Path, expected_header: list[str]) -> list[dict]:
    raw = path.read_bytes()
    check(not raw.startswith(b"\xef\xbb\xbf"), f"{path.name}: has BOM")
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    check(rows[0] == expected_header, f"{path.name}: header {rows[0]} != {expected_header}")
    for i, r in enumerate(rows[1:], 2):
        check(len(r) == len(expected_header), f"{path.name}:{i}: {len(r)} fields")
    return [dict(zip(expected_header, r)) for r in rows[1:]]


def check_grievance(name: str, recs: list[dict]) -> None:
    for r in recs:
        tid = r["token_id"]
        check(bool(TOKEN_RE.match(tid)), f"{name}: bad token_id {tid}")
        check(bool(TS_RE.match(r["timestamp"])), f"{name}: bad timestamp {r['timestamp']} ({tid})")
        check(r["declared_department"] in DEPTS, f"{name}: bad department {r['declared_department']} ({tid})")
        check(bool(r["raw_text"].strip()) and bool(r["asset_id"]) and bool(r["ward_or_location"]),
              f"{name}: empty field ({tid})")
    check(len({r["token_id"] for r in recs}) == len(recs), f"{name}: duplicate token_id")


def check_labels(name: str, recs: list[dict], split_required: bool = True) -> None:
    for r in recs:
        tid = r.get("token_id") or r.get("label", "")
        mode = r["gold_failure_mode"]
        check(mode in (*FAILURE_IDS, "N0"), f"{name}: bad gold_failure_mode {mode} ({tid})")
        check(r["gold_label"] == (CLASS_ROUTINE if mode == "N0" else CLASS_STRUCTURAL),
              f"{name}: gold_label/mode mismatch ({tid})")
        check(r["language"] in LANG_SCRIPT, f"{name}: unknown language {r['language']} ({tid})")
        if "tier" in r:
            check(r["tier"] in TIERS, f"{name}: bad tier {r['tier']} ({tid})")
            if r["tier"] == "emotional_nonstructural":
                check(mode == "N0", f"{name}: emotional row not Routine ({tid})")
            if r["tier"] == "clear_failure":
                check(mode != "N0", f"{name}: clear_failure row is N0 ({tid})")
            if r["tier"] == "clear_noise":
                check(mode == "N0", f"{name}: clear_noise row is structural ({tid})")
        if split_required:
            check(r["split"] in ("calib", "test"), f"{name}: bad split ({tid})")


def check_dup_groups(name: str, recs: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in recs:
        if r["duplicate_group"]:
            check(bool(re.match(r"^DG\d{2}$", r["duplicate_group"])), f"{name}: bad dg id {r['duplicate_group']}")
            groups[r["duplicate_group"]].append(r)
    for g, members in groups.items():
        check(2 <= len(members) <= 4, f"{name}: {g} has {len(members)} members")
        check(len({m["language"] for m in members}) == len(members), f"{name}: {g} repeats a language")
        check(len({m["gold_failure_mode"] for m in members}) == 1, f"{name}: {g} mixes modes")
        check(len({m["asset_id"] for m in members}) == 1, f"{name}: {g} mixes assets")
        if "tier" in members[0]:
            check(len({m["tier"] for m in members}) == 1, f"{name}: {g} mixes tiers")
        if "split" in members[0]:
            check(len({m["split"] for m in members}) == 1, f"{name}: {g} straddles splits")
    return groups


def check_text_rules(name: str, recs: list[dict], tag_script, latin_variant) -> None:
    en_hits = 0
    for r in recs:
        low = r["raw_text"].lower()
        hits = [w for w in FORBIDDEN if w in low]
        if r["language"] == "en":
            en_hits += len(hits)
        else:
            check(not hits, f"{name}: forbidden anchor vocabulary {hits} in {r['language']} row {r.get('token_id', '')}")
        if tag_script is not None:
            got = tag_script(r["raw_text"])
            want = LANG_SCRIPT[r["language"]]
            if want != "Latin":
                check(got == want, f"{name}: tag_script={got} but language={r['language']} ({r.get('token_id', '')})")
            else:
                check(got == "Latin", f"{name}: Latin row tagged {got} ({r.get('token_id', '')})")
                variant = latin_variant(r["raw_text"])
                expect = "Hinglish" if r["language"] == "hinglish" else "English"
                if variant != expect:
                    warnings.append(f"{name}: latin_variant={variant} for {r['language']} row: {r['raw_text'][:60]}")
    check(en_hits <= EN_FORBIDDEN_MAX, f"{name}: {en_hits} anchor-vocabulary hits in English rows (max {EN_FORBIDDEN_MAX})")


def norm_text(t: str) -> str:
    return " ".join(t.casefold().split())


def main() -> int:
    d = B.DATA_DIR
    try:
        from daraarvec.script_tag import latin_variant, tag_script
    except ImportError:
        tag_script = latin_variant = None
        warnings.append("daraarvec.script_tag not found (Phase 1 absent): script self-check skipped")

    # ---- reproducibility: rebuild into a temp dir, compare bytes
    with tempfile.TemporaryDirectory() as tmp:
        B.write_all(Path(tmp))
        for name in B.render_files():
            a, b = (Path(tmp) / name).read_bytes(), (d / name).read_bytes() if (d / name).exists() else b""
            check(a == b, f"{name}: committed file differs from a fresh build (rerun build_datasets)")

    # ---- export
    export = read_csv(d / B.EXPORT_CSV, B.GRIEVANCE_COLS)
    labels = read_csv(d / B.EXPORT_LABELS, ["token_id"] + B.LABEL_COLS)
    check_grievance("export", export)
    check([r["token_id"] for r in export] == [r["token_id"] for r in labels], "export/labels token_id rows differ")
    exp = [{**e, **l} for e, l in zip(export, labels)]
    check_labels("export", exp)
    check(len(exp) == 80, f"export: {len(exp)} rows != 80")
    n_struct = sum(r["gold_label"] == CLASS_STRUCTURAL for r in exp)
    check(n_struct == 32, f"export: {n_struct} structural != 32 (40%)")
    assets = Counter(r["asset_id"] for r in exp)
    check(len(assets) >= 3, "export: < 3 asset_ids")
    check(assets.get("MORBI_JHULTO_PUL", 0) > len(exp) / 2, "export: MORBI_JHULTO_PUL not majority")
    for r in exp:
        dt = datetime.fromisoformat(r["timestamp"])
        check(datetime.fromisoformat("2022-10-20T00:00:00+05:30") <= dt < datetime.fromisoformat("2022-10-31T00:00:00+05:30"),
              f"export: timestamp out of Oct 20–30 window ({r['token_id']})")
    exp_groups = check_dup_groups("export", exp)
    check(len(exp_groups) >= 4, f"export: only {len(exp_groups)} duplicate groups")
    check(MANDATORY_LANGS <= {r["language"] for r in exp}, "export: missing a mandatory language")

    # ---- validation
    val = read_csv(d / B.VALIDATION_CSV, B.GRIEVANCE_COLS + B.LABEL_COLS)
    check_grievance("validation", val)
    check_labels("validation", val)
    check(len(val) >= 200, f"validation: {len(val)} rows < 200")
    s_frac = sum(r["gold_label"] == CLASS_STRUCTURAL for r in val) / len(val)
    check(0.45 <= s_frac <= 0.55, f"validation: structural fraction {s_frac:.2f} not ~50%")
    modes = Counter(r["gold_failure_mode"] for r in val)
    for m in FAILURE_IDS:
        check(modes[m] >= 15, f"validation: {m} has {modes[m]} < 15 rows")
    tiers = Counter(r["tier"] for r in val)
    check(tiers["adversarial_near_miss"] >= 25, "validation: < 25 adversarial_near_miss")
    check(tiers["emotional_nonstructural"] >= 20, "validation: < 20 emotional_nonstructural")
    calib_frac = sum(r["split"] == "calib" for r in val) / len(val)
    check(0.45 <= calib_frac <= 0.55, f"validation: calib fraction {calib_frac:.2f} not ~50%")
    strata: dict[tuple, Counter] = defaultdict(Counter)
    for r in val:
        strata[(r["tier"], r["gold_failure_mode"])][r["split"]] += 1
    for k, c in strata.items():
        check(abs(c["calib"] - c["test"]) <= 3, f"validation: stratum {k} unbalanced {dict(c)}")
    check_dup_groups("validation", val)
    langs = {r["language"] for r in val}
    check(MANDATORY_LANGS <= langs, "validation: missing a mandatory language")
    check(len(langs & EXTRA_LANGS) >= 3, "validation: < 3 extra languages")

    # ---- replay
    lines = (d / B.REPLAY_JSONL).read_text(encoding="utf-8").splitlines()
    meta = json.loads(lines[0]).get("_meta", {})
    check(meta.get("synthetic") is True, "replay: _meta.synthetic missing")
    for k, v in (("asset_id", "MORBI_JHULTO_PUL"), ("reopening", "2022-10-26T00:00:00+05:30"),
                 ("collapse", "2022-10-30T18:30:00+05:30")):
        check(meta.get(k) == v, f"replay: _meta.{k} != {v}")
    check(bool(meta.get("description")), "replay: _meta.description missing")
    rep = [json.loads(x) for x in lines[1:]]
    for r in rep:
        check(list(r) == B.GRIEVANCE_COLS + B.REPLAY_EXTRA, f"replay: bad keys {list(r)}")
    check_grievance("replay", rep)
    check_labels("replay", [{**r, "gold_label": CLASS_ROUTINE if r["gold_failure_mode"] == "N0" else CLASS_STRUCTURAL}
                            for r in rep], split_required=False)
    check(60 <= len(rep) <= 100, f"replay: {len(rep)} reports not in 60–100")
    check({r["asset_id"] for r in rep} == {"MORBI_JHULTO_PUL"}, "replay: not a single asset")
    dts = [datetime.fromisoformat(r["timestamp"]) for r in rep]
    check(dts == sorted(dts), "replay: not sorted by timestamp")
    lo, hi = datetime.fromisoformat(meta["reopening"]), datetime.fromisoformat(meta["collapse"])
    check(all(lo <= t < hi for t in dts), "replay: timestamp outside reopening→collapse window")
    by_day: dict[int, list[str]] = defaultdict(list)
    for r, t in zip(rep, dts):
        by_day[t.day].append(r["gold_failure_mode"])
    days = sorted(by_day)
    check(days == [26, 27, 28, 29, 30], f"replay: days {days}")
    counts = [len(by_day[x]) for x in days]
    check(counts == sorted(counts), f"replay: daily density not rising {counts}")
    for x in (26, 27):
        ms = by_day[x]
        check(sum(m == "N0" for m in ms) / len(ms) >= 0.6, f"replay: Oct {x} not mostly routine")
        check({m for m in ms if m != "N0"} <= {"F1", "F3"}, f"replay: Oct {x} has modes beyond F1/F3")
    for x in (28, 29, 30):
        check(len({m for m in by_day[x] if m != "N0"}) >= 2, f"replay: Oct {x} < 2 distinct modes")
    check({"F1", "F2", "F3", "F4"} <= set(by_day[28] + by_day[29] + by_day[30]), "replay: F1–F4 not all recurring from Oct 28")
    for x in (29, 30):
        c = Counter(m for m in by_day[x] if m != "N0")
        check(c.most_common(1)[0][0] == "F4", f"replay: F4 not dominant on Oct {x}")
    f4_late = sum(m == "F4" for x in (29, 30) for m in by_day[x])
    f4_early = sum(m == "F4" for x in (26, 27, 28) for m in by_day[x])
    check(f4_late > f4_early, "replay: no F4 surge on Oct 29–30")
    check_dup_groups("replay", rep)
    check({"gu", "hi", "mr", "hinglish", "en"} <= {r["language"] for r in rep}, "replay: missing a Module 1 language")

    # ---- presets
    presets = json.loads((d / B.PRESETS_JSON).read_text(encoding="utf-8"))
    check(presets.get("_meta", {}).get("synthetic") is True, "presets: _meta.synthetic missing")
    preset_recs = []
    for tier in ("clear_failure", "clear_noise", "adversarial_near_miss"):
        items = presets.get(tier, [])
        check(4 <= len(items) <= 6, f"presets: {tier} has {len(items)} items")
        for p in items:
            check(set(p) == {"label", "language", "raw_text", "gold_label", "gold_failure_mode"}, f"presets: bad keys {p}")
            preset_recs.append(p)
        check(len({p["language"] for p in items}) >= 2 or tier == "adversarial_near_miss",
              f"presets: {tier} single-language")
    check(len({p["language"] for p in preset_recs}) >= 4, "presets: < 4 languages")
    check_labels("presets", preset_recs, split_required=False)
    texts = {p["raw_text"] for p in preset_recs}
    for verbatim in ("cable wires visibly rusted and two have snapped.",
                     "the new paint on the bridge is peeling and the ticket queue is too long.",
                     "the bridge feels warmer underfoot than it used to",
                     "fewer people are using the river shortcut lately"):
        check(verbatim in texts, f"presets: PRD verbatim example missing: {verbatim}")

    # ---- cross-file: token uniqueness, text disjointness, script/vocab rules
    all_tokens = [r["token_id"] for r in exp + val + rep]
    check(len(all_tokens) == len(set(all_tokens)), "token_id reused across files")
    sets = {"export": exp, "validation": val, "replay": rep, "presets": preset_recs}
    normed = {k: [norm_text(r["raw_text"]) for r in v] for k, v in sets.items()}
    for k, v in normed.items():
        check(len(v) == len(set(v)), f"{k}: duplicate raw_text within file")
    names = list(normed)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ov = set(normed[a]) & set(normed[b])
            check(not ov, f"text overlap {a}/{b}: {sorted(ov)[:3]}")
    for k, v in sets.items():
        check_text_rules(k, v, tag_script, latin_variant)

    print_stats(sets)
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"FAIL  {e}")
    print(f"\n{'OK' if not errors else 'FAILED'}: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


def print_stats(sets: dict[str, list[dict]]) -> None:
    cols = ["rows", "struct%", "F1", "F2", "F3", "F4", "F5", "N0", "clear_f", "noise", "advers", "emot",
            "calib", "test", "DGs", "langs"]
    print("\n" + f"{'file':<11}" + "".join(f"{c:>8}" for c in cols))
    for name, recs in sets.items():
        m = Counter(r["gold_failure_mode"] for r in recs)
        t = Counter(r.get("tier", "") for r in recs)
        s = Counter(r.get("split", "") for r in recs)
        vals = [len(recs), f"{100 * sum(r['gold_failure_mode'] != 'N0' for r in recs) / len(recs):.0f}",
                *(m[x] for x in (*FAILURE_IDS, "N0")),
                t["clear_failure"], t["clear_noise"], t["adversarial_near_miss"], t["emotional_nonstructural"],
                s["calib"], s["test"], len({r.get("duplicate_group") for r in recs} - {"", None}),
                len({r["language"] for r in recs})]
        print(f"{name:<11}" + "".join(f"{v:>8}" for v in vals))
    print()
    for name, recs in sets.items():
        lc = Counter(r["language"] for r in recs)
        print(f"{name:<11} languages: " + ", ".join(f"{k}={v}" for k, v in sorted(lc.items())))


if __name__ == "__main__":
    sys.exit(main())
