# Phase 5 — Precision/recall evaluation harness (+ calibration, Confusion Zone data)

> **PASTE INTO A NEW CLAUDE CODE SESSION:**
> You are building Phase 5 of DaraarVec in this directory. Read `PRD.md` (§5.2 λ/τ calibration, §5.3, Module 4, Module 5) and `phases/00-overview.md` (shared constants, schemas, file ownership, stub convention), then this file. Create `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt`, and empty `__init__.py` files verbatim from the overview if absent. Build exactly the Interface Contract below, only in files Phase 5 owns. No ML libraries: metrics and PCA in numpy. Starts immediately: stub Phase 1/2/3/4 per the overview convention. When real phases exist, run `python -m daraarvec.evaluate --real` and report the numbers as-is — never tune data or thresholds on the `test` split. Finish with `pytest -q` green.

## Scope
1. Calibrate λ ∈ `LAMBDA_GRID`, τ (fine grid 0.00–0.50 step 0.01) on `split == "calib"` only, maximizing recall subject to precision ≥ 0.80 (life-safety bias; if infeasible, maximize F2 and say so).
2. Report on `split == "test"` the PRD Module 5 table at τ ∈ `TAU_CANDIDATES` (+ calibrated τ): TP/FP/FN/TN, precision, recall, F1, failure-mode accuracy among true positives, per-tier and per-language recall, and **named** FN and FP examples (token_id, language, raw_text, margin, nearest mode).
3. Dedup quality: `pairwise_dedup_metrics` (P3) on the export CSV at cosine thresholds {0.70, 0.74, 0.78, 0.82, 0.86}.
4. Velocity sensitivity on `morbi_replay.jsonl`: first AMBER/RED timestamp and hours-before-collapse for θ ∈ {0.005, 0.01, 0.02, 0.04} using P2 `asset_timeline`/`first_alert`; pick θ_velocity = the largest θ that still yields a RED ≥ 24 h before collapse — and report if none does (do not edit data to make it work).
5. Confusion Zone (Module 4): 2D PCA (numpy SVD, fit on anchors + validation embeddings) with per-point margin before/after N0 subtraction.
6. Distribution check: if < 10% of test margins fall within [0.10, 0.40], flag `"tau_candidates_off_scale": true` with the observed margin quantiles.

## Interface contract
```python
# daraarvec/evaluate.py
def load_labeled(path: str = "data/validation_labeled.csv") -> pd.DataFrame   # LabeledRecord columns
def confusion_metrics(gold_structural: np.ndarray, pred_structural: np.ndarray) -> dict
    # {"tp","fp","fn","tn","precision","recall","f1","f2"}; zero-division → 0.0
def calibrate(X: np.ndarray, df: pd.DataFrame, anchors) -> dict
    # uses only df.split == "calib"; returns {"lambda", "tau", "objective", "precision", "recall", "feasible"}
def evaluate_thresholds(X: np.ndarray, df: pd.DataFrame, anchors, lam: float,
                        taus: list[float]) -> list[dict]
    # one dict per tau on split == "test": metrics + "mode_accuracy", "by_tier", "by_language",
    # "false_negatives": [ {token_id, language, tier, raw_text, margin, nearest_failure_mode} ], "false_positives": [...]
def velocity_sensitivity(replay_path: str = "data/morbi_replay.jsonl", lam: float = ..., tau: float = ...,
                         thetas: list[float] = [0.005, 0.01, 0.02, 0.04]) -> list[dict]
    # {theta, first_amber, first_red, hours_before_collapse_red}
def run_all(real: bool) -> dict     # writes every output below; CLI: python -m daraarvec.evaluate [--real]

# daraarvec/projection.py
def pca_2d(X: np.ndarray, fit_on: np.ndarray | None = None) -> tuple[np.ndarray, dict]
    # returns (n, 2) coords and {"components": (2, D) list, "mean": (D,) list, "explained_variance_ratio": [a, b]}
```

### Output files (consumed by Phase 6 UI; JSON, UTF-8, `ensure_ascii=False`)
- `outputs/calibration.json`: `{"lambda": f, "tau": f, "theta_velocity": f, "cluster_threshold": f, "source": "real"|"stub", "generated_at": ISO}`
- `outputs/eval_report.json`: `{"source", "model_id", "n_calib", "n_test", "calibration": {...}, "thresholds": [evaluate_thresholds rows], "dedup": [...], "velocity": [...], "margin_quantiles": {...}, "tau_candidates_off_scale": bool, "param2_calls": int}`
- `outputs/pr_table.md`: Markdown table τ | precision | recall | F1 | FN count, then named FN examples (for README/slides).
- `outputs/confusion_zone.json`: `{"explained_variance_ratio": [..], "points": [{"id", "kind": "anchor"|"report", "label": "F1".."N0"|gold, "tier", "language", "x", "y", "max_fail_cos", "n0_cos", "margin", "pred"}]}`

Every output carries `"source": "stub"` when any stub was used, so fake numbers can never be mistaken for results.

## Inputs from other phases (stub if absent)
| Need | Real source | Stub file |
|---|---|---|
| `embed_texts`, `get_call_count`, `load_anchor_matrix`, `tag_script` | P1 | `daraarvec/stubs/p5_phase1.py` — **label-aware** fake: anchors = 6 random orthonormal unit vectors; a stub `embed_labeled(df)` builds X = normalize(α·anchor[gold_failure_mode] + β·anchor[N0] + noise) with tier-dependent α/β (adversarial/emotional closer to the boundary) so metrics are non-trivial |
| `anchors_from_matrix`, `margin_scores`, `classify`, `asset_timeline`, `first_alert` | P2 | `daraarvec/stubs/p5_phase2.py` — minimal implementations of the PRD §5.2 formulas matching the P2 contract signatures |
| `cluster_reports`, `pairwise_dedup_metrics` | P3 | `daraarvec/stubs/p5_phase3.py` — union-find on cos > threshold per asset |
| `validation_labeled.csv`, export CSV + labels, `morbi_replay.jsonl` | P4 | `tests/fixtures/p5_*.csv/jsonl` — ~40 labeled rows covering all tiers/modes, both splits; ~15-line replay |

## Tests (`tests/test_p5_*.py`)
- `confusion_metrics` hand cases incl. zero-division.
- `calibrate` never reads test rows (mutate test rows → identical result).
- `evaluate_thresholds` returns 3 rows for `TAU_CANDIDATES`, FN examples are real rows.
- `pca_2d` on rank-2 synthetic data recovers ≥ 0.99 explained variance.
- `run_all(real=False)` writes all four outputs with `"source": "stub"`.

## Non-goals
- No changes to scoring/drift/cluster logic (report bugs to the owning phase instead).
- No dataset edits (P4) — even if results look bad. No UMAP/sklearn.
- No charts/UI rendering (Phase 6 draws from the JSON). No README authoring beyond `outputs/pr_table.md`.
