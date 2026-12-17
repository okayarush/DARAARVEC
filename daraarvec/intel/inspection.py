"""Inspection Intelligence Engine: deterministic, evidence-linked checklists. No generated text.

Checklist items are fixed templates (data/inspection_checklists.json) keyed by failure mode. A brief
orders active modes by their fingerprint pressure and attaches, to every item, the citizen reports
(token_id, original text, margin) that activated that mode.
"""
from __future__ import annotations

import json
import os

CHECKLISTS_PATH = "data/inspection_checklists.json"
DISCLAIMER = ("Prioritisation aid only. Every item requires on-site verification by a qualified structural "
              "engineer; DaraarVec does not assess structural capacity.")


def load_checklists(path: str = CHECKLISTS_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def build_brief(asset_id: str, alert_level: str, fingerprint: list[dict], reports: list[dict],
                checklists: dict | None = None) -> dict:
    cl = checklists or load_checklists()
    sections = []
    for fp in sorted(fingerprint, key=lambda f: -f["pressure"]):
        ev = [r for r in reports if r["failure_mode"] == fp["mode"]]
        if not ev:
            continue
        tpl = cl[fp["mode"]]
        ev_sorted = sorted(ev, key=lambda r: -r["margin_score"])
        evidence = [{"token_id": r["token_id"], "timestamp": r["timestamp"], "text": r["raw_text"],
                     "script": r["script"], "margin": round(r["margin_score"], 3), "cluster_id": r["cluster_id"]}
                    for r in ev_sorted]
        sections.append({
            "mode": fp["mode"], "title": tpl["title"], "priority": len(sections) + 1,
            "basis": (f"{fp['mode']} activated by {fp['n_reports']} report(s), {fp['n_independent']} independent "
                      f"observation(s) in {len(fp['scripts'])} script(s); pressure {fp['pressure']:.2f} "
                      f"(≥{fp['band_low']:.2f} without its strongest observation); evidence {fp['evidence']}."),
            "items": [{"id": f"{fp['mode']}.{i + 1}", "action": it["action"], "why": it["why"],
                       "evidence_tokens": [e["token_id"] for e in evidence[:4]]}
                      for i, it in enumerate(tpl["items"])],
            "evidence": evidence,
        })
    return {"asset_id": asset_id, "alert_level": alert_level, "sections": sections,
            "disclaimer": DISCLAIMER, "source": os.path.basename(CHECKLISTS_PATH),
            "generation": "deterministic template + linked citizen evidence; no generative model"}
