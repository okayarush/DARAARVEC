"""Phase 6 end-to-end demo: python -m daraarvec.signals.demo [--out ../evaluation/outputs/phase6]

Writes (all JSON is UI-ready; no UI existed in the repo, so signals_demo.html is a static render of it):
  drift_chart.json      Morbi replay: s(t), ds/dt, d²s/dt² per report + hourly curve + jerk shading spans
  triage_queue.json     export batch as ClassificationOutput (7.2 + jerk, confidence_score, recurrence_count) + badge
  clusters.json         Phase 3 clusters with recurrence_count / recurrence_days
  confidence_check.json does confidence separate right from wrong predictions on the held-out test split?
  evidential_demo.json  flag → confirm → anchor moves → held-out re-score (+ reject case), update log
  shadow_index.json     Morbi reference curve vs 3 synthetic assets, running index, zero-shot flag times
  signals_demo.html     static render of all of the above
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from daraarvec.cluster import cluster_reports, pairwise_similarity, summarize_clusters
from daraarvec.config import CLASS_STRUCTURAL, JERK_THETA, SHADOW_FLAG
from daraarvec.drift import asset_timeline, first_alert
from daraarvec.scoring import classify
from daraarvec.signals.confidence import confidence_badge, neighborhood_confidence, report_label
from daraarvec.signals.jerk import apply_jerk, jerk_shading
from daraarvec.signals.recurrence import annotate_recurrence, recurrence_days, recurrence_severity
from daraarvec.signals.space import ActiveSpace, load_active_space

_RANK = {"GREEN": 0, "AMBER": 1, "RED": 2}


def _dump(obj, path):
    def default(o):
        if isinstance(o, np.generic):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, default=default)


def _score_batch(sp: ActiveSpace, df: pd.DataFrame):
    """Embed + classify + one shared similarity matrix + Phase 3 clusters reusing it."""
    Z = sp.embed(df["raw_text"].tolist())
    res = classify(Z, sp.anchors, sp.lam, sp.tau)
    S = pairwise_similarity(Z)
    flagged = np.array([r.classification == CLASS_STRUCTURAL for r in res])
    asg = cluster_reports(df["token_id"].tolist(), df["asset_id"].tolist(), df["timestamp"].tolist(), Z, flagged,
                          threshold=sp.cluster_threshold, S=S,
                          failure_modes=[r.failure_mode for r in res] if sp.mode_gated else None)
    return Z, res, S, asg


def _jerk_timeline(sp, df, Z, res, asg):
    tl = asset_timeline(df["token_id"].tolist(), df["timestamp"].tolist(), Z, res, sp.anchors,
                        theta_velocity=sp.theta_velocity,
                        cluster_ids=[asg[t] for t in df["token_id"]], stress_model="pressure")
    st = {t: r.classification == CLASS_STRUCTURAL for t, r in zip(df["token_id"], res)}
    return tl, apply_jerk(tl, structural=st)


# ------------------------------------------------------------------------------------------------ 1. drift chart
def drift_chart(sp: ActiveSpace) -> dict:
    from daraarvec.signals.shadow import pressure_curve
    lines = [json.loads(l) for l in open("data/morbi_replay.jsonl", encoding="utf-8")]
    meta, df = lines[0]["_meta"], pd.DataFrame(lines[1:])
    Z, res, S, asg = _score_batch(sp, df)
    tl, jp = _jerk_timeline(sp, df, Z, res, asg)
    base_red, jerk_red = first_alert(tl, "RED"), next((p for p in jp if p.alert_level == "RED"), None)
    grid, curve = pressure_curve(df["timestamp"].tolist(), Z, res, sp.anchors, meta["reopening"], meta["collapse"],
                                 [asg[t] for t in df["token_id"]])
    collapse = datetime.fromisoformat(meta["collapse"])

    def lead(p):
        return None if p is None else round((collapse - datetime.fromisoformat(p.timestamp)).total_seconds() / 3600, 1)
    first = jerk_red if (jerk_red and (base_red is None or jerk_red.hours < base_red.hours)) else base_red
    banner = None
    if first:   # computed, never hard-coded (PRD Module 1)
        t = datetime.fromisoformat(first.timestamp)
        banner = (f"Had DaraarVec been live: RED alert fires {t.strftime('%b %d, %H:%M')} IST — "
                  f"{lead(first):.0f} hours before collapse.")
    return {"asset_id": meta["asset_id"], "reopening": meta["reopening"], "collapse": meta["collapse"],
            "theta_jerk": JERK_THETA, "space": sp.space,
            "points": [{**asdict(p), "classification": r.classification, "failure_mode": r.failure_mode}
                       for p, r in zip(jp, [res[list(df["token_id"]).index(q.token_id)] for q in jp])],
            "hourly": {"hours": grid, "stress": curve},
            "jerk_shading": jerk_shading(jp),
            "first_red_without_jerk": {"timestamp": base_red.timestamp if base_red else None, "lead_hours": lead(base_red)},
            "first_red_with_jerk": {"timestamp": first.timestamp if first else None, "lead_hours": lead(first),
                                    "trigger": "jerk" if first is jerk_red and first is not base_red else "pressure/velocity"},
            "counterfactual_banner": banner}


# ------------------------------------------------------------------------------------------------ 2+3. triage
def triage(sp: ActiveSpace, csv_path="data/aaple_sarkar_morbi_export.csv") -> tuple[list[dict], list[dict]]:
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    Z, res, S, asg = _score_batch(sp, df)
    nc = neighborhood_confidence(S, [report_label(r.failure_mode) for r in res])          # reuses clustering S
    ncm = neighborhood_confidence(S, [report_label(r.failure_mode, "mode") for r in res])
    rec = recurrence_days(df["asset_id"].tolist(), df["timestamp"].tolist(), res, sp.tau)
    clusters = annotate_recurrence(
        summarize_clusters(asg, df["token_id"].tolist(), df["asset_id"].tolist(), df["timestamp"].tolist(),
                           df["raw_text"].tolist(), Z, [r.failure_mode for r in res]), rec)
    per_tok = {}
    for asset, g in df.groupby("asset_id", sort=False):
        idx = g.index.to_list()
        _, jp = _jerk_timeline(sp, g.reset_index(drop=True), Z[idx], [res[i] for i in idx], asg)
        per_tok.update({p.token_id: p for p in jp})
    rows = []
    for i, r in df.iterrows():
        c, p = res[i], per_tok[r["token_id"]]
        rc = rec.get((r["asset_id"], c.failure_mode), {}).get("recurrence_count", 0) if c.failure_mode else 0
        level = recurrence_severity(p.alert_level, rc) if c.classification == CLASS_STRUCTURAL else "GREEN"
        rows.append({
            "token_id": r["token_id"], "classification": c.classification, "failure_mode": c.failure_mode,
            "margin_score": round(c.margin_score, 4), "cluster_id": asg[r["token_id"]],
            "structural_stress_s_t": round(p.stress, 4), "alert_level": level,
            "jerk": round(p.jerk, 6), "confidence_score": round(float(nc.confidence[i]), 4),
            "recurrence_count": int(rc),
            # UI extras (not part of 7.2):
            "confidence_badge": confidence_badge(float(nc.confidence[i])),
            "mode_confidence": round(float(ncm.confidence[i]), 4),
            "escalated_by": [x for x, on in (("jerk", p.jerk_escalated and p.alert_level != p.base_alert_level),
                                             ("recurrence", level != p.alert_level)) if on],
            "asset_id": r["asset_id"], "timestamp": r["timestamp"], "raw_text": r["raw_text"]})
    rows.sort(key=lambda x: (-_RANK[x["alert_level"]], x["classification"] != CLASS_STRUCTURAL,
                             -x["recurrence_count"], -x["structural_stress_s_t"], -x["margin_score"]))
    return rows, [asdict(c) for c in clusters]


def confidence_check(sp: ActiveSpace) -> dict:
    """Held-out sanity check: are LOW-confidence predictions wrong more often? (test split, gold labels)."""
    v = pd.read_csv("data/validation_labeled.csv", dtype=str, keep_default_na=False)
    v = v[v["split"] == "test"].reset_index(drop=True)
    Z = sp.embed(v["raw_text"].tolist())
    res = classify(Z, sp.anchors, sp.lam, sp.tau)
    S = pairwise_similarity(Z)
    correct = np.array([(r.classification == CLASS_STRUCTURAL) == (g == CLASS_STRUCTURAL)
                        for r, g in zip(res, v["gold_label"])])
    flagged = np.array([r.classification == CLASS_STRUCTURAL for r in res])

    def summary(conf, mask):
        c, ok = conf[mask], correct[mask]
        auc = (float((c[ok][:, None] > c[~ok][None]).mean() + 0.5 * (c[ok][:, None] == c[~ok][None]).mean())
               if ok.any() and (~ok).any() else None)
        by = {}
        for b in ("HIGH", "CONTESTED", "LOW"):
            m = np.array([confidence_badge(x) == b for x in c], dtype=bool)
            by[b] = {"n": int(m.sum()), "accuracy": float(ok[m].mean()) if m.any() else None}
        return {"n": int(mask.sum()), "auroc_confidence_vs_correct": auc, "by_badge": by}
    out = {"n_test": len(v)}
    for g in ("class", "mode"):
        conf = neighborhood_confidence(S, [report_label(r.failure_mode, g) for r in res]).confidence
        out[g] = {"all": summary(conf, np.ones(len(v), bool)), "flagged_only": summary(conf, flagged)}
    out["auroc_confidence_vs_correct"] = out["class"]["all"]["auroc_confidence_vs_correct"]
    out["by_badge"] = out["class"]["all"]["by_badge"]
    return out


# ------------------------------------------------------------------------------------------------ 5. shadow
def shadow(sp: ActiveSpace) -> dict:
    from daraarvec.signals.shadow import first_shadow_flag, pressure_curve, running_shadow_index, shadow_similarity
    from daraarvec.synth.shadow_streams import build_streams
    lines = [json.loads(l) for l in open("data/morbi_replay.jsonl", encoding="utf-8")]
    meta, mdf = lines[0]["_meta"], pd.DataFrame(lines[1:])
    Z, res, _, asg = _score_batch(sp, mdf)
    _, ref = pressure_curve(mdf["timestamp"].tolist(), Z, res, sp.anchors, meta["reopening"], meta["collapse"],
                            [asg[t] for t in mdf["token_id"]])
    out = {"reference": {"asset_id": meta["asset_id"], "onset": meta["reopening"], "curve": ref},
           "flag_threshold": SHADOW_FLAG, "assets": []}
    for asset, spec in build_streams().items():
        df = pd.DataFrame(spec["records"])
        Z, res, _, asg = _score_batch(sp, df)
        end = (datetime.fromisoformat(spec["onset"]) + timedelta(hours=96)).isoformat()
        _, cur = pressure_curve(df["timestamp"].tolist(), Z, res, sp.anchors, spec["onset"], end,
                                [asg[t] for t in df["token_id"]])
        run = running_shadow_index(cur, ref)
        flag = first_shadow_flag(run)
        tl = asset_timeline(df["token_id"].tolist(), df["timestamp"].tolist(), Z, res, sp.anchors,
                            theta_velocity=sp.theta_velocity, cluster_ids=[asg[t] for t in df["token_id"]])
        own_red = first_alert(tl, "RED")
        own_red_h = (None if own_red is None else round(
            (datetime.fromisoformat(own_red.timestamp) - datetime.fromisoformat(spec["onset"])).total_seconds() / 3600, 1))
        out["assets"].append({
            "asset_id": asset, "profile": spec["profile"], "n_reports": len(df),
            "n_structural": int(sum(r.classification == CLASS_STRUCTURAL for r in res)),
            **{k: round(v, 4) for k, v in shadow_similarity(cur, ref).items()},
            "flagged": flag is not None, "first_shadow_flag_hour": flag,
            "own_first_red_hour": own_red_h, "curve": cur, "running_index": run})
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Phase 6 Advanced Signals demo")
    ap.add_argument("--out", default="../evaluation/outputs/phase6")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    sp = load_active_space()
    from daraarvec.signals.evidential import demo_loop
    from daraarvec.signals.render import render_html
    dc = drift_chart(sp)
    tq, cl = triage(sp)
    cc = confidence_check(sp)
    ev = demo_loop(a.out)
    sh = shadow(sp)
    for name, obj in (("drift_chart", dc), ("triage_queue", tq), ("clusters", cl), ("confidence_check", cc),
                      ("evidential_demo", ev), ("shadow_index", sh)):
        _dump(obj, os.path.join(a.out, f"{name}.json"))
    with open(os.path.join(a.out, "signals_demo.html"), "w", encoding="utf-8") as fh:
        fh.write(render_html(dc, tq, cl, cc, ev, sh))
    print(f"wrote {a.out}/")


if __name__ == "__main__":
    main()
