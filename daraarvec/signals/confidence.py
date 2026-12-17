"""Neighbourhood Confidence — k-NN label entropy around each classified report.

Reuses the batch similarity matrix from Phase 3 (daraarvec.cluster.pairwise_similarity, the same S passed
to cluster_reports(S=...)); nothing is re-embedded or recomputed here.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from daraarvec.config import ANCHOR_IDS, CONFIDENCE_HIGH, CONFIDENCE_LOW, KNN_K, NOISE_ID

STRUCTURAL_LABEL = "STRUCTURAL"


@dataclass(frozen=True)
class NeighborhoodConfidence:
    entropy: np.ndarray            # (n,) normalized Shannon entropy of neighbour labels ∈ [0, 1]
    agree_share: np.ndarray        # (n,) weighted share of neighbours carrying the report's own label
    confidence: np.ndarray         # (n,) confidence_score ∈ [0, 1]
    neighbors: np.ndarray          # (n, k) neighbour column indices into S (−1 = none)


def report_label(failure_mode: str | None, granularity: str = "class") -> str:
    """k-NN vote label. granularity="class": STRUCTURAL / N0 — "is this alert real?" (confidence_score).
    granularity="mode": F1..F5 / N0 — "is it the right failure mode?" (mode_confidence).
    Assumption: confidence_score uses "class"; on real data flagged reports about one bridge neighbour
    other failure modes of the same bridge, so 6-way votes mark nearly every true alert "contested"."""
    if granularity not in ("class", "mode"):
        raise ValueError("granularity must be 'class' or 'mode'")
    if failure_mode is None:
        return NOISE_ID
    return STRUCTURAL_LABEL if granularity == "class" else failure_mode


def neighborhood_confidence(S: np.ndarray, labels: list[str], own_labels: list[str] | None = None,
                            k: int = KNN_K, exclude_self: bool = True,
                            weighted: bool = True, n_classes: int | None = None) -> NeighborhoodConfidence:
    """S: (n, m) similarities from n query reports to m labelled reports (square batch S: n == m).

    labels: m neighbour labels (predicted F1..F5/N0 for a batch; gold labels for a reference bank).
    own_labels: n query labels (defaults to labels when S is square).
    confidence_score = agree_share · (1 − ½·H_norm).
      Assumption: entropy alone calls a report "confident" when all neighbours agree on a *different*
      label (e.g. a flagged F1 surrounded by N0 noise). Gating by own-label agreement makes unanimous
      disagreement score 0, unanimous agreement 1, and a mixed (high-entropy) neighbourhood is discounted
      by up to half — low entropy = high confidence only when the neighbourhood agrees with the report.
    H_norm = H / log(min(k, n_classes)); n_classes defaults to 2 for class labels, 6 for mode labels; weights = max(cos, 0) when weighted (votes from orthogonal or
    opposite reports carry nothing).
    """
    S = np.asarray(S, dtype=np.float64)
    if S.ndim != 2 or S.shape[1] != len(labels):
        raise ValueError(f"S {S.shape} does not match {len(labels)} labels")
    n, m = S.shape
    own = list(own_labels) if own_labels is not None else list(labels)
    if len(own) != n:
        raise ValueError("own_labels must have one entry per row of S")
    work = S.copy()
    if exclude_self and n == m:
        np.fill_diagonal(work, -np.inf)
    kk = max(0, min(k, m - (1 if exclude_self and n == m else 0)))
    lab = np.array(labels, dtype=object)
    classes = sorted(set(labels) | set(own))
    if n_classes is None:
        n_classes = len(ANCHOR_IDS) if any(l in ANCHOR_IDS[:-1] for l in classes) else 2
    hmax = np.log(max(2, min(kk, n_classes))) if kk else 1.0
    ent, agree, conf = np.ones(n), np.zeros(n), np.zeros(n)
    nbrs = -np.ones((n, k), dtype=np.int64)
    for i in range(n):
        if kk == 0:
            continue
        idx = np.argpartition(-work[i], kk - 1)[:kk]
        idx = idx[np.argsort(-work[i, idx])]
        nbrs[i, :kk] = idx
        w = np.clip(work[i, idx], 0.0, None) if weighted else np.ones(kk)
        if w.sum() <= 0:
            continue   # no informative neighbours → entropy 1, agreement 0, confidence 0
        p = np.array([w[lab[idx] == c].sum() for c in classes]) / w.sum()
        nz = p[p > 0]
        ent[i] = float(-(nz * np.log(nz)).sum() / hmax)
        agree[i] = float(w[lab[idx] == own[i]].sum() / w.sum())
        conf[i] = agree[i] * (1.0 - 0.5 * min(ent[i], 1.0))
    return NeighborhoodConfidence(entropy=ent, agree_share=agree, confidence=conf, neighbors=nbrs)


def confidence_badge(score: float) -> str:
    """Triage-queue badge."""
    if score >= CONFIDENCE_HIGH:
        return "HIGH"
    if score >= CONFIDENCE_LOW:
        return "CONTESTED"
    return "LOW"
