"""Phase 3 — cross-lingual clustering / deduplication of Structural-Risk reports.

Per asset, flagged reports are linked iff cosine > threshold (strict). Clusters are connected
components (single-link, union-find) or, with linkage="complete", a greedy complete-link pass in
timestamp order. Pure numpy; never calls the embedding model.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations

import numpy as np

from daraarvec.config import CLASS_STRUCTURAL, CLUSTER_COS_THRESHOLD

if os.environ.get("DARAARVEC_USE_STUBS") == "1":
    from daraarvec.stubs.p3_phase1 import tag_script
else:
    try:
        from daraarvec.script_tag import tag_script
    except ImportError:  # STUB: Phase 1 not built yet
        from daraarvec.stubs.p3_phase1 import tag_script

_LINKAGES = ("single", "complete")


@dataclass(frozen=True)
class Cluster:
    cluster_id: str                 # f"{asset_id}_CLUSTER_{n:02d}"
    asset_id: str
    token_ids: list[str]            # timestamp order
    first_seen: str
    last_seen: str                  # ISO timestamps
    scripts: list[str]              # distinct tag_script values, sorted
    failure_modes: list[str]        # distinct, sorted
    medoid_token_id: str            # member with max mean cos to other members
    mean_intra_cos: float           # 1.0 for singletons
    size: int
    # Phase 6 recurrence signal (filled by daraarvec.signals.recurrence.annotate_recurrence):
    recurrence_count: int = 0                                   # distinct local days the mode recurred on this asset
    recurrence_days: list[str] = field(default_factory=list)    # ISO dates (YYYY-MM-DD), ascending


def _cluster_id(asset_id: str, n: int) -> str:
    return f"{asset_id}_CLUSTER_{n:02d}"


def _order_key(timestamp: str, token_id: str) -> tuple[datetime, str]:
    # Parse so that differing UTC offsets compare by real instant, not string order.
    return datetime.fromisoformat(timestamp), token_id


def _check_rows(n: int, X: np.ndarray, **cols) -> np.ndarray:
    for name, col in cols.items():
        if len(col) != n:
            raise ValueError(f"{name} has length {len(col)}, expected {n}")
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2 or X.shape[0] != n:
        raise ValueError(f"X must be (n={n}, D), got {X.shape}")
    return X


def _find(parent: list[int], i: int) -> int:
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


def _single_link(S: np.ndarray, threshold: float) -> list[list[int]]:
    m = len(S)
    parent = list(range(m))
    for i, j in zip(*np.nonzero(np.triu(S > threshold, k=1))):
        ri, rj = _find(parent, int(i)), _find(parent, int(j))
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    groups: dict[int, list[int]] = {}
    for i in range(m):
        groups.setdefault(_find(parent, i), []).append(i)
    return list(groups.values())


def _complete_link(S: np.ndarray, threshold: float) -> list[list[int]]:
    # Rows of S are in timestamp order. Each report joins the eligible cluster (cos > threshold to
    # every member) with the highest minimum cosine; ties → earliest-created cluster.
    clusters: list[list[int]] = []
    for i in range(len(S)):
        best, best_min = None, -np.inf
        for c, members in enumerate(clusters):
            mn = S[i, members].min()
            if mn > threshold and mn > best_min:
                best, best_min = c, mn
        if best is None:
            clusters.append([i])
        else:
            clusters[best].append(i)
    return clusters


def pairwise_similarity(X: np.ndarray) -> np.ndarray:
    """(n, n) cosine matrix of unit rows. Compute once per batch and pass as S= to cluster_reports and
    to daraarvec.signals.confidence.neighborhood_confidence so both share the same distances."""
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError(f"X must be 2-D, got {X.shape}")
    return X @ X.T


def cluster_reports(token_ids: list[str], asset_ids: list[str], timestamps: list[str],
                    X: np.ndarray, flagged: np.ndarray,
                    threshold: float = CLUSTER_COS_THRESHOLD,
                    linkage: str = "single",
                    failure_modes: list[str | None] | None = None,
                    S: np.ndarray | None = None) -> dict[str, str | None]:
    """token_id -> cluster_id; None for non-flagged. Never clusters across asset_ids.

    failure_modes (v2, optional): when given, reports are only linked if they share a failure mode
    (mode-gated incidents) — stops "everything about this bridge" chaining into one cluster.
    Numbering stays per asset.

    X: (n, D) unit rows; flagged: (n,) bool (classification == Structural Risk).
    Cluster numbers per asset are 1..k by earliest member (timestamp, then token_id).
    """
    n = len(token_ids)
    flagged = np.asarray(flagged, dtype=bool)
    X = _check_rows(n, X, asset_ids=asset_ids, timestamps=timestamps, flagged=flagged)
    if linkage not in _LINKAGES:
        raise ValueError(f"linkage must be one of {_LINKAGES}, got {linkage!r}")
    if len(set(token_ids)) != n:
        raise ValueError("token_ids must be unique")

    assignment: dict[str, str | None] = {t: None for t in token_ids}
    by_asset: dict[str, list[int]] = {}
    for i in np.flatnonzero(flagged):
        by_asset.setdefault(asset_ids[i], []).append(int(i))

    if failure_modes is not None and len(failure_modes) != n:
        raise ValueError(f"failure_modes has length {len(failure_modes)}, expected {n}")
    link = _single_link if linkage == "single" else _complete_link
    for asset, idx in by_asset.items():
        idx.sort(key=lambda i: _order_key(timestamps[i], token_ids[i]))
        if S is not None:   # Phase 6: reuse the batch similarity matrix (pairwise_similarity)
            Sa = np.asarray(S, dtype=np.float64)[np.ix_(idx, idx)]
        else:
            Xa = X[idx]
            Sa = Xa @ Xa.T
        if failure_modes is not None:
            fm = np.array([str(failure_modes[i]) for i in idx], dtype=object)
            Sa = np.where(fm[:, None] == fm[None, :], Sa, -np.inf)
        groups = link(Sa, threshold)
        # idx is in (timestamp, token_id) order, so min local index == earliest member.
        for n_, g in enumerate(sorted(groups, key=min), start=1):
            cid = _cluster_id(asset, n_)
            for k in g:
                assignment[token_ids[idx[k]]] = cid
    return assignment


def _cluster_number(cluster_id: str) -> int:
    return int(cluster_id.rsplit("_", 1)[1])


def summarize_clusters(assignment: dict[str, str | None], token_ids: list[str], asset_ids: list[str],
                       timestamps: list[str], texts: list[str], X: np.ndarray,
                       failure_modes: list[str | None]) -> list[Cluster]:
    """Evidence summary per cluster, sorted by asset_id then cluster number. Uses tag_script on texts."""
    n = len(token_ids)
    X = _check_rows(n, X, asset_ids=asset_ids, timestamps=timestamps, texts=texts,
                    failure_modes=failure_modes)
    pos = {t: i for i, t in enumerate(token_ids)}
    members: dict[str, list[int]] = {}
    for tok, cid in assignment.items():
        if cid is None:
            continue
        if tok not in pos:
            raise ValueError(f"assigned token_id {tok!r} not in token_ids")
        members.setdefault(cid, []).append(pos[tok])

    out: list[Cluster] = []
    for cid, idx in members.items():
        idx.sort(key=lambda i: _order_key(timestamps[i], token_ids[i]))
        assets = {asset_ids[i] for i in idx}
        if len(assets) != 1:
            raise ValueError(f"{cid} spans multiple assets: {sorted(assets)}")
        m = len(idx)
        if m == 1:
            medoid, mean_cos = idx[0], 1.0
        else:
            Xa = X[idx]
            S = Xa @ Xa.T
            off = S.sum(axis=1) - np.diag(S)
            medoid = idx[int(np.argmax(off / (m - 1)))]   # ties → earliest member
            mean_cos = float(off.sum() / (m * (m - 1)))
        out.append(Cluster(
            cluster_id=cid,
            asset_id=asset_ids[idx[0]],
            token_ids=[token_ids[i] for i in idx],
            first_seen=timestamps[idx[0]],
            last_seen=timestamps[idx[-1]],
            scripts=sorted({tag_script(texts[i]) for i in idx}),
            failure_modes=sorted({failure_modes[i] for i in idx if failure_modes[i] is not None}),
            medoid_token_id=token_ids[medoid],
            mean_intra_cos=mean_cos,
            size=m,
        ))
    out.sort(key=lambda c: (c.asset_id, _cluster_number(c.cluster_id)))
    return out


def pairwise_dedup_metrics(assignment: dict[str, str | None],
                           gold_groups: dict[str, str]) -> dict:
    """Pairwise precision/recall/F1 over flagged token pairs (assignment value not None).

    gold_groups: token_id -> duplicate_group ("" or missing = unique). A predicted pair shares a
    cluster_id; a gold pair shares a non-empty duplicate_group. Gold pairs with a non-flagged member
    are out of scope (that is a classification miss, not a dedup miss). Empty denominators give the
    vacuous value 1.0 (no predicted pairs → precision 1.0; no gold pairs → recall 1.0).
    """
    flagged = sorted(t for t, c in assignment.items() if c is not None)
    pred, gold = set(), set()
    for a, b in combinations(flagged, 2):
        if assignment[a] == assignment[b]:
            pred.add((a, b))
        ga, gb = gold_groups.get(a, ""), gold_groups.get(b, "")
        if ga and ga == gb:
            gold.add((a, b))
    tp = len(pred & gold)
    precision = tp / len(pred) if pred else 1.0
    recall = tp / len(gold) if gold else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1,
            "n_pred_pairs": len(pred), "n_gold_pairs": len(gold)}


def format_cluster_table(clusters: list[Cluster]) -> str:
    rows = [f"{'cluster_id':<34} {'size':>4} {'cos':>5}  {'scripts':<28} {'modes':<10} medoid"]
    for c in clusters:
        rows.append(f"{c.cluster_id:<34} {c.size:>4} {c.mean_intra_cos:>5.2f}  "
                    f"{','.join(c.scripts):<28} {','.join(c.failure_modes):<10} {c.medoid_token_id}")
    return "\n".join(rows)


def _read_csv(path: str):
    """Read a CSV whose disclosure header may be leading '#' lines (only leading lines are skipped)."""
    import pandas as pd

    with open(path, encoding="utf-8") as fh:
        skip = 0
        for line in fh:
            if not line.startswith("#"):
                break
            skip += 1
    return pd.read_csv(path, dtype=str, keep_default_na=False, skiprows=skip)


def run_demo(csv_path: str = "data/aaple_sarkar_morbi_export.csv",
             linkage: str = "single") -> tuple[list[Cluster], dict | None]:
    """Classify + cluster a grievance CSV; returns clusters and metrics if a .labels.csv sits beside it."""
    if os.environ.get("DARAARVEC_USE_STUBS") == "1":
        from daraarvec.stubs.p3_phase1 import embed_texts
        from daraarvec.stubs.p3_phase2 import classify, load_anchors
    else:
        try:
            from daraarvec.embed import embed_texts
        except ImportError:  # STUB: Phase 1 not built yet
            from daraarvec.stubs.p3_phase1 import embed_texts
        try:
            from daraarvec.scoring import classify, load_anchors
        except ImportError:  # STUB: Phase 2 not built yet
            from daraarvec.stubs.p3_phase2 import classify, load_anchors

    df = _read_csv(csv_path)
    texts = df["raw_text"].tolist()
    X = embed_texts(texts)
    anchors, kw, cth, gate = load_anchors(), {}, CLUSTER_COS_THRESHOLD, False
    if os.environ.get("DARAARVEC_USE_STUBS") != "1":
        # v2: score and cluster in Language-Neutral Lens space with Phase 5 calibration, if built.
        import json
        from daraarvec.config import CALIBRATION_PATH, LENS_ANCHORS_PATH, LENS_PATH
        if os.path.exists(CALIBRATION_PATH):
            with open(CALIBRATION_PATH, encoding="utf-8") as fh:
                cal = json.load(fh)
            kw = {"lam": cal["lambda"], "tau": cal["tau"]}
            cth, gate = cal.get("cluster_threshold", cth), cal.get("mode_gated_clusters", False)
            if cal.get("space") == "lens" and os.path.exists(LENS_PATH) and os.path.exists(LENS_ANCHORS_PATH):
                from daraarvec.lens import load_lens, load_lens_anchor_matrix
                from daraarvec.scoring import anchors_from_matrix
                X = load_lens().transform(X, texts)
                from daraarvec.anchor_bank import bank_for_calibration
                anchors = anchors_from_matrix(load_lens_anchor_matrix(), bank=bank_for_calibration(cal))
    results = classify(X, anchors, **kw)
    flagged = np.array([r.classification == CLASS_STRUCTURAL for r in results])
    tok, asset, ts = df["token_id"].tolist(), df["asset_id"].tolist(), df["timestamp"].tolist()
    assignment = cluster_reports(tok, asset, ts, X, flagged, threshold=cth, linkage=linkage,
                                 failure_modes=[r.failure_mode for r in results] if gate else None)
    clusters = summarize_clusters(assignment, tok, asset, ts, texts, X,
                                  [r.failure_mode for r in results])
    metrics = None
    labels_path = csv_path[:-4] + ".labels.csv"
    if os.path.exists(labels_path):
        lab = _read_csv(labels_path)
        if "duplicate_group" in lab.columns:
            metrics = pairwise_dedup_metrics(assignment, dict(zip(lab["token_id"], lab["duplicate_group"])))
    return clusters, metrics


if __name__ == "__main__":  # python -m daraarvec.cluster [csv] [single|complete]
    args = sys.argv[1:]
    clusters, metrics = run_demo(*args)
    print(format_cluster_table(clusters))
    if metrics is not None:
        print(metrics)
