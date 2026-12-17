"""Contrastive Margin Scoring (PRD §5.2 step 3). Pure numpy on precomputed unit vectors."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

import numpy as np

from daraarvec.config import (
    ANCHOR_IDS,
    ANCHORS_PATH,
    CLASS_ROUTINE,
    CLASS_STRUCTURAL,
    FAILURE_IDS,
    LAMBDA_DEFAULT,
    TAU_MARGIN_DEFAULT,
)

if os.environ.get("DARAARVEC_USE_STUBS") == "1":
    from daraarvec.stubs.p2_phase1 import load_anchor_matrix
else:
    try:
        from daraarvec.anchors import load_anchor_matrix
    except ImportError:  # STUB: Phase 1 not built yet
        from daraarvec.stubs.p2_phase1 import load_anchor_matrix

_NORM_ATOL = 1e-3


@dataclass(frozen=True)
class Bank:
    """v3 scorer extras (daraarvec.anchor_bank): citizen-voice phrases, routine sub-types, labelled examples.
    All rows are unit vectors in the same space as the anchors. Built offline; nothing is generated."""
    phrases: tuple[np.ndarray, ...]   # per failure mode: (n_i, D) phrase vectors (PRD + citizen-voice)
    routine: np.ndarray               # (m, D) routine sub-type prototypes (litter, lights, praise, …)
    examples: np.ndarray              # (e, D) labelled reference reports (calib split only)
    example_structural: np.ndarray    # (e,) bool gold labels of `examples`
    example_groups: np.ndarray | None = None   # (e,) incident group of each example (duplicate group or token id)
    alpha: float = 0.0                # weight of the nearest-examples vote in the margin
    k: int = 7                        # neighbours in the vote
    topk: int = 3                     # a mode's score = mean of its k closest phrases


@dataclass(frozen=True)
class Anchors:
    F: np.ndarray         # (5, D) rows F1..F5
    n0: np.ndarray        # (D,)
    ids: tuple[str, ...]  # FAILURE_IDS
    bank: Bank | None = field(default=None, compare=False)

    def with_alpha(self, alpha: float) -> "Anchors":
        return self if self.bank is None else replace(self, bank=replace(self.bank, alpha=float(alpha)))


def anchors_from_matrix(M: np.ndarray, bank: Bank | None = None) -> Anchors:
    M = np.asarray(M, dtype=np.float64)
    if M.ndim != 2 or M.shape[0] != len(ANCHOR_IDS):
        raise ValueError(f"anchor matrix must be ({len(ANCHOR_IDS)}, D), got {M.shape}")
    _check_unit(M, "anchor")
    F = M[: len(FAILURE_IDS)].copy()
    n0 = M[len(FAILURE_IDS)].copy()
    F.setflags(write=False)
    n0.setflags(write=False)
    return Anchors(F=F, n0=n0, ids=tuple(FAILURE_IDS), bank=bank)


def load_anchors(path: str = ANCHORS_PATH) -> Anchors:
    return anchors_from_matrix(load_anchor_matrix(path))


def _check_unit(X: np.ndarray, what: str) -> None:
    norms = np.linalg.norm(X, axis=1)
    if not np.allclose(norms, 1.0, atol=_NORM_ATOL):
        bad = int(np.argmax(np.abs(norms - 1.0)))
        raise ValueError(f"{what} rows must be unit-norm; row {bad} has norm {norms[bad]:.6f}")


def _validate_X(X: np.ndarray, anchors: Anchors, require_unit: bool = True) -> np.ndarray:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim == 1:
        X = X[None, :]
    if X.ndim != 2 or X.shape[1] != anchors.F.shape[1]:
        raise ValueError(f"X must be (n, {anchors.F.shape[1]}), got {X.shape}")
    if require_unit and X.shape[0]:
        _check_unit(X, "X")
    return X


@dataclass(frozen=True)
class MarginResult:
    fail_cos: np.ndarray      # (n, 5)
    n0_cos: np.ndarray        # (n,)
    max_fail_cos: np.ndarray  # (n,)
    failure_idx: np.ndarray   # (n,) int
    margin: np.ndarray        # (n,)
    knn_vote: np.ndarray | None = None   # (n,) ∈ [−1, 1], v3 only: weighted vote of the k nearest labelled examples
    alpha: float = 0.0


SELF_MATCH_COS = 0.999   # an example identical to the query never votes for itself


def _topk_mean(S: np.ndarray, k: int) -> np.ndarray:
    k = max(1, min(k, S.shape[1]))
    return np.sort(S, axis=1)[:, -k:].mean(axis=1)


def knn_vote(X: np.ndarray, bank: Bank, query_groups=None) -> np.ndarray:
    """Cosine-weighted vote of the k nearest labelled examples: +1 structural, −1 routine.
    query_groups (calibration only): examples from the query's own incident group may not vote — a
    paraphrase of the same incident would otherwise make calibration over-confident."""
    if X.shape[0] == 0 or bank.examples.shape[0] == 0:
        return np.zeros(X.shape[0])
    S = X @ bank.examples.T
    S = np.where(S > SELF_MATCH_COS, -np.inf, S)
    if query_groups is not None and bank.example_groups is not None:
        S = np.where(np.asarray(query_groups)[:, None] == bank.example_groups[None, :], -np.inf, S)
    k = min(bank.k, S.shape[1])
    nn = np.argpartition(-S, k - 1, axis=1)[:, :k]
    w = np.clip(np.take_along_axis(S, nn, axis=1), 0.0, None)
    y = np.where(bank.example_structural[nn], 1.0, -1.0)
    return (w * y).sum(axis=1) / (w.sum(axis=1) + 1e-9)


def margin_scores(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT, query_groups=None) -> MarginResult:
    """v2: M(x) = max_i cos(x, f_i) − λ·cos(x, n0). Rows of X must already be unit-norm.

    v3 (anchors.bank set): each mode scores the mean of its 3 closest phrases (centroid + PRD phrases +
    citizen-voice symptoms); the routine side takes its closest sub-type; and a vote of the k nearest
    labelled examples is added:  M(x) = max_i s_i(x) − λ·max_j cos(x, r_j) + α·vote(x).
    In v3, fail_cos stays the centroid cosine (it names the mode); max_fail_cos is the phrase score
    and n0_cos the closest routine sub-type, i.e. exactly the two terms the margin uses."""
    X = _validate_X(X, anchors)
    b = anchors.bank
    fail_cos = X @ anchors.F.T                      # per-mode centroid cosine: names the failure mode
    failure_idx = (np.argmax(fail_cos, axis=1) if X.shape[0]
                   else np.zeros(0, dtype=np.int64))
    if b is None:
        n0_cos = X @ anchors.n0
        max_fail_cos = fail_cos[np.arange(X.shape[0]), failure_idx]
        vote = None
        margin = max_fail_cos - lam * n0_cos
    else:
        # v3 decides structural-vs-routine; the mode stays the centroid's (it keeps paraphrases of one
        # incident on the same mode, which mode-gated clustering relies on).
        phrase = (np.stack([_topk_mean(X @ np.vstack([anchors.F[i][None, :], P]).T, b.topk)
                            for i, P in enumerate(b.phrases)], axis=1) if X.shape[0] else np.zeros((0, len(b.phrases))))
        max_fail_cos = phrase.max(axis=1) if X.shape[0] else np.zeros(0)
        if X.shape[0]:   # mode = centroid + phrase evidence together
            failure_idx = np.argmax(fail_cos + phrase, axis=1).astype(np.int64)
        n0_cos = (np.max(X @ np.vstack([anchors.n0[None, :], b.routine]).T, axis=1)
                  if X.shape[0] else np.zeros(0))
        vote = knn_vote(X, b, query_groups)
        margin = max_fail_cos - lam * n0_cos + b.alpha * vote
    return MarginResult(fail_cos, n0_cos, max_fail_cos, failure_idx.astype(np.int64), margin,
                        knn_vote=vote, alpha=float(b.alpha) if b else 0.0)


@dataclass(frozen=True)
class ClassResult:
    classification: str
    failure_mode: str | None
    margin_score: float
    nearest_failure_mode: str


def classify(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT,
             tau: float = TAU_MARGIN_DEFAULT) -> list[ClassResult]:
    """Structural Risk iff margin > tau (strict, PRD §5.2.3)."""
    r = margin_scores(X, anchors, lam)
    out = []
    for m, idx in zip(r.margin, r.failure_idx):
        nearest = anchors.ids[int(idx)]
        structural = bool(m > tau)
        out.append(ClassResult(
            classification=CLASS_STRUCTURAL if structural else CLASS_ROUTINE,
            failure_mode=nearest if structural else None,
            margin_score=float(m),
            nearest_failure_mode=nearest,
        ))
    return out
