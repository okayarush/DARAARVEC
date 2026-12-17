"""Static HTML render of the Phase 6 outputs (inline SVG, no JS, no external assets).

Assumption: the repo had no Drift Chart / triage UI yet, so this file is the surface for the new signals;
the JSON files it reads are the contract for whichever UI is built later.
"""
from __future__ import annotations

import html
import math

import numpy as np

from daraarvec.config import STRESS_AMBER, STRESS_RED

C = {"GREEN": "#2f7d4f", "AMBER": "#c98a00", "RED": "#c2362b", "ink": "#1d2329", "muted": "#66707a",
     "grid": "#e3e6ea", "jerk": "#6a4fb3", "ref": "#9aa3ad", "bg": "#fbfaf8"}


def _e(x) -> str:
    return html.escape(str(x))


def _path(xs, ys) -> str:
    pts = [(x, y) for x, y in zip(xs, ys) if not (math.isnan(x) or math.isnan(y))]
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) if pts else ""


def drift_svg(dc: dict, w=900, h=320) -> str:
    L, R, T, B = 48, 56, 16, 34
    hrs = np.array(dc["hourly"]["hours"], float)
    st = np.array(dc["hourly"]["stress"], float)
    span = max(hrs.max(initial=1), 1)
    X = lambda t: L + (w - L - R) * t / span
    Y = lambda s: T + (h - T - B) * (1 - s)
    pts = dc["points"]
    from datetime import datetime
    t0 = datetime.fromisoformat(dc["reopening"])
    ph = [(datetime.fromisoformat(p["timestamp"]) - t0).total_seconds() / 3600 for p in pts]
    jk = np.array([p["jerk"] for p in pts], float)
    jmax = max(abs(jk).max(initial=1e-9), 1e-9)
    YJ = lambda j: T + (h - T - B) * (0.5 - 0.45 * j / jmax)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Drift chart">']
    for sp in dc["jerk_shading"]:
        a = (datetime.fromisoformat(sp["start"]) - t0).total_seconds() / 3600
        b = (datetime.fromisoformat(sp["end"]) - t0).total_seconds() / 3600
        out.append(f'<rect x="{X(a) - 3:.1f}" y="{T}" width="{max(X(b) - X(a), 0) + 6:.1f}" height="{h - T - B}" '
                   f'fill="{C["jerk"]}" opacity="0.10"/>')
    for s, lab in ((STRESS_AMBER, "AMBER"), (STRESS_RED, "RED")):
        out.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(s):.1f}" y2="{Y(s):.1f}" stroke="{C[lab]}" stroke-dasharray="4 4" stroke-width="1"/>'
                   f'<text x="{L + 4}" y="{Y(s) - 4:.1f}" fill="{C[lab]}" font-size="11">{lab} {s}</text>')
    for d in range(0, int(span) + 1, 24):
        out.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{T}" y2="{h - B}" stroke="{C["grid"]}"/>'
                   f'<text x="{X(d):.1f}" y="{h - B + 16}" text-anchor="middle" font-size="11" fill="{C["muted"]}">'
                   f'{t0.strftime("%b")} {t0.day + d // 24}</text>')
    out.append(f'<path d="{_path([X(t) for t in ph], [YJ(j) for j in jk])}" fill="none" stroke="{C["jerk"]}" '
               f'stroke-width="1.5" opacity="0.85"/>')
    out.append(f'<path d="{_path([X(t) for t in hrs], [Y(s) for s in st])}" fill="none" stroke="{C["ink"]}" stroke-width="2.2"/>')
    for t, p in zip(ph, pts):
        col = C[p["asset_alert_level"]]
        r = 4.5 if p["classification"] == "Structural Risk" else 2.5
        ring = f' stroke="{C["jerk"]}" stroke-width="2"' if p["jerk_escalated"] else ""
        out.append(f'<circle cx="{X(t):.1f}" cy="{Y(p["stress"]):.1f}" r="{r}" fill="{col}"{ring}>'
                   f'<title>{_e(p["timestamp"])} · s={p["stress"]:.2f} · ds/dt={p["velocity"]:.3f} · d²s/dt²={p["jerk"]:.4f}'
                   f'{" · jerk-escalated" if p["jerk_escalated"] else ""}</title></circle>')
    cx = X(span)
    out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{T}" y2="{h - B}" stroke="{C["RED"]}" stroke-width="2"/>'
               f'<text x="{cx - 4:.1f}" y="{T + 12}" text-anchor="end" font-size="11" fill="{C["RED"]}">collapse</text>')
    out.append(f'<text x="{w - R + 6}" y="{T + 10}" font-size="10" fill="{C["jerk"]}">d²s/dt²</text>'
               f'<text x="{L - 8}" y="{T + 10}" text-anchor="end" font-size="10" fill="{C["ink"]}">s(t)</text></svg>')
    return "".join(out)


def spark(curve, ref, w=260, h=70) -> str:
    n = max(len(ref), len(curve))
    X = lambda i: 4 + (w - 8) * i / max(n - 1, 1)
    Y = lambda s: 4 + (h - 8) * (1 - s)
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<path d="{_path([X(i) for i in range(len(ref))], [Y(s) for s in ref])}" fill="none" stroke="{C["ref"]}" stroke-width="1.5" stroke-dasharray="3 3"/>'
            f'<path d="{_path([X(i) for i in range(len(curve))], [Y(s) for s in curve])}" fill="none" stroke="{C["ink"]}" stroke-width="2"/></svg>')


def render_html(dc, tq, cl, cc, ev, sh) -> str:
    badge = lambda b: f'<span class="b b-{b.lower()}">{b}</span>'
    lvl = lambda l: f'<span class="lvl" style="background:{C[l]}">{l}</span>'
    rows = "".join(
        f'<tr><td>{lvl(r["alert_level"])}</td><td class="mono">{_e(r["token_id"])}</td><td>{_e(r["asset_id"])}</td>'
        f'<td>{_e(r["failure_mode"] or "—")}</td><td class="num">{r["margin_score"]:.2f}</td>'
        f'<td>{badge(r["confidence_badge"])} <span class="num">{r["confidence_score"]:.2f}</span></td>'
        f'<td class="num">{r["recurrence_count"] or "—"}</td><td class="num">{r["jerk"]:+.4f}</td>'
        f'<td>{_e(", ".join(r["escalated_by"]) or "")}</td><td class="txt">{_e(r["raw_text"])}</td></tr>'
        for r in tq if r["classification"] == "Structural Risk")
    crow = "".join(f'<tr><td class="mono">{_e(c["cluster_id"])}</td><td>{_e(",".join(c["failure_modes"]))}</td>'
                   f'<td class="num">{c["size"]}</td><td>{_e(", ".join(c["scripts"]))}</td>'
                   f'<td class="num">{c["recurrence_count"]}</td><td class="mono">{_e(" ".join(d[5:] for d in c["recurrence_days"]))}</td></tr>'
                   for c in cl)
    evs = "".join(
        f'<div class="card"><h4>{_e(s["action"]).upper()} · {_e(s["update"]["failure_mode"])} · anchor moved '
        f'{s["update"]["anchor_shift_deg"]:.1f}° (η={s["update"]["eta"]})</h4>'
        f'<p class="q">Reviewed: “{_e(s["reviewed"]["raw_text"])}” <span class="num">margin {s["reviewed"]["margin_before"]:+.3f} → {s["reviewed"]["margin_after"]:+.3f}</span></p>'
        f'<p class="q">Held-out ({_e(s["held_out"]["language"])}, cos {s["held_out"]["cos_to_reviewed"]:.2f}): “{_e(s["held_out"]["raw_text"])}” '
        f'<span class="num">margin {s["held_out"]["margin_before"]:+.3f} → <b>{s["held_out"]["margin_after"]:+.3f}</b> (τ={s["held_out"]["tau"]})</span></p>'
        f'<p class="muted">Whole test split: precision {s["test_split_before"]["precision"]:.3f} → {s["test_split_after"]["precision"]:.3f}, '
        f'recall {s["test_split_before"]["recall"]:.3f} → {s["test_split_after"]["recall"]:.3f}</p></div>'
        for s in ev["steps"])
    shs = "".join(
        f'<div class="card sh"><h4>{_e(a["asset_id"])}</h4><p class="muted">{_e(a["profile"])} · {a["n_structural"]}/{a["n_reports"]} structural</p>'
        f'{spark(a["curve"], sh["reference"]["curve"])}'
        f'<p>Shadow Index <b class="num">{a["shadow_index"]:.2f}</b> <span class="muted">(shape {a["corr"]:+.2f} · level {a["level"]:.2f})</span><br>'
        f'{"<b style=color:" + C["RED"] + ">Morbi shadow</b> from hour " + str(a["first_shadow_flag_hour"]) if a["flagged"] else "no Morbi shadow"}'
        f' · own first RED: {a["own_first_red_hour"] if a["own_first_red_hour"] is not None else "none"} h</p></div>'
        for a in sh["assets"])
    bb = cc["by_badge"]
    conf_line = " · ".join(f'{badge(k)} n={v["n"]}, accuracy {v["accuracy"]:.2f}' for k, v in bb.items() if v["n"])
    fr0, fr1 = dc["first_red_without_jerk"], dc["first_red_with_jerk"]
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>DaraarVec — Advanced Signals</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>
body{{font:14px/1.45 system-ui,-apple-system,"Segoe UI","Noto Sans","Noto Sans Gujarati","Noto Sans Devanagari",sans-serif;color:{C["ink"]};background:{C["bg"]};margin:0}}
main{{max-width:1180px;margin:0 auto;padding:28px 24px 60px}} h1{{font-size:22px;margin:0 0 2px}} h2{{font-size:16px;margin:34px 0 8px;border-bottom:1px solid {C["grid"]};padding-bottom:6px}}
h4{{margin:0 0 6px;font-size:13px}} .muted{{color:{C["muted"]}}} .num,.mono{{font-variant-numeric:tabular-nums}} .mono{{font-family:ui-monospace,Menlo,monospace;font-size:12px}}
.banner{{background:#fff;border-left:4px solid {C["RED"]};padding:10px 14px;margin:14px 0;font-weight:600}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:12.5px}} th,td{{padding:6px 8px;border-bottom:1px solid {C["grid"]};text-align:left;vertical-align:top}}
th{{font-weight:600;color:{C["muted"]};font-size:11.5px;text-transform:uppercase;letter-spacing:.03em}} td.num{{text-align:right}} td.txt{{max-width:380px}}
.lvl{{color:#fff;border-radius:3px;padding:1px 6px;font-size:11px;font-weight:600}}
.b{{border-radius:10px;padding:1px 7px;font-size:10.5px;font-weight:700;letter-spacing:.03em}} .b-high{{background:#e2f1e7;color:{C["GREEN"]}}}
.b-contested{{background:#fbf0d6;color:#8a5f00}} .b-low{{background:#f8e0de;color:{C["RED"]}}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}} .card{{background:#fff;border:1px solid {C["grid"]};border-radius:6px;padding:12px 14px}}
.q{{margin:4px 0}} svg{{width:100%;height:auto;background:#fff;border:1px solid {C["grid"]};border-radius:6px}} .sh svg{{width:auto}}
.legend span{{margin-right:14px}} .sw{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}}
</style></head><body><main>
<h1>DaraarVec · Advanced Signals</h1><p class="muted">Sole AI model: BharatGen Param2 Embedding · zero LLMs · every signal below is vector arithmetic on its embeddings · synthetic data</p>
<div class="banner">{_e(dc["counterfactual_banner"] or "No RED alert in replay")}</div>
<h2>Drift Chart — Morbi replay, s(t) with d²s/dt²</h2>
<p class="legend muted"><span><i class="sw" style="background:{C["ink"]}"></i>Collapse Pressure s(t)</span><span><i class="sw" style="background:{C["jerk"]}"></i>d²s/dt² (right scale) · shaded where d²s/dt² &gt; θ</span><span>ringed dots: jerk-escalated AMBER→RED</span></p>
{drift_svg(dc)}
<p class="muted">First RED without jerk: {_e(fr0["timestamp"])} ({fr0["lead_hours"]} h before collapse) · with jerk: {_e(fr1["timestamp"])} ({fr1["lead_hours"]} h, trigger: {_e(fr1["trigger"])})</p>
<h2>Structural Triage Queue — export batch</h2>
<p class="muted">Confidence = k-NN label agreement around each report (same similarity matrix as clustering). Held-out check: {conf_line} · AUROC(confidence → correct) {cc["auroc_confidence_vs_correct"]:.2f}</p>
<table><thead><tr><th>Alert</th><th>Token</th><th>Asset</th><th>Mode</th><th>Margin</th><th>Confidence</th><th>Recurs (days)</th><th>d²s/dt²</th><th>Escalated by</th><th>Citizen report (original)</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Incident clusters with recurrence</h2>
<table><thead><tr><th>Cluster</th><th>Mode</th><th>Size</th><th>Scripts</th><th>Recurrence</th><th>Days</th></tr></thead><tbody>{crow}</tbody></table>
<h2>Evidential Drift — engineer feedback moves the anchor</h2>
<p class="muted">Weighted-centroid nudge, η decays per update, max {ev["max_drift_deg"]}° from the PRD anchor. Every update logged with before/after vectors: <span class="mono">{_e(ev["update_log"])}</span></p>
<div class="cards">{evs}</div>
<h2>Morbi Shadow Index — zero-shot trajectory match</h2>
<p class="muted">Dashed: Morbi pre-collapse s(t) (reference). Solid: other asset, aligned at its own onset. Live flag needs ≥48 h of history and index ≥ {sh["flag_threshold"]} held for 6 h.</p>
<div class="cards">{shs}</div>
</main></body></html>"""
