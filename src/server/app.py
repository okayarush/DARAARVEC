"""DaraarVec HTTP API — read-only sidecar over the deterministic pipeline.

Run:  .venv/bin/uvicorn server.app:app --port 8000      (UI dev server proxies /api to it)
Env:  PARAM2_PROVIDER=local|api  PARAM2_API_URL  PARAM2_API_KEY  DARAARVEC_WARM=0 to skip model warm-up
The only model anywhere behind these endpoints is Param 2 Embedding (daraarvec.embed).
"""
from __future__ import annotations

import csv
import io
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone

import numpy as np
from fastapi import Body, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from daraarvec import embed as embed_mod
from daraarvec import pipeline
from daraarvec.config import CLASS_STRUCTURAL, FAILURE_IDS, MODEL_ID
from daraarvec.intel import blackbox as bbmod
from daraarvec.intel import genealogy, inspection
from daraarvec.intel.fingerprint import CAVEAT, mode_stress
from daraarvec.intel.ingest import COLUMNS, IngestError, ingest_csv
from daraarvec.intel.nearmiss import explain, is_near_miss
from daraarvec.lens import script_key
from daraarvec.projection import pca_2d
from daraarvec.scoring import margin_scores
from daraarvec.signals.space import load_active_space, load_calibration

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
IS_VERCEL = bool(os.environ.get("VERCEL"))
if IS_VERCEL:
    os.environ.setdefault("DARAARVEC_WARM", "0")
BB_DIR = "/tmp/daraarvec/logs/blackbox" if IS_VERCEL else "logs/blackbox"
MODE_NAMES = {"F1": "Cable Corrosion & Fracture", "F2": "Joint & Suspender Fatigue", "F3": "Excessive Dead Load",
              "F4": "Overloading & Resonance", "F5": "Foundation & Pier Scour", "N0": "Routine / Cosmetic Noise"}
PROVENANCE = {
    "VERIFIED_HISTORICAL": "Publicly reported facts about the 30 Oct 2022 Morbi collapse (Gujarat SIT findings: corroded "
                           "cable wires, old suspenders welded to new, heavy aluminium deck, overcrowding). No citizen "
                           "reports from that period are used or claimed.",
    "SYNTHETIC": "Hand-authored, fictional citizen reports built around those mechanisms (data/README_SYNTHETIC.md).",
    "RETROSPECTIVE_EXPERIMENT": "Real Param 2 embeddings and deterministic scoring run on the synthetic data.",
    "COUNTERFACTUAL": "What the system would have shown on that synthetic data. Not a claim the collapse could have been prevented.",
}


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items() if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, float) and (o != o):
        return None
    return o


def J(o, status: int = 200):
    return JSONResponse(clean(o), status_code=status)


# ------------------------------------------------------------------------------------------- state
class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.sp = load_active_space()
        self.cal = load_calibration()
        self.batches: dict[str, dict] = {}
        self.staged: dict[str, dict] = {}
        self.warm = {"status": "idle"}
        self._boot()

    def _boot(self):
        lines = [json.loads(l) for l in open("data/morbi_replay.jsonl", encoding="utf-8")]
        self.replay_meta = lines[0]["_meta"]
        self.replay_rows = lines[1:]
        recs = [{k: r[k] for k in COLUMNS} for r in self.replay_rows]
        extras = {r["token_id"]: {"language": r.get("language"), "gold_failure_mode": r.get("gold_failure_mode"),
                                  "duplicate_group": r.get("duplicate_group")} for r in self.replay_rows}
        self.replay_Z = self.sp.embed([r["raw_text"] for r in recs])
        self.replay_recs, self.replay_extras = recs, extras
        self.add_batch("replay", recs, extras=extras, Z=self.replay_Z, label="morbi-replay",
                       source="data/morbi_replay.jsonl", synthetic=True)
        # demo portal export (sample CSV), through the real ingest path
        with open("data/aaple_sarkar_morbi_export.csv", "rb") as fh:
            ing = ingest_csv(fh.read())
        labels = {}
        with open("data/aaple_sarkar_morbi_export.labels.csv", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                labels[r["token_id"]] = {"language": r["language"], "gold_failure_mode": r["gold_failure_mode"],
                                         "tier": r["tier"]}
        self.process_ingest("demo", ing, extras=labels, source="data/aaple_sarkar_morbi_export.csv", synthetic=True)
        # PCA basis for the live simulator: anchors + validation set, lens space (same as Confusion Zone)
        import pandas as pd
        v = pd.read_csv("data/validation_labeled.csv", dtype=str, keep_default_na=False)
        self.val = v
        self.val_Z = self.sp.embed(v.raw_text.tolist())
        M = np.vstack([self.sp.anchors.F, self.sp.anchors.n0[None, :]])
        fit = np.vstack([M, self.val_Z])
        coords, info = pca_2d(fit)
        self.pca = info
        self.pca_points = [{"id": aid, "kind": "anchor", "x": float(c[0]), "y": float(c[1])}
                           for aid, c in zip(list(FAILURE_IDS) + ["N0"], coords[:6])]
        for (_, r), c in zip(v.iterrows(), coords[6:]):
            self.pca_points.append({"id": r.token_id, "kind": "report", "x": float(c[0]), "y": float(c[1]),
                                    "gold": r.gold_failure_mode, "language": r.language, "tier": r.tier,
                                    "text": r.raw_text})

    # batches ---------------------------------------------------------------------------------
    def add_batch(self, bid, recs, *, extras=None, Z=None, row_meta=None, label="batch", source="upload",
                  synthetic=False, ingest_info=None, params=None):
        os.makedirs(BB_DIR, exist_ok=True)
        path = os.path.join(BB_DIR, f"{bid}.jsonl")
        if os.path.exists(path):
            os.remove(path)          # a batch id's log is rebuilt from scratch; ids are unique per upload
        bb = bbmod.BlackBox(path)
        res = pipeline.run(recs, self.sp, params, Z=Z, extras=extras, row_meta=row_meta, blackbox=bb, label=label)
        self.batches[bid] = {"id": bid, "result": res, "bb": bb, "source": source, "synthetic": synthetic,
                             "ingest": ingest_info, "created_at": datetime.now(timezone.utc).isoformat(),
                             "records": recs}
        return self.batches[bid]

    def process_ingest(self, bid, ing, *, extras=None, source="upload", synthetic=False):
        sc = ing.scorable()
        recs = [r.record for r in sc]
        meta = [{"row_no": r.row_no, "status": r.status, "issues": r.issues} for r in sc]
        info = {"counts": ing.counts(), "columns_found": ing.columns_found, "columns_missing": ing.columns_missing,
                "extra_columns": ing.extra_columns, "encoding": ing.encoding,
                "unscored": [{"row_no": r.row_no, "status": r.status, "issues": r.issues, **r.record}
                             for r in ing.rows if not r.scorable]}
        b = self.add_batch(bid, recs, extras=extras, row_meta=meta, label=bid, source=source, synthetic=synthetic,
                           ingest_info=info)
        # unscored rows are still recorded in the Black Box (nothing silently discarded)
        for r in ing.rows:
            if not r.scorable:
                b["bb"].emit("INGEST", r.record.get("timestamp") or None, r.record.get("asset_id") or None,
                             token_id=r.record.get("token_id"), row_no=r.row_no, status=r.status, issues=r.issues)
        return b


S: Store | None = None


def store() -> Store:
    global S
    if S is None:
        S = Store()
    return S


def _warm():
    st = store()
    if embed_mod.provider() != "local" or os.environ.get("DARAARVEC_WARM", "1") == "0":
        st.warm = {"status": "skipped", "provider": embed_mod.provider()}
        return
    st.warm = {"status": "loading"}
    t = time.time()
    try:
        info = embed_mod.model_info()
        st.warm = {"status": "ready", "seconds": round(time.time() - t, 1), **info}
    except Exception as e:  # noqa: BLE001
        st.warm = {"status": "error", "error": f"{type(e).__name__}: {e}"}


app = FastAPI(title="DaraarVec", version="2.0")
app.add_middleware(GZipMiddleware, minimum_size=2000)


@app.on_event("startup")
def _startup():
    store()
    threading.Thread(target=_warm, daemon=True).start()


def _batch(bid: str) -> dict:
    b = store().batches.get(bid)
    if not b:
        raise HTTPException(404, f"unknown batch {bid}")
    return b


def _log_totals() -> dict:
    total, batches, by_caller = 0, 0, {}
    try:
        with open(embed_mod.CALL_LOG_PATH, encoding="utf-8") as fh:
            for l in fh:
                d = json.loads(l)
                total += d["n_texts"]
                batches += 1
                c = d["caller"].split(":")[0]
                by_caller[c] = by_caller.get(c, 0) + d["n_texts"]
    except FileNotFoundError:
        pass
    return {"lifetime_texts": total, "lifetime_batches": batches, "by_module": by_caller}


# ------------------------------------------------------------------------------------------- meta
@app.get("/api/meta")
def meta():
    st = store()
    return J({"model_id": MODEL_ID, "sole_model": True, "llm_calls": 0, "provider": embed_mod.provider(),
              "session": embed_mod.get_call_stats(), "log": _log_totals(), "warm": st.warm,
              "calibration": st.cal, "mode_names": MODE_NAMES, "provenance": PROVENANCE, "caveat": CAVEAT,
              "batches": [{"id": b["id"], "source": b["source"], "synthetic": b["synthetic"],
                           "n_records": b["result"]["n_records"], "created_at": b["created_at"]}
                          for b in st.batches.values()]})


@app.get("/api/calls")
def calls(limit: int = 40):
    try:
        with open(embed_mod.CALL_LOG_PATH, encoding="utf-8") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        lines = []
    return J({"entries": [json.loads(l) for l in lines[-limit:]][::-1], **_log_totals(),
              "session": embed_mod.get_call_stats()})


@app.get("/api/presets")
def presets():
    with open("data/presets.json", encoding="utf-8") as fh:
        return J(json.load(fh))


# ------------------------------------------------------------------------------------------- live score
@app.post("/api/score")
def score(body: dict = Body(...)):
    st = store()
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(422, "text is required")
    if len(text) > 2000:
        raise HTTPException(422, "text longer than 2000 characters")
    before = embed_mod.get_call_stats()
    try:
        with st.lock:
            z = st.sp.embed([text])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"Param 2 embedding unavailable: {type(e).__name__}") from e
    after = embed_mod.get_call_stats()
    lam, tau = st.sp.lam, st.sp.tau
    mr = margin_scores(z, st.sp.anchors, lam)
    m = float(mr.margin[0])
    nearest = FAILURE_IDS[int(mr.failure_idx[0])]
    structural = m > tau
    fail_cos = {f: round(float(c), 4) for f, c in zip(FAILURE_IDS, mr.fail_cos[0])}
    r = {"margin_score": m, "nearest_failure_mode": nearest, "n0_cos": float(mr.n0_cos[0]), "fail_cos": fail_cos,
         "max_fail_cos": float(mr.max_fail_cos[0]),
         **({"knn_vote": float(mr.knn_vote[0]), "alpha": mr.alpha} if mr.knn_vote is not None else {})}
    xy = (z[0] - np.array(st.pca["mean"])) @ np.array(st.pca["components"]).T
    sims = st.val_Z @ z[0]
    top = np.argsort(-sims)[:5]
    neighbours = [{"token_id": st.val.token_id.iloc[i], "text": st.val.raw_text.iloc[i], "cos": round(float(sims[i]), 4),
                   "gold": st.val.gold_failure_mode.iloc[i], "language": st.val.language.iloc[i]} for i in top]
    return J({"text": text, "script": script_key(text), "classification": CLASS_STRUCTURAL if structural else "Routine / Safe",
              "failure_mode": nearest if structural else None, "nearest_failure_mode": nearest,
              "margin_score": round(m, 4), "tau": tau, "lambda": lam, "n0_cos": round(float(mr.n0_cos[0]), 4),
              "fail_cos": fail_cos, "max_fail_cos": round(float(mr.max_fail_cos[0]), 4),
              "scorer": "v3" if mr.knn_vote is not None else "v2",
              "knn_vote": round(float(mr.knn_vote[0]), 4) if mr.knn_vote is not None else None, "alpha": mr.alpha,
              "mode_stress": dict(zip(FAILURE_IDS, [round(float(x), 4) for x in mode_stress(z, st.sp.anchors)[0]])),
              "near_miss": (not structural) and is_near_miss(m, tau),
              "near_miss_explain": explain(r, tau, lam, 0) if (not structural and is_near_miss(m, tau)) else None,
              "pca": {"x": float(xy[0]), "y": float(xy[1])}, "neighbours": neighbours,
              "embedding": {"model_calls": after["model_texts"] - before["model_texts"],
                            "cache_hit": after["cache_hits"] > before["cache_hits"]}})


# ------------------------------------------------------------------------------------------- replay
def _lead(ts, collapse):
    if not ts:
        return None
    return round((datetime.fromisoformat(collapse) - datetime.fromisoformat(ts)).total_seconds() / 3600, 1)


def _replay_metrics(res, meta):
    gold = {t: e["gold_failure_mode"] for t, e in store().replay_extras.items()}
    tp = fp = fn = tn = 0
    missed, false_alarms = [], []
    for r in res["rows"]:
        g = gold[r["token_id"]] != "N0"
        p = r["classification"] == CLASS_STRUCTURAL
        if g and p:
            tp += 1
        elif p:
            fp += 1
            false_alarms.append({"token_id": r["token_id"], "text": r["raw_text"], "margin": r["margin_score"],
                                 "nearest": r["nearest_failure_mode"]})
        elif g:
            fn += 1
            missed.append({"token_id": r["token_id"], "text": r["raw_text"], "margin": r["margin_score"],
                           "gold": gold[r["token_id"]], "timestamp": r["timestamp"]})
        else:
            tn += 1
    a = res["assets"][meta["asset_id"]]
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
            "missed": missed, "false_alarms": false_alarms,
            "first_amber": a["first_amber"], "first_red": a["first_red"],
            "lead_amber_h": _lead(a["first_amber"], meta["collapse"]), "lead_red_h": _lead(a["first_red"], meta["collapse"]),
            "reports_before_red": sum(1 for r in res["rows"] if a["first_red"] and r["timestamp"] <= a["first_red"]),
            "timeline": a["timeline"]}


_replay_cache: dict = {}


@app.get("/api/replay")
def replay():
    st = store()
    if "full" in _replay_cache:
        return J(_replay_cache["full"])
    b = st.batches["replay"]
    res, meta = b["result"], st.replay_meta
    aid = meta["asset_id"]
    hourly = pipeline.hourly_series(res, aid, meta["reopening"], meta["collapse"])
    m = _replay_metrics(res, meta)
    banner = None
    if m["first_red"]:
        t = datetime.fromisoformat(m["first_red"])
        banner = {"text": f"On this synthetic reconstruction, DaraarVec's first RED fires {t.strftime('%d %b, %H:%M')} IST — "
                          f"{m['lead_red_h']:.0f} h before the collapse time.",
                  "computed_from": "first ALERT_TRANSITION to RED in the causal replay (never hard-coded)",
                  "prd_hypothesis": "PRD v2 hypothesised 28 Oct 14:20 IST; this is the measured value.",
                  "label": "COUNTERFACTUAL"}
    rows = res["rows"]
    struct_rows = [r for r in rows if r["classification"] == CLASS_STRUCTURAL]
    g = genealogy.build_genealogy([r for r in rows if r["asset_id"] == aid], res["_Z"][[i for i, r in enumerate(rows) if r["asset_id"] == aid]],
                                  res["params"]["cluster_threshold"])
    depts = {}
    for r in rows:
        depts[r["declared_department"]] = depts.get(r["declared_department"], 0) + 1
    out = {"meta": meta, "asset": {k: v for k, v in res["assets"][aid].items()}, "rows": rows, "hourly": hourly,
           "metrics": m, "banner": banner, "genealogy": g, "params": res["params"],
           "brief": inspection.build_brief(aid, res["assets"][aid]["alert_level"], res["assets"][aid]["fingerprint"], struct_rows),
           "conventional": {"model": "Each ticket routed by declared department into the standard 21-day queue; "
                                     "no cross-ticket linking, no severity separation (PRD §2.2).",
                            "sla_days": 21, "departments": depts, "escalations_before_collapse": 0,
                            "label": "COUNTERFACTUAL"},
           "provenance": PROVENANCE, "caveat": CAVEAT}
    _replay_cache["full"] = out
    return J(out)


@app.post("/api/replay/whatif")
def whatif(body: dict = Body(default={})):
    st = store()
    p = pipeline.Params.from_space(st.sp, lam=body.get("lambda"), tau=body.get("tau"),
                                   cluster_threshold=body.get("cluster_threshold"), theta_velocity=body.get("theta_velocity"))
    for name, lo, hi in (("lam", 0.5, 1.2), ("tau", -0.2, 0.8), ("cluster_threshold", 0.3, 1.0), ("theta_velocity", 0.001, 0.5)):
        if not lo <= getattr(p, name) <= hi:
            raise HTTPException(422, f"{name} out of range [{lo}, {hi}]")
    res = pipeline.run(st.replay_recs, st.sp, p, Z=st.replay_Z, extras=st.replay_extras, label="whatif")
    m = _replay_metrics(res, st.replay_meta)
    return J({"params": p.__dict__, **m})


# ------------------------------------------------------------------------------------------- triage
@app.post("/api/triage/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "file larger than 10 MB")
    try:
        ing = ingest_csv(data)
    except IngestError as e:
        raise HTTPException(422, str(e)) from e
    sid = f"upl-{uuid.uuid4().hex[:8]}"
    store().staged[sid] = {"ingest": ing, "filename": file.filename}
    return J(_preview(sid))


@app.post("/api/triage/sample")
def sample():
    with open("data/aaple_sarkar_morbi_export.csv", "rb") as fh:
        ing = ingest_csv(fh.read())
    sid = f"smp-{uuid.uuid4().hex[:8]}"
    store().staged[sid] = {"ingest": ing, "filename": "aaple_sarkar_morbi_export.csv (SYNTHETIC sample)"}
    return J(_preview(sid))


def _preview(sid):
    s = store().staged[sid]
    ing = s["ingest"]
    return {"staged_id": sid, "filename": s["filename"], "counts": ing.counts(), "encoding": ing.encoding,
            "columns_found": ing.columns_found, "columns_missing": ing.columns_missing, "extra_columns": ing.extra_columns,
            "rows": [{"row_no": r.row_no, "status": r.status, "issues": r.issues, **r.record} for r in ing.rows]}


@app.post("/api/triage/{sid}/process")
def process(sid: str):
    st = store()
    s = st.staged.pop(sid, None)
    if not s:
        raise HTTPException(404, "unknown or already processed upload")
    with st.lock:
        b = st.process_ingest(sid, s["ingest"], source=s["filename"], synthetic=sid.startswith("smp-"))
    return J(_batch_view(b))


def _batch_view(b):
    res = b["result"]
    rows = sorted(res["rows"], key=lambda r: (r.get("pending_embed", False),
                                              -pipeline.RANK.get(r.get("asset_alert_level") or "GREEN", 0)
                                              if r.get("classification") == CLASS_STRUCTURAL else 1,
                                              r.get("classification") != CLASS_STRUCTURAL, -(r.get("margin_score") or -9)))
    clusters = {}
    for r in res["rows"]:
        if r.get("cluster_id"):
            c = clusters.setdefault(r["cluster_id"], {"cluster_id": r["cluster_id"], "asset_id": r["asset_id"],
                                                      "mode": r["failure_mode"], "members": [], "scripts": set()})
            c["members"].append(r["token_id"])
            c["scripts"].add(r["script"])
    for c in clusters.values():
        c["scripts"] = sorted(c["scripts"])
    assets = sorted(res["assets"].values(), key=lambda a: (-pipeline.RANK[a["peak_alert_level"]], -a["peak_pressure"]))
    return {"batch_id": b["id"], "source": b["source"], "synthetic": b["synthetic"], "created_at": b["created_at"],
            "params": res["params"], "embed": res["embed"], "ingest": b["ingest"], "rows": rows,
            "assets": [{k: v for k, v in a.items() if k != "timeline"} | {"timeline": a["timeline"]} for a in assets],
            "clusters": list(clusters.values()),
            "near_misses": [r for r in res["rows"] if r.get("near_miss")],
            "counts": {"scored": sum(1 for r in res["rows"] if r.get("classification")),
                       "structural": sum(1 for r in res["rows"] if r.get("classification") == CLASS_STRUCTURAL),
                       "routine": sum(1 for r in res["rows"] if r.get("classification") == "Routine / Safe"),
                       "near_miss": sum(1 for r in res["rows"] if r.get("near_miss")),
                       "pending_embed": res["embed"]["pending_embed"]}}


@app.get("/api/triage/{bid}")
def get_batch(bid: str):
    return J(_batch_view(_batch(bid)))


EXPORT_COLS = ["token_id", "timestamp", "asset_id", "ward_or_location", "declared_department", "raw_text", "status",
               "classification", "failure_mode", "nearest_failure_mode", "margin_score", "near_miss", "cluster_id",
               "structural_stress_s_t", "alert_level", "asset_alert_level", "verbatim_duplicate_of", "pending_embed", "issues"]


@app.get("/api/triage/{bid}/export.csv")
def export_csv(bid: str, which: str = Query("all", pattern="^(all|structural|quarantine)$")):
    b = _batch(bid)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_COLS, extrasaction="ignore")
    w.writeheader()
    rows = list(b["result"]["rows"]) + [dict(u, classification="NOT SCORED") for u in ((b["ingest"] or {}).get("unscored") or [])]
    for r in rows:
        if which == "structural" and r.get("classification") != CLASS_STRUCTURAL:
            continue
        if which == "quarantine" and r.get("classification") != "NOT SCORED" and not r.get("pending_embed"):
            continue
        w.writerow({**r, "issues": "; ".join(r.get("issues") or [])})
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="daraarvec_{bid}_{which}.csv"'})


@app.post("/api/triage/{bid}/escalate")
def escalate(bid: str, body: dict = Body(...)):
    b = _batch(bid)
    aid = body.get("asset_id")
    if aid not in b["result"]["assets"]:
        raise HTTPException(404, "unknown asset")
    a = b["result"]["assets"][aid]
    ev = b["bb"].emit("OFFICER_ACTION", a["last_report"], aid, action=body.get("action", "ESCALATE_TO_PWD"),
                      officer=(body.get("officer") or "nodal-officer")[:80], note=(body.get("note") or "")[:500],
                      recorded_at=datetime.now(timezone.utc).isoformat(), alert_level=a["alert_level"],
                      evidence=[r["token_id"] for r in b["result"]["rows"] if r["asset_id"] == aid and r.get("failure_mode")])
    return J({"ok": True, "event": ev})


# ------------------------------------------------------------------------------------------- asset views
@app.get("/api/asset/{bid}/{aid}")
def asset_view(bid: str, aid: str):
    b = _batch(bid)
    res = b["result"]
    if aid not in res["assets"]:
        raise HTTPException(404, "unknown asset")
    rows = [r for r in res["rows"] if r["asset_id"] == aid and r.get("classification")]
    idx = [i for i, r in enumerate(res["rows"]) if r["asset_id"] == aid and r.get("classification")]
    g = genealogy.build_genealogy(rows, res["_Z"][idx], res["params"]["cluster_threshold"])
    a = res["assets"][aid]
    brief = inspection.build_brief(aid, a["alert_level"], a["fingerprint"], [r for r in rows if r.get("failure_mode")])
    key = (bid, aid)
    if key not in _hourly_cache:
        span = (datetime.fromisoformat(a["last_report"]) - datetime.fromisoformat(a["first_report"])).total_seconds() / 3600
        start, end = a["first_report"], a["last_report"]
        if bid == "replay":
            start, end, span = store().replay_meta["reopening"], store().replay_meta["collapse"], 114.5
        _hourly_cache[key] = pipeline.hourly_series(res, aid, start, end, step_h=max(1.0, round(span / 120)))
    return J({"asset": a, "rows": rows, "genealogy": g, "brief": brief, "params": res["params"], "caveat": CAVEAT,
              "synthetic": b["synthetic"], "hourly": _hourly_cache[key], "source": b["source"]})


_hourly_cache: dict = {}


@app.get("/api/blackbox/{bid}/{aid}")
def blackbox_view(bid: str, aid: str, at: str | None = None):
    b = _batch(bid)
    evs = [e for e in b["bb"].events if e.get("asset_id") == aid]
    if not evs:
        raise HTTPException(404, "no events for asset")
    if at is None:
        at = max(e["t"] for e in evs if e.get("t"))
    try:
        datetime.fromisoformat(at)
    except ValueError as e:
        raise HTTPException(422, "at must be ISO-8601") from e
    tape = [{k: v for k, v in e.items() if k in ("seq", "kind", "t", "token_id", "from_level", "to_level", "reason",
                                                   "classification", "failure_mode", "cluster_id", "pressure",
                                                   "asset_alert_level", "action", "near_miss", "margin")}
            for e in evs]
    return J({"asset_id": aid, "at": at, "reconstruction": bbmod.reconstruct(b["bb"].events, aid, at), "tape": tape,
              "log_path": b["bb"].path, "n_events_total": len(b["bb"].events)})


@app.get("/api/blackbox/{bid}/{aid}/events.jsonl")
def blackbox_download(bid: str, aid: str):
    b = _batch(bid)
    body = "\n".join(json.dumps(clean(e), ensure_ascii=False) for e in b["bb"].events if e.get("asset_id") in (aid, None))
    return Response(body + "\n", media_type="application/x-ndjson",
                    headers={"Content-Disposition": f'attachment; filename="blackbox_{bid}_{aid}.jsonl"'})


# ------------------------------------------------------------------------------------------- evaluation
@app.get("/api/eval")
def evaluation():
    st = store()
    with open("../evaluation/outputs/eval_report.json", encoding="utf-8") as fh:
        rep = json.load(fh)
    with open("../evaluation/outputs/confusion_zone.json", encoding="utf-8") as fh:
        cz = json.load(fh)
    md = {}
    for name in ("ablation.md", "lci_validation.md", "pr_table.md"):
        p = os.path.join("../evaluation/outputs", name)
        if os.path.exists(p):
            md[name] = open(p, encoding="utf-8").read()
    return J({"source": rep["source"], "synthetic_data": rep["synthetic_data"], "model_id": rep["model_id"],
              "calibration": rep["calibration"], "thresholds": rep["thresholds"], "dedup": rep["dedup"],
              "dedup_calibration": rep["dedup_calibration"], "velocity": rep["velocity"],
              "margin_quantiles_structural": rep["margin_quantiles_structural"],
              "margin_quantiles_routine": rep["margin_quantiles_routine"], "n_calib": rep["n_calib"], "n_test": rep["n_test"],
              "confusion_zone": cz, "simulator_pca": {"points": st.pca_points, "evr": st.pca["explained_variance_ratio"]},
              "reports_md": md})


# ------------------------------------------------------------------------------------------- static UI
DIST = os.path.join(ROOT, "web", "dist")
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = os.path.join(DIST, path)
        if path and os.path.isfile(f):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
