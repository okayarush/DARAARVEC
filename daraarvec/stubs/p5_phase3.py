# STUB — replace with daraarvec.cluster (Phase 3)
"""Union-find on cos > threshold per asset; pairwise dedup metrics."""
from __future__ import annotations

from datetime import datetime
from itertools import combinations

import numpy as np

from daraarvec.config import CLUSTER_COS_THRESHOLD


# STUB — replace with daraarvec.cluster.cluster_reports (Phase 3)
def cluster_reports(token_ids, asset_ids, timestamps, X, flagged,
                    threshold: float = CLUSTER_COS_THRESHOLD, linkage: str = "single") -> dict:
    X = np.asarray(X, dtype=np.float64)
    flagged = np.asarray(flagged, dtype=bool)
    out: dict[str, str | None] = {t: None for t in token_ids}
    by_asset: dict[str, list[int]] = {}
    for i in np.flatnonzero(flagged):
        by_asset.setdefault(asset_ids[i], []).append(int(i))
    for asset, idx in by_asset.items():
        idx.sort(key=lambda i: (datetime.fromisoformat(timestamps[i]), token_ids[i]))
        parent = list(range(len(idx)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        S = X[idx] @ X[idx].T
        for a, b in combinations(range(len(idx)), 2):
            if S[a, b] > threshold:
                parent[find(b)] = find(a)
        groups: dict[int, list[int]] = {}
        for k in range(len(idx)):
            groups.setdefault(find(k), []).append(k)
        for n, g in enumerate(sorted(groups.values(), key=min), start=1):
            for k in g:
                out[token_ids[idx[k]]] = f"{asset}_CLUSTER_{n:02d}"
    return out


# STUB — replace with daraarvec.cluster.pairwise_dedup_metrics (Phase 3)
def pairwise_dedup_metrics(assignment: dict, gold_groups: dict) -> dict:
    flagged = sorted(t for t, c in assignment.items() if c is not None)
    pred, gold = set(), set()
    for a, b in combinations(flagged, 2):
        if assignment[a] == assignment[b]:
            pred.add((a, b))
        ga, gb = gold_groups.get(a, ""), gold_groups.get(b, "")
        if ga and ga == gb:
            gold.add((a, b))
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 1.0
    r = tp / len(gold) if gold else 1.0
    return {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0,
            "n_pred_pairs": len(pred), "n_gold_pairs": len(gold)}
