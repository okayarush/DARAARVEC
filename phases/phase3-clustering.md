# Phase 3 — Cross-lingual clustering / deduplication

> **PASTE INTO A NEW CLAUDE CODE SESSION:**
> You are building Phase 3 of DaraarVec in this directory. Read `PRD.md` (§2.2 "Isolated Ticket Silos", §5.2 step 4, §7.2 `cluster_id`, Module 3) and `phases/00-overview.md` (shared constants, schemas, file ownership, stub convention), then this file. Create `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt`, and empty `__init__.py` files verbatim from the overview if absent. Build exactly the Interface Contract below, only in `daraarvec/cluster.py`, your stubs and your tests. Pure numpy; never call the model inside clustering functions. Starts immediately: stub Phase 1 (`embed_texts`, `tag_script`), Phase 2 (`classify`) and Phase 4 (sample CSV) per the overview convention. Finish with `pytest -q` green.

## Scope
`daraarvec/cluster.py`: group Structural-Risk reports of the same `asset_id` whose pairwise cosine > `CLUSTER_COS_THRESHOLD` (0.78) into Structural Incident Clusters, and summarize each cluster as evidence for the nodal-officer queue.

Algorithm (fixed, deterministic): per asset, build graph over flagged reports with edge iff cos > threshold; clusters = connected components (union-find, single-link) by default; `linkage="complete"` option = greedy complete-link (a report joins a cluster only if cos > threshold to every member, processed in timestamp order) to counter chaining. Singletons are clusters too (every flagged report gets a cluster_id). Cluster numbering per asset: 1..k ordered by earliest member timestamp, ties by token_id.

## Interface contract
```python
# daraarvec/cluster.py
@dataclass(frozen=True)
class Cluster:
    cluster_id: str                 # f"{asset_id}_CLUSTER_{n:02d}"
    asset_id: str
    token_ids: list[str]            # timestamp order
    first_seen: str; last_seen: str # ISO timestamps
    scripts: list[str]              # distinct tag_script values, sorted
    failure_modes: list[str]        # distinct, sorted
    medoid_token_id: str            # member with max mean cos to other members (evidence card headline)
    mean_intra_cos: float           # 1.0 for singletons
    size: int

def cluster_reports(token_ids: list[str], asset_ids: list[str], timestamps: list[str],
                    X: np.ndarray, flagged: np.ndarray,
                    threshold: float = CLUSTER_COS_THRESHOLD,
                    linkage: str = "single") -> dict[str, str | None]
    # token_id -> cluster_id; None for non-flagged. Never clusters across asset_ids.
    # X: (n, D) unit rows; flagged: (n,) bool (classification == Structural Risk).

def summarize_clusters(assignment: dict[str, str | None], token_ids: list[str], asset_ids: list[str],
                       timestamps: list[str], texts: list[str], X: np.ndarray,
                       failure_modes: list[str | None]) -> list[Cluster]
    # Sorted by asset_id, then cluster number. Uses tag_script (P1) on texts.

def pairwise_dedup_metrics(assignment: dict[str, str | None],
                           gold_groups: dict[str, str]) -> dict
    # gold_groups: token_id -> duplicate_group ("" = unique). Pairwise precision/recall/F1 over
    # flagged token pairs: {"precision", "recall", "f1", "n_pred_pairs", "n_gold_pairs"}. Used by Phase 5.
```

## Inputs from other phases (stub if absent)
| Need | Real source | Stub file |
|---|---|---|
| `embed_texts`, `tag_script` | P1 `daraarvec/embed.py`, `daraarvec/script_tag.py` | `daraarvec/stubs/p3_phase1.py` — fake embed per overview rule; `tag_script` may be a crude first-char Unicode block lookup |
| `classify` | P2 `daraarvec/scoring.py` | `daraarvec/stubs/p3_phase2.py` — returns Structural/F1 for all rows (only used in the demo script/integration test) |
| sample CSV | P4 `data/aaple_sarkar_morbi_export.csv` (+ `.labels.csv`) | `tests/` fixture: ~12 rows, 2 assets, 3 duplicate groups across gu/hi/en, built as vectors = group centroid + small noise, renormalized |

Core functions take `X` and `flagged` as arguments, so unit tests need no stubbed semantics — construct vectors directly.

## Tests (`tests/test_p3_*.py`)
- Same-asset near-duplicates (cos 0.9) merge; identical text on different assets never merges.
- cos exactly 0.78 does not link (strict >).
- Chaining: A–B 0.8, B–C 0.8, A–C 0.5 → single: 1 cluster; complete: 2.
- Numbering stable under input shuffle; non-flagged → None; singletons get ids.
- `pairwise_dedup_metrics` on a hand-checked toy case.
- Integration (`@pytest.mark.integration`, real P1/P2/P4): run on sample CSV; print cluster table with scripts per cluster.

## Non-goals
- No margin scoring or alert logic (P2); no threshold tuning (P5 sweeps it).
- No data authoring (P4). No pipeline that writes triage JSON, no UI, no "escalate to PWD" action (Phase 6).
- No sklearn/hdbscan; no clustering across assets; no use of Routine reports.
