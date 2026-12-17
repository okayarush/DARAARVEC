"""Precision/recall evaluation harness (PRD §5.2 λ/τ calibration, §5.3, Modules 4–5).

λ and τ are calibrated on split == "calib" only, and all reported numbers come from split == "test".
Nothing in this module rescales margins or edits data. When a run uses any stub, every output says
"source": "stub".

CLI: python -m daraarvec.evaluate [--real]
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Callable

import numpy as np
import pandas as pd

from daraarvec.config import (ANCHOR_IDS, CALIBRATION_PATH, CLASS_STRUCTURAL, CLUSTER_COS_THRESHOLD,
                              CLUSTER_COS_THRESHOLD_LENS, EMBED_SPACE_DEFAULT, STRESS_MODEL_DEFAULT,
                              LAMBDA_DEFAULT, LAMBDA_GRID, MODEL_ID, STRESS_RED, TAU_CANDIDATES,
                              TAU_MARGIN_DEFAULT, THETA_VELOCITY_DEFAULT)
from daraarvec.projection import pca_2d

LABELED_COLUMNS = ("token_id", "timestamp", "asset_id", "ward_or_location", "raw_text",
                   "declared_department", "gold_label", "gold_failure_mode", "language", "tier",
                   "duplicate_group", "split")
MIN_PRECISION = 0.80
TAU_FINE_GRID = tuple(round(0.01 * i, 2) for i in range(51))   # 0.00 .. 0.50
# v3: the examples vote adds α·vote ∈ [−α, α], so the margin can go below 0 — widen τ accordingly.
TAU_FINE_GRID_V3 = tuple(round(0.01 * i, 2) for i in range(-30, 61))   # −0.30 .. 0.60
ALPHA_GRID = tuple(round(0.1 * i, 1) for i in range(11))                # 0.0 .. 1.0
DEDUP_THRESHOLDS = (0.70, 0.74, 0.78, 0.82, 0.86)
DEDUP_THRESHOLDS_LENS = (0.40, 0.45, 0.50, 0.55, 0.60, 0.78)
DEDUP_FINE_GRID = tuple(round(0.30 + 0.02 * i, 2) for i in range(31))   # 0.30 .. 0.90
THETAS = (0.005, 0.01, 0.02, 0.04)
RED_LEAD_HOURS = 24.0
MARGIN_BAND = (0.10, 0.40)
OFF_SCALE_FRACTION = 0.10

DATA = {"validation": "data/validation_labeled.csv",
        "export": "data/aaple_sarkar_morbi_export.csv",
        "replay": "data/morbi_replay.jsonl"}
FIXTURES = {"validation": "tests/fixtures/p5_validation_labeled.csv",
            "export": "tests/fixtures/p5_export.csv",
            "replay": "tests/fixtures/p5_morbi_replay.jsonl"}


# ------------------------------------------------------------------ backend (real vs stub)
@dataclass
class Backend:
    source: str                         # "real" | "stub"
    model_id: str
    embed: Callable[[pd.DataFrame], np.ndarray]   # rows with raw_text (+ labels for the stub)
    load_anchor_matrix: Callable[[], np.ndarray]
    get_call_count: Callable[[], int]
    p2: SimpleNamespace                  # anchors_from_matrix, margin_scores, classify, asset_timeline, first_alert
    p3: SimpleNamespace                  # cluster_reports, pairwise_dedup_metrics
    stubbed: tuple[str, ...]
    space: str = "raw"                   # "raw" | "lens" (v2 Language-Neutral Lens)
    pipeline: str = "v2"                 # "v1" = PRD as written (per-report stress, ungated clusters)
    scorer: str = "v2"                   # "v2" centroid margin | "v3" citizen-voice bank + examples vote (lens only)

    @property
    def v2(self) -> bool:
        """Real P2+P3 present → mode-gated clusters + corroborated pressure are available."""
        return self.pipeline == "v2" and "P2" not in self.stubbed and "P3" not in self.stubbed


def _stub_p1():
    from daraarvec.stubs import p5_phase1 as s
    return s


def _p2_ns(mod_scoring, mod_drift) -> SimpleNamespace:
    return SimpleNamespace(anchors_from_matrix=mod_scoring.anchors_from_matrix,
                           margin_scores=mod_scoring.margin_scores, classify=mod_scoring.classify,
                           asset_timeline=mod_drift.asset_timeline, first_alert=mod_drift.first_alert)


def get_backend(real: bool | None = None, space: str = EMBED_SPACE_DEFAULT) -> Backend:
    """real=False → all stubs; real=True → real modules, each falling back to its stub if absent.
    real=None → overview convention: DARAARVEC_USE_STUBS=1 means stubs, otherwise real with fallback."""
    if real is None:
        real = os.environ.get("DARAARVEC_USE_STUBS") != "1"
    stubbed: list[str] = []

    s1 = _stub_p1()
    if real:
        try:
            from daraarvec.anchors import load_anchor_matrix
            from daraarvec.embed import embed_texts, get_call_count

            if space == "lens":
                from daraarvec.lens import build_default_lens, load_lens_anchor_matrix
                lens, _ = build_default_lens()

                def embed(df):
                    t = df["raw_text"].tolist()
                    return lens.transform(embed_texts(t), t)
                p1 = (embed, load_lens_anchor_matrix, get_call_count, MODEL_ID)
            else:
                def embed(df):
                    return embed_texts(df["raw_text"].tolist())
                p1 = (embed, load_anchor_matrix, get_call_count, MODEL_ID)
        except ImportError:  # STUB: Phase 1 not built yet
            real_p1 = False
        else:
            real_p1 = True
    else:
        real_p1 = False
    if not real_p1:
        stubbed.append("P1")
        p1 = (s1.embed_labeled, s1.load_anchor_matrix, s1.get_call_count, "STUB:label-aware-fake")

    p2 = None
    if real:
        try:
            from daraarvec import drift, scoring
            p2 = _p2_ns(scoring, drift)
        except ImportError:  # STUB: Phase 2 not built yet
            p2 = None
    if p2 is None:
        from daraarvec.stubs import p5_phase2
        stubbed.append("P2")
        p2 = _p2_ns(p5_phase2, p5_phase2)

    p3 = None
    if real:
        try:
            from daraarvec import cluster
            p3 = SimpleNamespace(cluster_reports=cluster.cluster_reports,
                                 pairwise_dedup_metrics=cluster.pairwise_dedup_metrics)
        except ImportError:  # STUB: Phase 3 not built yet
            p3 = None
    if p3 is None:
        from daraarvec.stubs import p5_phase3
        stubbed.append("P3")
        p3 = SimpleNamespace(cluster_reports=p5_phase3.cluster_reports,
                             pairwise_dedup_metrics=p5_phase3.pairwise_dedup_metrics)

    return Backend(source="stub" if stubbed else "real", model_id=p1[3], embed=p1[0],
                   load_anchor_matrix=p1[1], get_call_count=p1[2], p2=p2, p3=p3,
                   stubbed=tuple(stubbed), space=space if real_p1 else "raw")


# ------------------------------------------------------------------ data
def _read_csv(path: str) -> pd.DataFrame:
    """CSV whose disclosure header may be leading '#' lines."""
    skip = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("#"):
                break
            skip += 1
    return pd.read_csv(path, dtype=str, keep_default_na=False, skiprows=skip)


def load_labeled(path: str = DATA["validation"]) -> pd.DataFrame:
    df = _read_csv(path)
    missing = [c for c in LABELED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path} lacks LabeledRecord columns {missing}")
    bad = set(df["split"]) - {"calib", "test"}
    if bad:
        raise ValueError(f"unknown split values {bad}")
    return df.reset_index(drop=True)


def _load_export(csv_path: str) -> pd.DataFrame:
    df = _read_csv(csv_path)
    labels_path = csv_path[:-4] + ".labels.csv"
    if os.path.exists(labels_path):
        lab = _read_csv(labels_path)
        df = df.merge(lab, on="token_id", how="left", validate="one_to_one").fillna("")
    return df.reset_index(drop=True)


def _load_replay(path: str) -> tuple[dict, pd.DataFrame]:
    meta, rows = {}, []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            obj = json.loads(line)
            if "_meta" in obj:
                meta = obj["_meta"]
            else:
                rows.append(obj)
    return meta, pd.DataFrame(rows).fillna("")


def _mask(df: pd.DataFrame, split: str) -> np.ndarray:
    return (df["split"] == split).to_numpy()


def _gold(df: pd.DataFrame) -> np.ndarray:
    return (df["gold_label"] == CLASS_STRUCTURAL).to_numpy()


# ------------------------------------------------------------------ metrics
def _div(a: float, b: float) -> float:
    return float(a) / float(b) if b else 0.0


def confusion_metrics(gold_structural: np.ndarray, pred_structural: np.ndarray) -> dict:
    g = np.asarray(gold_structural, dtype=bool)
    p = np.asarray(pred_structural, dtype=bool)
    if g.shape != p.shape:
        raise ValueError(f"shape mismatch {g.shape} vs {p.shape}")
    tp = int(np.sum(g & p)); fp = int(np.sum(~g & p))
    fn = int(np.sum(g & ~p)); tn = int(np.sum(~g & ~p))
    prec, rec = _div(tp, tp + fp), _div(tp, tp + fn)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall": rec,
            "f1": _div(2 * prec * rec, prec + rec), "f2": _div(5 * prec * rec, 4 * prec + rec)}


def calibrate(X: np.ndarray, df: pd.DataFrame, anchors, backend: Backend | None = None) -> dict:
    """Grid λ ∈ LAMBDA_GRID × τ ∈ 0.00..0.50 on split == "calib" only.

    Objective: max recall subject to precision ≥ 0.80 (life-safety bias); ties → higher precision,
    then λ closest to LAMBDA_DEFAULT, then the median τ of the tied run (stays off the margin edges).
    If no (λ, τ) reaches precision 0.80: max F2, with feasible = False.
    """
    be = backend or get_backend()
    m = _mask(df, "calib")
    Xc, gold = np.asarray(X)[m], _gold(df)[m]
    v3 = getattr(anchors, "bank", None) is not None
    qg = None
    if v3:
        from daraarvec.anchor_bank import incident_groups
        qg = np.array(incident_groups(df[m]))
    grid = []
    # v3: α (examples vote) is searched with λ and τ; the vote never counts a report as its own neighbour.
    for alpha in (ALPHA_GRID if v3 else (0.0,)):
        A = anchors.with_alpha(alpha) if v3 else anchors
        for lam in LAMBDA_GRID:
            margin = (be.p2.margin_scores(Xc, A, lam, query_groups=qg) if v3
                      else be.p2.margin_scores(Xc, A, lam)).margin
            for tau in (TAU_FINE_GRID_V3 if v3 else TAU_FINE_GRID):
                grid.append((lam, tau, confusion_metrics(gold, margin > tau), alpha))

    feas = [g for g in grid if g[2]["precision"] >= MIN_PRECISION and g[2]["tp"] > 0]
    feasible = bool(feas)
    pool = feas if feasible else grid
    score = (lambda g: (round(g[2]["recall"], 12), round(g[2]["precision"], 12))) if feasible \
        else (lambda g: (round(g[2]["f2"], 12), round(g[2]["recall"], 12)))
    best = max(score(g) for g in pool)
    tied = [g for g in pool if score(g) == best]
    alpha = min(g[3] for g in tied)                                   # smallest vote weight that ties
    tied = [g for g in tied if g[3] == alpha]
    lam = min({g[0] for g in tied}, key=lambda v: (abs(v - LAMBDA_DEFAULT), v))
    taus = sorted(g[1] for g in tied if g[0] == lam)
    tau = taus[(len(taus) - 1) // 2]
    cm = next(g[2] for g in tied if g[0] == lam and g[1] == tau)
    return {"lambda": float(lam), "tau": float(tau), "alpha": float(alpha), "scorer": "v3" if v3 else "v2",
            "objective": ("max recall s.t. precision >= 0.80" if feasible
                          else "max F2 (precision >= 0.80 infeasible on calib)"),
            "precision": cm["precision"], "recall": cm["recall"], "f1": cm["f1"], "f2": cm["f2"],
            "feasible": feasible, "n_calib": int(m.sum()), "tied_tau_range": [taus[0], taus[-1]]}


def _breakdown(df: pd.DataFrame, gold: np.ndarray, pred: np.ndarray, col: str) -> dict:
    out = {}
    for key in sorted(df[col].unique()):
        k = (df[col] == key).to_numpy()
        cm = confusion_metrics(gold[k], pred[k])
        n_pos = cm["tp"] + cm["fn"]
        out[key] = {"n": int(k.sum()), "n_structural": n_pos, "tp": cm["tp"], "fp": cm["fp"],
                    "fn": cm["fn"], "tn": cm["tn"],
                    "recall": cm["recall"] if n_pos else None,          # undefined without positives
                    "precision": cm["precision"] if cm["tp"] + cm["fp"] else None,
                    "accuracy": _div(cm["tp"] + cm["tn"], k.sum())}
    return out


def _example(row: dict, margin: float, nearest: str) -> dict:
    return {"token_id": row["token_id"], "language": row["language"], "tier": row["tier"],
            "gold_failure_mode": row["gold_failure_mode"], "raw_text": row["raw_text"],
            "margin": round(float(margin), 4), "nearest_failure_mode": nearest}


def evaluate_thresholds(X: np.ndarray, df: pd.DataFrame, anchors, lam: float,
                        taus: list[float], backend: Backend | None = None) -> list[dict]:
    """One dict per τ on split == "test"."""
    be = backend or get_backend()
    m = _mask(df, "test")
    dt = df[m].reset_index(drop=True)
    gold = _gold(dt)
    r = be.p2.margin_scores(np.asarray(X)[m], anchors, lam)
    nearest = np.array([anchors.ids[int(i)] for i in r.failure_idx], dtype=object)
    recs = dt.to_dict("records")
    rows = []
    for tau in taus:
        pred = r.margin > tau
        cm = confusion_metrics(gold, pred)
        tp_idx = np.flatnonzero(gold & pred)
        mode_ok = sum(nearest[i] == recs[i]["gold_failure_mode"] for i in tp_idx)
        fn_idx = sorted(np.flatnonzero(gold & ~pred), key=lambda i: r.margin[i])          # worst first
        fp_idx = sorted(np.flatnonzero(~gold & pred), key=lambda i: -r.margin[i])
        rows.append({"tau": float(tau), "lambda": float(lam), "n_test": int(m.sum()), **cm,
                     "mode_accuracy": _div(mode_ok, len(tp_idx)) if len(tp_idx) else None,
                     "by_tier": _breakdown(dt, gold, pred, "tier"),
                     "by_language": _breakdown(dt, gold, pred, "language"),
                     "false_negatives": [_example(recs[i], r.margin[i], nearest[i]) for i in fn_idx],
                     "false_positives": [_example(recs[i], r.margin[i], nearest[i]) for i in fp_idx]})
    return rows


def _quantiles(v: np.ndarray) -> dict:
    if v.size == 0:
        return {}
    qs = {"min": 0.0, "p05": 0.05, "p25": 0.25, "p50": 0.5, "p75": 0.75, "p95": 0.95, "max": 1.0}
    return {k: round(float(np.quantile(v, q)), 4) for k, q in qs.items()}


# ------------------------------------------------------------------ dedup + velocity
def _cluster(be: Backend, df: pd.DataFrame, X: np.ndarray, res: list, threshold: float) -> dict:
    flagged = np.array([c.classification == CLASS_STRUCTURAL for c in res])
    tok, asset, ts = df["token_id"].tolist(), df["asset_id"].tolist(), df["timestamp"].tolist()
    if be.v2:   # v2: link only reports sharing a failure mode
        return be.p3.cluster_reports(tok, asset, ts, X, flagged, threshold=threshold,
                                     failure_modes=[c.failure_mode for c in res])
    return be.p3.cluster_reports(tok, asset, ts, X, flagged, threshold=threshold)


def calibrate_dedup(X: np.ndarray, df: pd.DataFrame, anchors, lam: float, tau: float,
                    backend: Backend | None = None) -> dict:
    """Pick the cluster cosine threshold maximizing pairwise F1 on split == "calib" only
    (ties → higher threshold: prefer under-merging). Reported metrics elsewhere use test/export."""
    be = backend or get_backend()
    m = _mask(df, "calib")
    d, Xc = df[m].reset_index(drop=True), np.asarray(X)[m]
    res = be.p2.classify(Xc, anchors, lam, tau)
    gold = dict(zip(d["token_id"], d["duplicate_group"]))
    rows = []
    for th in DEDUP_FINE_GRID:
        met = be.p3.pairwise_dedup_metrics(_cluster(be, d, Xc, res, th), gold)
        rows.append((round(met["f1"], 12), th, met))
    if not any(r[2]["n_gold_pairs"] for r in rows):
        th = CLUSTER_COS_THRESHOLD_LENS if be.space == "lens" else CLUSTER_COS_THRESHOLD
        return {"threshold": th, "calibrated": False, "note": "no gold duplicate pairs in calib"}
    f1, th, met = max(rows, key=lambda r: (r[0], r[1]))
    return {"threshold": th, "calibrated": True, "objective": "max pairwise F1 on calib",
            **{k: met[k] for k in ("precision", "recall", "f1", "n_pred_pairs", "n_gold_pairs")}}


def dedup_sensitivity(X: np.ndarray, df: pd.DataFrame, anchors, lam: float, tau: float,
                      backend: Backend | None = None,
                      thresholds: tuple[float, ...] = DEDUP_THRESHOLDS) -> list[dict]:
    be = backend or get_backend()
    res = be.p2.classify(X, anchors, lam, tau)
    flagged = np.array([c.classification == CLASS_STRUCTURAL for c in res])
    gold_groups = dict(zip(df["token_id"], df.get("duplicate_group", pd.Series([""] * len(df)))))
    out = []
    for th in thresholds:
        a = _cluster(be, df, X, res, th)
        met = be.p3.pairwise_dedup_metrics(a, gold_groups)
        n_clusters = len({c for c in a.values() if c is not None})
        out.append({"threshold": th, "n_flagged": int(flagged.sum()), "n_clusters": n_clusters,
                    **{k: (float(v) if isinstance(v, float) else v) for k, v in met.items()}})
    return out


def _hours_between(a: str, b: str) -> float:
    ta = datetime.fromisoformat(a).astimezone(timezone.utc)
    tb = datetime.fromisoformat(b).astimezone(timezone.utc)
    return (tb - ta).total_seconds() / 3600.0


def velocity_sensitivity(replay_path: str = DATA["replay"], lam: float = LAMBDA_DEFAULT,
                         tau: float = TAU_MARGIN_DEFAULT, thetas: list[float] = list(THETAS),
                         backend: Backend | None = None,
                         cluster_threshold: float | None = None,
                         stress_model: str = STRESS_MODEL_DEFAULT) -> list[dict]:
    """First AMBER/RED on the replay asset for each θ; hours before the collapse in the replay _meta."""
    be = backend or get_backend()
    meta, df = _load_replay(replay_path)
    asset = meta.get("asset_id") or df["asset_id"].iloc[0]
    collapse = meta.get("collapse")
    df = df[df["asset_id"] == asset].reset_index(drop=True)
    anchors = be.p2.anchors_from_matrix(be.load_anchor_matrix())
    X = be.embed(df)
    res = be.p2.classify(X, anchors, lam, tau)
    kw = {}
    if be.v2:
        cth = cluster_threshold if cluster_threshold is not None else CLUSTER_COS_THRESHOLD
        asg = _cluster(be, df, X, res, cth)
        kw = {"stress_model": stress_model, "cluster_ids": [asg[t] for t in df["token_id"]]}
    elif "P2" not in be.stubbed:   # real P2 but v1 pipeline: PRD per-report stress, explicitly
        kw = {"stress_model": "report"}
    out = []
    for th in thetas:
        tl = be.p2.asset_timeline(df["token_id"].tolist(), df["timestamp"].tolist(), X, res, anchors,
                                  theta_velocity=th, **kw)
        amber, red = be.p2.first_alert(tl, "AMBER"), be.p2.first_alert(tl, "RED")
        out.append({
            "theta": th, "asset_id": asset, "collapse": collapse,
            "first_amber": amber.timestamp if amber else None,
            "first_red": red.timestamp if red else None,
            "first_red_token_id": red.token_id if red else None,
            "stress_model": kw.get("stress_model", "report"),
            "first_red_trigger": (None if red is None else
                                  "stress" if red.stress >= STRESS_RED else "velocity"),
            "first_red_modes": red.active_failure_modes if red else None,
            "n_structural_before_first_red": (None if red is None else sum(
                c.classification == CLASS_STRUCTURAL and _hours_between(t, red.timestamp) >= 0
                for c, t in zip(res, df["timestamp"]))),
            "hours_before_collapse_amber": (round(_hours_between(amber.timestamp, collapse), 2)
                                            if amber and collapse else None),
            "hours_before_collapse_red": (round(_hours_between(red.timestamp, collapse), 2)
                                          if red and collapse else None),
            "n_reports": len(df), "n_structural": sum(c.classification == CLASS_STRUCTURAL for c in res),
            "n_red_points": sum(p.alert_level == "RED" for p in tl),
        })
    return out


def pick_theta(velocity: list[dict], lead_hours: float = RED_LEAD_HOURS) -> tuple[float, bool]:
    ok = [v["theta"] for v in velocity
          if v["hours_before_collapse_red"] is not None and v["hours_before_collapse_red"] >= lead_hours]
    return (max(ok), True) if ok else (THETA_VELOCITY_DEFAULT, False)


# ------------------------------------------------------------------ confusion zone
def confusion_zone(X: np.ndarray, df: pd.DataFrame, anchor_matrix: np.ndarray, anchors, lam: float,
                   tau: float, backend: Backend | None = None) -> dict:
    be = backend or get_backend()
    M = np.asarray(anchor_matrix, dtype=np.float64)
    Xv = np.asarray(X, dtype=np.float64)
    allX = np.vstack([M, Xv])
    coords, info = pca_2d(allX, fit_on=allX)
    r = be.p2.margin_scores(allX, anchors, lam)
    pts = []
    for i in range(allX.shape[0]):
        base = {"x": round(float(coords[i, 0]), 5), "y": round(float(coords[i, 1]), 5),
                "max_fail_cos": round(float(r.max_fail_cos[i]), 4),
                "n0_cos": round(float(r.n0_cos[i]), 4), "margin": round(float(r.margin[i]), 4),
                "nearest_failure_mode": anchors.ids[int(r.failure_idx[i])],
                "pred": CLASS_STRUCTURAL if r.margin[i] > tau else "Routine / Safe"}
        if i < M.shape[0]:
            pts.append({"id": ANCHOR_IDS[i], "kind": "anchor", "label": ANCHOR_IDS[i], "tier": None,
                        "language": None, "split": None, "gold_label": None, **base})
        else:
            row = df.iloc[i - M.shape[0]]
            pts.append({"id": row["token_id"], "kind": "report", "label": row["gold_failure_mode"],
                        "tier": row["tier"], "language": row["language"], "split": row["split"],
                        "gold_label": row["gold_label"], "raw_text": row["raw_text"], **base})
    return {"explained_variance_ratio": info["explained_variance_ratio"], "lambda": lam, "tau": tau,
            "margin_before": "max_fail_cos", "margin_after": "margin = max_fail_cos - lambda*n0_cos",
            "points": pts}


# ------------------------------------------------------------------ outputs
def _pr_table_md(report: dict) -> str:
    cal = report["calibration"]
    lines = [f"<!-- generated by daraarvec.evaluate; source = {report['source']} -->",
             "",
             (f"**Source: {report['source'].upper()}**" + (" — fake embeddings, NOT results." if
                                                         report["source"] == "stub" else "")),
             "",
             f"Embedding space: **{report.get('space', 'raw')}**. "
             f"Model `{report['model_id']}`, synthetic labeled validation set "
             f"(calib n={report['n_calib']}, test n={report['n_test']}). λ = {cal['lambda']:.2f} "
             f"(calibrated on calib only; objective: {cal['objective']}). Numbers below: **test split**.",
             "",
             "| τ | precision | recall | F1 | TP | FP | FN | TN | mode acc. (TP) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for row in report["thresholds"]:
        tag = " (calibrated)" if row.get("calibrated") else ""
        ma = "–" if row["mode_accuracy"] is None else f"{row['mode_accuracy']:.2f}"
        lines.append(f"| {row['tau']:.2f}{tag} | {row['precision']:.2f} | {row['recall']:.2f} | "
                     f"{row['f1']:.2f} | {row['tp']} | {row['fp']} | {row['fn']} | {row['tn']} | {ma} |")
    if report.get("tau_candidates_off_scale"):
        q = report["margin_quantiles"]
        lines += ["", f"> ⚠ Fewer than 10% of test margins fall in [0.10, 0.40]; τ candidates are off the "
                      f"observed margin scale (median {q.get('p50')}, p05 {q.get('p05')}, p95 {q.get('p95')})."]
    for row in report["thresholds"]:
        lines += ["", f"### Missed structural reports (false negatives) at τ = {row['tau']:.2f}"]
        if not row["false_negatives"]:
            lines.append("None.")
        for e in row["false_negatives"]:
            lines.append(f"- `{e['token_id']}` ({e['language']}, {e['tier']}, gold {e['gold_failure_mode']}, "
                         f"margin {e['margin']:+.3f}, nearest {e['nearest_failure_mode']}): {e['raw_text']}")
    cal_row = next((r for r in report["thresholds"] if r.get("calibrated")), None)
    if cal_row and cal_row["false_positives"]:
        lines += ["", f"### False alarms (false positives) at calibrated τ = {cal_row['tau']:.2f}"]
        for e in cal_row["false_positives"]:
            lines.append(f"- `{e['token_id']}` ({e['language']}, {e['tier']}, margin {e['margin']:+.3f}, "
                         f"nearest {e['nearest_failure_mode']}): {e['raw_text']}")
    return "\n".join(lines) + "\n"


def _dump(obj, path: str) -> None:
    def default(o):
        if isinstance(o, np.generic):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, default=default)
        fh.write("\n")


def _paths(real: bool, overrides: dict | None) -> dict:
    p = dict(DATA)
    if not real:  # stub run: use P4 data if it exists, else the fixtures
        p = {k: (v if os.path.exists(v) else FIXTURES[k]) for k, v in p.items()}
    p.update(overrides or {})
    return p


def run_all(real: bool, out_dir: str = "../evaluation/outputs", paths: dict | None = None,
            space: str = EMBED_SPACE_DEFAULT, pipeline: str = "v2", scorer: str = "v2") -> dict:
    be = get_backend(real, space)
    be.pipeline = pipeline
    p = _paths(real, paths)
    os.makedirs(out_dir, exist_ok=True)

    M = be.load_anchor_matrix()
    bank = None
    if scorer == "v3" and be.space == "lens" and be.source == "real":
        from daraarvec.anchor_bank import build_bank, load_bank
        build_bank()
        bank = load_bank()
    be.scorer = "v3" if bank is not None else "v2"
    anchors = be.p2.anchors_from_matrix(M, bank=bank) if bank is not None else be.p2.anchors_from_matrix(M)
    df = load_labeled(p["validation"])
    X = be.embed(df)

    cal = calibrate(X, df, anchors, be)
    lam, tau = cal["lambda"], cal["tau"]
    anchors = anchors.with_alpha(cal["alpha"]) if bank is not None else anchors
    taus = list(TAU_CANDIDATES) + ([tau] if tau not in TAU_CANDIDATES else [])
    thr = evaluate_thresholds(X, df, anchors, lam, taus, be)
    for row in thr:
        row["calibrated"] = row["tau"] == tau

    test = _mask(df, "test")
    tm = be.p2.margin_scores(np.asarray(X)[test], anchors, lam).margin
    in_band = float(np.mean((tm >= MARGIN_BAND[0]) & (tm <= MARGIN_BAND[1]))) if tm.size else 0.0
    g = _gold(df)[test]

    dcal = calibrate_dedup(X, df, anchors, lam, tau, be)
    cth = dcal["threshold"]
    ex = _load_export(p["export"])
    ths = DEDUP_THRESHOLDS_LENS if be.space == "lens" else DEDUP_THRESHOLDS
    ths = tuple(sorted(set(ths) | {cth}))
    dedup = dedup_sensitivity(be.embed(ex), ex, anchors, lam, tau, be, thresholds=ths)
    dmask = _mask(df, "test")
    dedup_test = dedup_sensitivity(np.asarray(X)[dmask], df[dmask].reset_index(drop=True), anchors,
                                   lam, tau, be, thresholds=(cth,))
    vel = velocity_sensitivity(p["replay"], lam, tau, list(THETAS), be, cluster_threshold=cth)
    theta, theta_found = pick_theta(vel)

    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    calibration = {"lambda": lam, "tau": tau, "theta_velocity": theta,
                   "cluster_threshold": cth, "space": be.space,
                   "stress_model": STRESS_MODEL_DEFAULT if be.v2 else "report",
                   "mode_gated_clusters": be.v2, "source": be.source,
                   "scorer": be.scorer, "alpha": cal.get("alpha", 0.0),
                   "knn_k": anchors.bank.k if getattr(anchors, "bank", None) is not None else None,
                   "generated_at": generated}
    report = {
        "source": be.source, "stubbed_phases": list(be.stubbed), "model_id": be.model_id,
        "generated_at": generated, "synthetic_data": True, "inputs": p,
        "n_calib": int(_mask(df, "calib").sum()), "n_test": int(test.sum()),
        "space": be.space, "pipeline": be.pipeline, "calibration": cal, "thresholds": thr,
        "dedup_calibration": dcal, "dedup": dedup, "dedup_test_split": dedup_test,
        "velocity": vel, "theta_velocity": theta, "theta_velocity_found": theta_found,
        "theta_velocity_note": (f"largest θ with first RED ≥ {RED_LEAD_HOURS:g} h before collapse"
                                if theta_found else
                                f"no θ in {list(THETAS)} gives a RED ≥ {RED_LEAD_HOURS:g} h before collapse; "
                                f"theta_velocity left at default {THETA_VELOCITY_DEFAULT}"),
        "cluster_threshold_note": (f"calibrated on calib split ({cth}); export + test tables are held-out. "
                                   "PRD 0.78 kept in the table for comparison"),
        "margin_quantiles": _quantiles(tm),
        "margin_quantiles_structural": _quantiles(tm[g]),
        "margin_quantiles_routine": _quantiles(tm[~g]),
        "margin_fraction_in_band": round(in_band, 4), "margin_band": list(MARGIN_BAND),
        "tau_candidates_off_scale": bool(in_band < OFF_SCALE_FRACTION),
        "param2_calls": int(be.get_call_count()),
    }
    cz = confusion_zone(X, df, M, anchors, lam, tau, be)
    cz = {"source": be.source, **cz}

    _dump(calibration, os.path.join(out_dir, os.path.basename(CALIBRATION_PATH)))
    _dump(report, os.path.join(out_dir, "eval_report.json"))
    _dump(cz, os.path.join(out_dir, "confusion_zone.json"))
    with open(os.path.join(out_dir, "pr_table.md"), "w", encoding="utf-8") as fh:
        fh.write(_pr_table_md(report))
    return report


def _summary(r: dict) -> str:
    c = r["calibration"]
    out = [f"source={r['source']} model={r['model_id']} n_calib={r['n_calib']} n_test={r['n_test']} "
           f"param2_calls={r['param2_calls']}",
           f"calibrated λ={c['lambda']:.2f} τ={c['tau']:.2f} feasible={c['feasible']} "
           f"(calib P={c['precision']:.2f} R={c['recall']:.2f})",
           "test:  τ     P     R     F1   FN  FP  modeacc"]
    for t in r["thresholds"]:
        ma = "  –" if t["mode_accuracy"] is None else f"{t['mode_accuracy']:.2f}"
        out.append(f"      {t['tau']:.2f}  {t['precision']:.2f}  {t['recall']:.2f}  {t['f1']:.2f}  "
                   f"{t['fn']:>2}  {t['fp']:>2}  {ma}{'  ← calibrated' if t['calibrated'] else ''}")
    out.append(f"margin quantiles(test)={r['margin_quantiles']} in-band={r['margin_fraction_in_band']} "
               f"off_scale={r['tau_candidates_off_scale']}")
    for d in r["dedup"]:
        out.append(f"dedup th={d['threshold']:.2f} P={d['precision']:.2f} R={d['recall']:.2f} "
                   f"F1={d['f1']:.2f} clusters={d['n_clusters']} flagged={d['n_flagged']}")
    for v in r["velocity"]:
        out.append(f"velocity θ={v['theta']}: first AMBER {v['first_amber']} first RED {v['first_red']} "
                   f"({v['first_red_trigger']}) lead={v['hours_before_collapse_red']} h")
    out.append(f"θ_velocity={r['theta_velocity']} ({r['theta_velocity_note']})")
    return "\n".join(out)


def _headline(r: dict) -> dict:
    cal = next(t for t in r["thresholds"] if t.get("calibrated"))
    prd = {round(t["tau"], 2): t for t in r["thresholds"]}
    cth = r["dedup_calibration"]["threshold"]
    d_ex = next((d for d in r["dedup"] if d["threshold"] == cth), None)
    d_prd = next((d for d in r["dedup"] if d["threshold"] == CLUSTER_COS_THRESHOLD), None)
    v = next((x for x in r["velocity"] if x["theta"] == r["theta_velocity"]), r["velocity"][0])
    return {"space": r["space"], "tau": cal["tau"], "precision": cal["precision"], "recall": cal["recall"],
            "f1": cal["f1"], "mode_acc": cal["mode_accuracy"],
            "recall_at_prd_taus": {k: prd[k]["recall"] for k in TAU_CANDIDATES if k in prd},
            "margin_p95": r["margin_quantiles"].get("p95"), "in_band": r["margin_fraction_in_band"],
            "dedup_threshold": cth, "dedup_f1_export": d_ex["f1"] if d_ex else None,
            "dedup_f1_export_at_078": d_prd["f1"] if d_prd else None,
            "dedup_f1_test": r["dedup_test_split"][0]["f1"] if r["dedup_test_split"] else None,
            "stress_model": v.get("stress_model"), "first_red": v["first_red"],
            "red_lead_h": v["hours_before_collapse_red"],
            "n_structural_before_first_red": v.get("n_structural_before_first_red"),
            "red_points": v["n_red_points"], "n_reports": v["n_reports"]}


def _ablation_md(raw: dict, lens: dict, v2: dict | None = None) -> str:
    """v2 given → three columns: v1 raw · v2 lens · v3 lens (citizen-voice bank + examples vote)."""
    if v2 is not None:
        return _ablation_md3(raw, v2, lens)
    a, b = _headline(raw), _headline(lens)
    f = lambda x, d=2: "–" if x is None else (f"{x:.{d}f}" if isinstance(x, float) else str(x))
    rows = [
        ("Test precision / recall / F1 (calibrated τ)",
         f"{f(a['precision'])} / {f(a['recall'])} / {f(a['f1'])} (τ={f(a['tau'])})",
         f"{f(b['precision'])} / {f(b['recall'])} / {f(b['f1'])} (τ={f(b['tau'])})"),
        ("Failure-mode accuracy (true positives)", f(a["mode_acc"]), f(b["mode_acc"])),
        ("Recall at PRD τ = 0.15 / 0.25 / 0.35",
         " / ".join(f(a["recall_at_prd_taus"].get(t)) for t in TAU_CANDIDATES),
         " / ".join(f(b["recall_at_prd_taus"].get(t)) for t in TAU_CANDIDATES)),
        ("Test margin p95 · share in [0.10, 0.40]", f"{f(a['margin_p95'])} · {f(a['in_band'])}",
         f"{f(b['margin_p95'])} · {f(b['in_band'])}"),
        ("Dedup pairwise F1, export (calibrated threshold)",
         f"{f(a['dedup_f1_export'])} @ {a['dedup_threshold']}", f"{f(b['dedup_f1_export'])} @ {b['dedup_threshold']}"),
        ("Dedup pairwise F1, export @ PRD 0.78", f(a["dedup_f1_export_at_078"]), f(b["dedup_f1_export_at_078"])),
        ("Dedup pairwise F1, validation test split", f(a["dedup_f1_test"]), f(b["dedup_f1_test"])),
        ("Replay: stress model", a["stress_model"], b["stress_model"]),
        ("Replay: first RED (lead before collapse)", f"{a['first_red']} ({f(a['red_lead_h'], 1)} h)",
         f"{b['first_red']} ({f(b['red_lead_h'], 1)} h)"),
        ("Replay: structural reports needed before first RED", f(a["n_structural_before_first_red"]),
         f(b["n_structural_before_first_red"])),
        ("Replay: RED points / reports", f"{a['red_points']} / {a['n_reports']}", f"{b['red_points']} / {b['n_reports']}"),
    ]
    out = ["<!-- generated by daraarvec.evaluate --space both -->", "",
           "# Ablation: PRD v1 (raw space, per-report stress) vs v2 (Language-Neutral Lens + Corroborated Pressure)",
           "", f"Source: {lens['source']}. Same model, same data, same calib/test split; thresholds calibrated on calib only.",
           "", "| Metric | v1 raw | v2 lens |", "|---|---|---|"]
    out += [f"| {m} | {x} | {y} |" for m, x, y in rows]
    return "\n".join(out) + "\n"


def _acc(r: dict) -> float | None:
    c = next((t for t in r["thresholds"] if t.get("calibrated")), None)
    return None if c is None else (c["tp"] + c["tn"]) / c["n_test"]


def _ablation_md3(raw: dict, v2: dict, v3: dict) -> str:
    H = [_headline(raw), _headline(v2), _headline(v3)]
    acc = [_acc(raw), _acc(v2), _acc(v3)]
    f = lambda x, d=2: "–" if x is None else (f"{x:.{d}f}" if isinstance(x, float) else str(x))
    row = lambda name, g: f"| {name} | " + " | ".join(g(h, i) for i, h in enumerate(H)) + " |"
    lines = [
        "<!-- generated by daraarvec.evaluate --space both --scorer v3 -->", "",
        "# Ablation: v1 (raw, PRD as written) · v2 (Language-Neutral Lens) · v3 (citizen-voice bank + labelled-examples vote)",
        "", f"Source: {v3['source']}. Same model, same data, same calib/test split; every threshold "
        "(λ, τ, and v3's vote weight α) calibrated on calib only; numbers are the **test** split.",
        "v3 adds: citizen-voice symptom phrases per failure mode (top-3 match), routine split into sub-types, and a "
        "cosine-weighted vote of the 7 most similar labelled **calib** reports (same-incident examples excluded during calibration).",
        "", "| Metric | v1 raw | v2 lens | v3 lens |", "|---|---|---|---|",
        row("Test accuracy (calibrated τ)", lambda h, i: f(acc[i], 3)),
        row("Test precision / recall / F1", lambda h, i: f"{f(h['precision'])} / {f(h['recall'])} / {f(h['f1'])} (τ={f(h['tau'])})"),
        row("Failure-mode accuracy (true positives)", lambda h, i: f(h["mode_acc"])),
        row("Recall at τ = 0.15 / 0.25 / 0.35", lambda h, i: " / ".join(f(h["recall_at_prd_taus"].get(t)) for t in TAU_CANDIDATES)),
        row("Dedup pairwise F1, export (calibrated threshold)", lambda h, i: f"{f(h['dedup_f1_export'])} @ {h['dedup_threshold']}"),
        row("Dedup pairwise F1, validation test split", lambda h, i: f(h["dedup_f1_test"])),
        row("Replay: first RED (lead before collapse)", lambda h, i: f"{h['first_red']} ({f(h['red_lead_h'], 1)} h)"),
        row("Replay: structural reports before first RED", lambda h, i: f(h["n_structural_before_first_red"])),
        row("Replay: RED points / reports", lambda h, i: f"{h['red_points']} / {h['n_reports']}"),
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="DaraarVec precision/recall evaluation harness")
    ap.add_argument("--real", action="store_true", help="use real Phase 1–4 modules and data")
    ap.add_argument("--out", default="../evaluation/outputs")
    ap.add_argument("--space", choices=["lens", "raw", "both"], default="both",
                    help="both: lens → --out, v1 raw baseline → --out/raw_baseline, plus ablation.md")
    ap.add_argument("--scorer", choices=["v2", "v3"], default="v3",
                    help="v3: citizen-voice phrase bank + nearest-examples vote (lens space); v2: centroid margin")
    a = ap.parse_args(argv)
    if a.space != "both" or not a.real:
        print(_summary(run_all(real=a.real, out_dir=a.out, space="raw" if a.space == "both" else a.space,
                               scorer=a.scorer)))
        return
    raw = run_all(real=True, out_dir=os.path.join(a.out, "raw_baseline"), space="raw", pipeline="v1")
    v2 = None
    if a.scorer == "v3":   # keep the v2 lens numbers beside v3 so the gain is auditable
        v2 = run_all(real=True, out_dir=os.path.join(a.out, "v2_lens_baseline"), space="lens", scorer="v2")
    lens = run_all(real=True, out_dir=a.out, space="lens", scorer=a.scorer)
    md = _ablation_md(raw, lens, v2)
    with open(os.path.join(a.out, "ablation.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print(_summary(lens))
    print()
    print(md)


if __name__ == "__main__":
    main()
