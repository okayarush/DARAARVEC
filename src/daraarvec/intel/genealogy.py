"""Structural Incident Genealogy: a deterministic graph of how scattered reports converge into an incident.

Nodes: report (structural, or near-miss shown separately) · incident cluster · failure mode.
Edges, each carrying its provenance (cosine, Δt, threshold that admitted it):
  echo        report↔report inside one mode-gated cluster with cos ≥ cluster threshold — the same observation
              retold (often in another language). These are the single-link edges that built the cluster.
  convergent  strongest report pair between two DIFFERENT clusters of the same asset and the same failure
              mode within 72 h — independent observations corroborating one mechanism.
              weight = cos · exp(−Δt / 48 h)
  member      report → its cluster;   attributes  cluster → mode
  sub_threshold  near-miss report → its nearest mode (not escalated; shown so it is not invisible)
Never: an edge between reports only because they share an asset, or across assets, or across modes.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np

CONVERGENCE_WINDOW_H = 72.0
DECAY_H = 48.0


def _h(a: str, b: str) -> float:
    return abs((datetime.fromisoformat(a) - datetime.fromisoformat(b)).total_seconds()) / 3600.0


def build_genealogy(reports: list[dict], Z: np.ndarray, threshold: float) -> dict:
    """reports: dicts with token_id, asset_id, timestamp, raw_text, script, language?, classification,
    failure_mode, nearest_failure_mode, margin_score, cluster_id, near_miss (bool). Z: lens rows (same order)."""
    nodes, edges = [], []
    idx = {r["token_id"]: i for i, r in enumerate(reports)}
    struct = [r for r in reports if r["failure_mode"]]
    near = [r for r in reports if r.get("near_miss")]
    modes_used = sorted({r["failure_mode"] for r in struct} | {r["nearest_failure_mode"] for r in near})
    for m in modes_used:
        nodes.append({"id": f"mode:{m}", "kind": "mode", "mode": m})
    clusters: dict[str, list[dict]] = {}
    for r in struct:
        clusters.setdefault(r["cluster_id"] or f"solo:{r['token_id']}", []).append(r)
    for cid, mem in clusters.items():
        mem.sort(key=lambda r: r["timestamp"])
        nodes.append({"id": f"cluster:{cid}", "kind": "cluster", "cluster_id": cid, "asset_id": mem[0]["asset_id"],
                      "mode": mem[0]["failure_mode"], "size": len(mem), "first_seen": mem[0]["timestamp"],
                      "scripts": sorted({m["script"] for m in mem})})
        edges.append({"source": f"cluster:{cid}", "target": f"mode:{mem[0]['failure_mode']}", "kind": "attributes",
                      "t": mem[0]["timestamp"]})
    for r in struct + near:
        nodes.append({"id": f"report:{r['token_id']}", "kind": "report", "token_id": r["token_id"],
                      "asset_id": r["asset_id"], "timestamp": r["timestamp"], "text": r["raw_text"],
                      "script": r["script"], "language": r.get("language"), "mode": r["failure_mode"],
                      "nearest_mode": r["nearest_failure_mode"], "margin": r["margin_score"],
                      "near_miss": bool(r.get("near_miss")), "cluster_id": r.get("cluster_id")})
    for cid, mem in clusters.items():
        for r in mem:
            edges.append({"source": f"report:{r['token_id']}", "target": f"cluster:{cid}", "kind": "member",
                          "t": r["timestamp"]})
        for a in range(len(mem)):
            for b in range(a + 1, len(mem)):
                ra, rb = mem[a], mem[b]
                c = float(Z[idx[ra["token_id"]]] @ Z[idx[rb["token_id"]]])
                if c >= threshold:
                    edges.append({"source": f"report:{ra['token_id']}", "target": f"report:{rb['token_id']}",
                                  "kind": "echo", "cos": round(c, 4), "dt_h": round(_h(ra["timestamp"], rb["timestamp"]), 2),
                                  "admitted_by": f"cos ≥ cluster threshold {threshold:.2f}, same mode",
                                  "cross_lingual": ra["script"] != rb["script"], "t": rb["timestamp"]})
    keys = sorted(clusters)
    for a in range(len(keys)):
        for b in range(a + 1, len(keys)):
            A, B = clusters[keys[a]], clusters[keys[b]]
            if A[0]["asset_id"] != B[0]["asset_id"] or A[0]["failure_mode"] != B[0]["failure_mode"]:
                continue
            best = None
            for ra in A:
                for rb in B:
                    dt = _h(ra["timestamp"], rb["timestamp"])
                    if dt > CONVERGENCE_WINDOW_H:
                        continue
                    c = float(Z[idx[ra["token_id"]]] @ Z[idx[rb["token_id"]]])
                    w = c * float(np.exp(-dt / DECAY_H))
                    if best is None or w > best[0]:
                        best = (w, c, dt, ra, rb)
            if best:
                w, c, dt, ra, rb = best
                later = max(ra["timestamp"], rb["timestamp"])
                edges.append({"source": f"report:{ra['token_id']}", "target": f"report:{rb['token_id']}",
                              "kind": "convergent", "cos": round(c, 4), "dt_h": round(dt, 2), "weight": round(w, 4),
                              "admitted_by": f"distinct clusters, same asset + mode {A[0]['failure_mode']}, Δt ≤ {CONVERGENCE_WINDOW_H:.0f} h",
                              "cross_lingual": ra["script"] != rb["script"], "t": later})
    for r in near:
        edges.append({"source": f"report:{r['token_id']}", "target": f"mode:{r['nearest_failure_mode']}",
                      "kind": "sub_threshold", "margin": r["margin_score"], "t": r["timestamp"]})
    edges.sort(key=lambda e: (e["t"], e["kind"]))
    return {"nodes": nodes, "edges": edges, "threshold": threshold,
            "rules": {"echo": "same cluster, cos ≥ threshold", "convergent": "different clusters, same asset & mode, Δt ≤ 72 h",
                      "never": "no edge from shared asset alone, across assets, or across modes"}}
