"""DaraarVec pipeline: records → scored, clustered, causally-replayed intelligence + Black Box events.

Causal by construction: each asset's reports are processed in arrival order and every state (clusters,
Collapse Pressure, velocity, alert) uses only reports that had arrived by then. This is what an online
deployment would have shown at that moment, and it is what the Black Box records and reconstructs.
The arithmetic mirrors drift.asset_timeline (tests check equality when clusters are not involved).
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np

from daraarvec.cluster import cluster_reports
from daraarvec.config import (CLASS_STRUCTURAL, DRIFT_WINDOW_HOURS, FAILURE_IDS, MIN_POINTS_FOR_VELOCITY,
                              PRESSURE_BETA, PRESSURE_HALF_LIFE_HOURS, PRESSURE_HORIZON_HOURS, STRESS_AMBER,
                              STRESS_RED)
from daraarvec.drift import alert_level, structural_stress
from daraarvec.intel.blackbox import BlackBox
from daraarvec.intel.convergence import lci_at
from daraarvec.intel.coverage import coverage
from daraarvec.intel.fingerprint import fingerprint_at, mode_stress, pressure_at
from daraarvec.intel.genealogy import build_genealogy
from daraarvec.intel.nearmiss import corroboration_count, explain, is_near_miss
from daraarvec.lens import script_key
from daraarvec.scoring import margin_scores

RANK = {"GREEN": 0, "AMBER": 1, "RED": 2}
VERBATIM_COS = 0.97   # lens cosine of a re-post / copy-paste; cross-lingual retellings measure far below this


@dataclass
class Params:
    lam: float
    tau: float
    cluster_threshold: float
    theta_velocity: float
    mode_gated: bool = True

    @classmethod
    def from_space(cls, sp, **over) -> "Params":
        p = cls(sp.lam, sp.tau, sp.cluster_threshold, sp.theta_velocity, sp.mode_gated)
        for k, v in over.items():
            if v is not None:
                setattr(p, k, float(v))
        return p


@dataclass
class AssetTrace:
    """Internal per-asset replay state (kept for hourly series and reconstruction)."""
    asset_id: str
    idx: list[int]                 # global row indices in arrival order
    t0: datetime
    hours: np.ndarray
    report_s: np.ndarray
    ms: np.ndarray                 # (n, 5) mode stress
    modes: list                    # assigned mode or None
    cids_hist: list[dict] = field(default_factory=list)   # cluster assignment after each arrival
    states: list[dict] = field(default_factory=list)


def _utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts).astimezone(timezone.utc)


def embed_rows(sp, texts: list[str], chunk: int = 16) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Embed in chunks; a chunk that fails (API down, retries exhausted) leaves its rows PENDING_EMBED."""
    from daraarvec.config import EMBED_DIM
    Z = np.zeros((len(texts), EMBED_DIM), dtype=np.float64)
    ok = np.zeros(len(texts), dtype=bool)
    errors: list[str] = []
    for s in range(0, len(texts), chunk):
        part = texts[s:s + chunk]
        try:
            Z[s:s + len(part)] = sp.embed(part)
            ok[s:s + len(part)] = True
        except Exception as e:  # noqa: BLE001 — never lose the batch to one failing chunk
            errors.append(f"rows {s + 1}–{s + len(part)}: {type(e).__name__}: {e}")
    return Z, ok, errors


def _transition_reason(prev: str, new: str, P: float, v_eff: float, theta: float, n_win: int, n_modes: int) -> str:
    if RANK[new] < RANK[prev]:
        return f"Collapse Pressure decayed to {P:.3f} (evidence half-life {PRESSURE_HALF_LIFE_HOURS:.0f} h)"
    if new == "RED" and P >= STRESS_RED:
        return f"Collapse Pressure {P:.3f} ≥ {STRESS_RED}"
    if new == "RED":
        return (f"Drift velocity {v_eff:+.4f}/h > θ {theta} on {n_win} structural reports in {DRIFT_WINDOW_HOURS} h, "
                f"{n_modes} failure modes active, asset already AMBER")
    return f"Collapse Pressure {P:.3f} ≥ {STRESS_AMBER}"


def run(records: list[dict], sp, params: Params | None = None, *, Z: np.ndarray | None = None,
        extras: dict | None = None, row_meta: list[dict] | None = None, blackbox: BlackBox | None = None,
        label: str = "batch") -> dict:
    """records: GrievanceRecord dicts (already validated). extras: token_id → extra columns (language, gold…)
    shown as labels, never used for scoring. row_meta: ingest info per record (row_no, status, issues)."""
    params = params or Params.from_space(sp)
    extras = extras or {}
    bb = blackbox or BlackBox()
    n = len(records)
    texts = [r["raw_text"] for r in records]
    from daraarvec.embed import get_call_stats
    before = get_call_stats()
    if Z is None:
        Z, ok, errors = embed_rows(sp, texts)
    else:
        ok, errors = np.ones(n, dtype=bool), []
    after = get_call_stats()
    embed_stats = {"model_texts": after["model_texts"] - before["model_texts"],
                   "cache_hits": after["cache_hits"] - before["cache_hits"],
                   "pending_embed": int((~ok).sum()), "errors": errors}
    batch_id = f"{label}-{uuid.uuid4().hex[:8]}"
    bb.emit("BATCH", None, None, batch_id=batch_id, n_records=n, params=params.__dict__, space=sp.space)
    bb.emit("EMBED", None, None, batch_id=batch_id, **embed_stats)

    A = sp.anchors
    rows: list[dict] = []
    mr = margin_scores(Z[ok], A, params.lam) if ok.any() else None
    okpos = np.flatnonzero(ok)
    pos_of = {int(g): k for k, g in enumerate(okpos)}
    for i, r in enumerate(records):
        base = {**r, **{k: v for k, v in (row_meta[i] if row_meta else {}).items()},
                "script": script_key(r["raw_text"]), **{f"label_{k}": v for k, v in extras.get(r["token_id"], {}).items()}}
        if not ok[i]:
            rows.append({**base, "pending_embed": True, "classification": None, "failure_mode": None,
                         "alert_level": None})
            continue
        k = pos_of[i]
        m = float(mr.margin[k])
        nearest = FAILURE_IDS[int(mr.failure_idx[k])]
        structural = m > params.tau
        rows.append({**base, "pending_embed": False,
                     "classification": CLASS_STRUCTURAL if structural else "Routine / Safe",
                     "failure_mode": nearest if structural else None, "nearest_failure_mode": nearest,
                     "margin_score": round(m, 4), "n0_cos": round(float(mr.n0_cos[k]), 4),
                     "fail_cos": {fid: round(float(c), 4) for fid, c in zip(FAILURE_IDS, mr.fail_cos[k])},
                     "max_fail_cos": round(float(mr.max_fail_cos[k]), 4),
                     **({"knn_vote": round(float(mr.knn_vote[k]), 4), "alpha": mr.alpha} if mr.knn_vote is not None else {}),
                     "near_miss": (not structural) and is_near_miss(m, params.tau)})

    # ---- final (batch) clusters, mode-gated — used for grouping in the queue
    sc = [i for i in range(n) if ok[i]]
    flagged = np.array([rows[i]["classification"] == CLASS_STRUCTURAL for i in sc])
    final = cluster_reports([rows[i]["token_id"] for i in sc], [rows[i]["asset_id"] for i in sc],
                            [rows[i]["timestamp"] for i in sc], Z[sc], flagged, threshold=params.cluster_threshold,
                            failure_modes=[rows[i]["failure_mode"] for i in sc] if params.mode_gated else None) if sc else {}
    for i in sc:
        rows[i]["cluster_id"] = final.get(rows[i]["token_id"])

    # ---- causal replay per asset
    by_asset: dict[str, list[int]] = {}
    for i in sc:
        by_asset.setdefault(rows[i]["asset_id"], []).append(i)
    traces: dict[str, AssetTrace] = {}
    for aid, idx in by_asset.items():
        idx.sort(key=lambda i: (_utc(rows[i]["timestamp"]), i))
        t0 = _utc(rows[idx[0]]["timestamp"])
        hours = np.array([(_utc(rows[i]["timestamp"]) - t0).total_seconds() / 3600 for i in idx])
        tr = AssetTrace(aid, idx, t0, hours, structural_stress(Z[idx], A), mode_stress(Z[idx], A),
                        [rows[i]["failure_mode"] for i in idx])
        traces[aid] = tr
        # A verbatim / near-verbatim re-post of an earlier report on this asset adds no new evidence: it stays
        # visible (linked to the original) but contributes nothing to pressure, velocity, fingerprint or LCI.
        for k, i in enumerate(idx):
            rows[i]["verbatim_duplicate_of"] = None
            if tr.modes[k] is None:
                continue
            for j in idx[:k]:
                if rows[j]["failure_mode"] and float(Z[i] @ Z[j]) >= VERBATIM_COS:
                    rows[i]["verbatim_duplicate_of"] = rows[j]["token_id"]
                    tr.modes[k] = None
                    break
        struct = np.array([m is not None for m in tr.modes])
        hist_P: list[float] = []
        prev_level, last_vel, last_modes = "GREEN", 0.0, []
        for k, i in enumerate(idx):
            row = rows[i]
            t = row["timestamp"]
            tok = row["token_id"]
            if row.get("row_no") is not None:
                bb.emit("INGEST", t, aid, token_id=tok, row_no=row["row_no"], status=row.get("status", "ok"),
                        issues=row.get("issues", []))
            bb.emit("SCORE", t, aid, token_id=tok, text=row["raw_text"], script=row["script"],
                    margin=row["margin_score"], fail_cos=row["fail_cos"], n0_cos=row["n0_cos"],
                    nearest=row["nearest_failure_mode"])
            bb.emit("DECISION", t, aid, token_id=tok, classification=row["classification"],
                    failure_mode=row["failure_mode"], near_miss=row["near_miss"],
                    verbatim_duplicate_of=row["verbatim_duplicate_of"],
                    rule=f"M = {row['margin_score']:+.3f} {'>' if row['classification'] == CLASS_STRUCTURAL else '≤'} τ = {params.tau} (λ = {params.lam})")
            pre = idx[:k + 1]
            pre_flag = struct[:k + 1]
            cids = cluster_reports([rows[j]["token_id"] for j in pre], [aid] * len(pre),
                                   [rows[j]["timestamp"] for j in pre], Z[pre], pre_flag,
                                   threshold=params.cluster_threshold,
                                   failure_modes=tr.modes[:k + 1] if params.mode_gated else None)
            tr.cids_hist.append(cids)
            cl = [cids[rows[j]["token_id"]] for j in pre]
            if struct[k]:
                bb.emit("CLUSTER", t, aid, token_id=tok, cluster_id=cids[tok],
                        assignment={kk: v for kk, v in cids.items() if v is not None})
            h = tr.hours[:k + 1]
            P = pressure_at(h[-1], h, tr.report_s[:k + 1], pre_flag, cl)
            hist_P.append(P)
            if struct[k]:
                win = [j for j in range(k + 1) if struct[j] and h[j] >= h[-1] - DRIFT_WINDOW_HOURS]
                hw, pw = h[win], np.array([hist_P[j] for j in win])
                vel = 0.0
                if len(win) >= 2:
                    hc = hw - hw.mean()
                    var = float(hc @ hc)
                    vel = float(hc @ (pw - pw.mean())) / var if var > 1e-12 else 0.0
                modes = sorted({tr.modes[j] for j in win})
                n_win = len(win)
                v_eff = vel if (n_win >= MIN_POINTS_FOR_VELOCITY and P >= STRESS_AMBER) else 0.0
                level = alert_level(P, v_eff, len(modes), params.theta_velocity)
                ticket = level
                last_vel, last_modes = vel, modes
            else:
                vel, modes, v_eff = last_vel, list(last_modes), 0.0
                n_win = sum(1 for j in range(k + 1) if struct[j] and h[j] >= h[-1] - DRIFT_WINDOW_HOURS)
                level = alert_level(P, 0.0, len(modes), params.theta_velocity)
                ticket = level if row["verbatim_duplicate_of"] else "GREEN"
            # evidence contributions (share of −log(1 − P))
            contrib = []
            counts: dict = {}
            live = [j for j in range(k + 1) if pre_flag[j] and h[-1] - h[j] <= PRESSURE_HORIZON_HOURS]
            for j in live:
                if cl[j] is not None:
                    counts[cl[j]] = counts.get(cl[j], 0) + 1
            for j in live:
                kk = counts.get(cl[j], 1) if cl[j] is not None else 1
                p = PRESSURE_BETA * float(np.clip(tr.report_s[j], 0, 1)) * 0.5 ** ((h[-1] - h[j]) / PRESSURE_HALF_LIFE_HOURS)
                contrib.append((j, -math.log1p(-p) / math.sqrt(kk), kk))
            tot = sum(c for _, c, _ in contrib) or 1.0
            contributions = sorted(({"token_id": rows[idx[j]]["token_id"], "cluster_id": cl[j], "mode": tr.modes[j],
                                     "echo_k": kk, "share": round(c / tot, 4), "age_h": round(float(h[-1] - h[j]), 2)}
                                    for j, c, kk in contrib), key=lambda d: -d["share"])
            mode_P = {mid: round(pressure_at(h[-1], h, tr.ms[:k + 1, m], np.array([x == mid for x in tr.modes[:k + 1]]), cl), 4)
                      for m, mid in enumerate(FAILURE_IDS)}
            state = {"token_id": tok, "t": t, "hours": round(float(h[-1]), 3), "pressure": round(P, 4),
                     "report_stress": round(float(tr.report_s[k]), 4), "velocity": round(vel, 5),
                     "velocity_effective": round(v_eff, 5), "n_structural_in_window": n_win,
                     "active_modes": modes, "mode_pressure": mode_P, "asset_alert_level": level,
                     "contributions": contributions}
            tr.states.append(state)
            bb.emit("STATE", t, aid, **{k2: v for k2, v in state.items() if k2 != "t"})
            if level != prev_level:
                bb.emit("ALERT_TRANSITION", t, aid, token_id=tok, from_level=prev_level, to_level=level,
                        reason=_transition_reason(prev_level, level, P, v_eff, params.theta_velocity, n_win, len(modes)),
                        pressure=round(P, 4), velocity_effective=round(v_eff, 5), active_modes=modes,
                        evidence=[c["token_id"] for c in contributions[:8]])
                prev_level = level
            row.update({"structural_stress_s_t": round(P, 4), "report_stress": round(float(tr.report_s[k]), 4),
                        "drift_velocity": round(vel, 5), "alert_level": ticket, "asset_alert_level": level,
                        "active_failure_modes": modes,
                        "cluster_at_arrival": cids[tok] or (cids.get(row["verbatim_duplicate_of"])
                                                            if row["verbatim_duplicate_of"] else None)})

    # ---- near-miss explanations
    structural_rows = [r for r in rows if r.get("failure_mode")]
    for r in rows:
        if r.get("near_miss"):
            r["near_miss_explain"] = explain(r, params.tau, params.lam, corroboration_count(r, structural_rows))

    # ---- asset summaries
    assets = {}
    for aid, tr in traces.items():
        rs = [rows[i] for i in tr.idx]
        last = tr.states[-1]
        peak = max(tr.states, key=lambda s: (RANK[s["asset_alert_level"]], s["pressure"]))
        first = {lv: next((s["t"] for s in tr.states if s["asset_alert_level"] == lv), None) for lv in ("AMBER", "RED")}
        q = float(tr.hours[-1])
        cl_last = [tr.cids_hist[-1][rows[i]["token_id"]] for i in tr.idx]
        nm_modes = [r["nearest_failure_mode"] if r.get("near_miss") else None for r in rs]
        fp = fingerprint_at(q, tr.hours, tr.modes, tr.ms, cl_last, [r["script"] for r in rs],
                            np.array([r["margin_score"] for r in rs]), nm_modes)
        Zi = Z[tr.idx]
        lci = {mid: lci_at(q, tr.hours, Zi, tr.modes, mid, cl_last, [r["script"] for r in rs], A.F[m])
               for m, mid in enumerate(FAILURE_IDS)}
        wards = {}
        for r in rs:
            wards[r["ward_or_location"]] = wards.get(r["ward_or_location"], 0) + 1
        assets[aid] = {"asset_id": aid, "location": max(wards, key=wards.get), "n_reports": len(rs),
                       "n_structural": sum(1 for r in rs if r["failure_mode"]),
                       "n_verbatim_duplicates": sum(1 for r in rs if r.get("verbatim_duplicate_of")),
                       "n_near_miss": sum(1 for r in rs if r.get("near_miss")),
                       "n_clusters": len({r["cluster_id"] for r in rs if r["cluster_id"]}),
                       "scripts": sorted({r["script"] for r in rs if r["failure_mode"]}),
                       "alert_level": last["asset_alert_level"], "peak_alert_level": peak["asset_alert_level"],
                       "peak_pressure": peak["pressure"], "pressure": last["pressure"],
                       "first_amber": first["AMBER"], "first_red": first["RED"],
                       "first_report": rs[0]["timestamp"], "last_report": rs[-1]["timestamp"],
                       "fingerprint": fp, "lci": lci,
                       "timeline": [{k2: s[k2] for k2 in ("token_id", "t", "hours", "pressure", "report_stress", "velocity",
                                                          "velocity_effective", "asset_alert_level", "mode_pressure",
                                                          "active_modes")} for s in tr.states]}
    cov = coverage({a: {k2: v[k2] for k2 in ("n_reports", "n_structural", "n_near_miss")} | {"alert_level": v["peak_alert_level"]}
                    for a, v in assets.items()})
    for a in assets:
        assets[a]["coverage"] = {k2: cov[a][k2] for k2 in ("coverage_ratio", "baseline_median", "coverage_state", "coverage_note")}

    status_counts: dict[str, int] = {}
    for r in rows:
        status_counts[r.get("status", "ok")] = status_counts.get(r.get("status", "ok"), 0) + 1
    return {"batch_id": batch_id, "created_at": datetime.now(timezone.utc).isoformat(), "params": params.__dict__,
            "space": sp.space, "embed": embed_stats, "n_records": n, "rows": rows, "assets": assets,
            "_traces": traces, "_Z": Z, "_ok": ok, "_anchors_F": A.F, "status_counts": status_counts}


def hourly_series(result: dict, asset_id: str, start: str | None = None, end: str | None = None,
                  step_h: float = 1.0) -> list[dict]:
    """Replay grid for one asset: per hour, the fingerprint and LCI using clusters known at that hour."""
    tr: AssetTrace = result["_traces"][asset_id]
    Z = result["_Z"]
    rows = result["rows"]
    rs = [rows[i] for i in tr.idx]
    scripts = [r["script"] for r in rs]
    margins = np.array([r["margin_score"] for r in rs])
    nm_modes = [r["nearest_failure_mode"] if r.get("near_miss") else None for r in rs]
    Zi = Z[tr.idx]
    s0 = (_utc(start) - tr.t0).total_seconds() / 3600 if start else 0.0
    s1 = (_utc(end) - tr.t0).total_seconds() / 3600 if end else float(tr.hours[-1])
    out = []
    q = s0
    while q <= s1 + 1e-9:
        k = int(np.searchsorted(tr.hours, q, side="right")) - 1
        if k < 0:
            out.append({"hours": q, "t": (tr.t0 + timedelta(hours=q)).isoformat(), "n_seen": 0, "pressure": 0.0,
                        "asset_alert_level": "GREEN", "fingerprint": None, "lci": None})
            q += step_h
            continue
        cl = [tr.cids_hist[k].get(rows[i]["token_id"]) if j <= k else None for j, i in enumerate(tr.idx)]
        modes_k = [m if j <= k else None for j, m in enumerate(tr.modes)]
        struct = np.array([m is not None for m in modes_k])
        P = pressure_at(q, tr.hours, tr.report_s, struct, cl)
        level = alert_level(P, 0.0, 0)
        last = tr.states[k]
        if RANK[last["asset_alert_level"]] > RANK[level] and q - tr.hours[k] < 1e-9:
            level = last["asset_alert_level"]
        # velocity escalation persists while the last structural state was RED and pressure still ≥ AMBER
        if last["asset_alert_level"] == "RED" and P >= STRESS_AMBER:
            level = "RED"
        fp = fingerprint_at(q, tr.hours, modes_k, tr.ms, cl, scripts, margins,
                            [m if j <= k else None for j, m in enumerate(nm_modes)])
        lci = {mid: lci_at(q, tr.hours, Zi, modes_k, mid, cl, scripts, result["_anchors_F"][m])["lci"]
               for m, mid in enumerate(FAILURE_IDS)} if "_anchors_F" in result else None
        out.append({"hours": round(q, 3), "t": (tr.t0 + timedelta(hours=q)).astimezone(
                        datetime.fromisoformat(rs[0]["timestamp"]).tzinfo).isoformat(),
                    "n_seen": k + 1, "pressure": round(P, 4), "asset_alert_level": level,
                    "fingerprint": fp, "lci": lci})
        q += step_h
    return out
