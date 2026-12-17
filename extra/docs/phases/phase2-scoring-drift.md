# Phase 2 — Contrastive margin classifier + Collapse Axis / Drift Velocity

> **PASTE INTO A NEW CLAUDE CODE SESSION:**
> You are building Phase 2 of DaraarVec in this directory. Read `PRD.md` (§5.2 steps 3 and 5, §5.3, §7.2) and `phases/00-overview.md` (shared constants, schemas, file ownership, stub convention), then this file. Create `daraarvec/config.py`, `daraarvec/schemas.py`, `requirements.txt`, and empty `__init__.py` files verbatim from the overview if absent. Build exactly the Interface Contract below, only in files Phase 2 owns. This is pure numpy math on precomputed vectors — never call the model inside scoring functions. Starts immediately: Phase 1 (`load_anchor_matrix`) may not exist yet — stub it per the overview convention in `daraarvec/stubs/p2_phase1.py`. Finish with `pytest -q` green.

## Scope
1. `daraarvec/scoring.py` — anchor container + Contrastive Margin Scoring (PRD §5.2.3).
2. `daraarvec/drift.py` — Collapse Direction, calibrated Structural Stress, rolling Drift Velocity, alert levels, per-asset timeline (PRD §5.2.5).

## Interface contract
```python
# daraarvec/scoring.py
@dataclass(frozen=True)
class Anchors:
    F: np.ndarray        # (5, D) rows F1..F5
    n0: np.ndarray       # (D,)
    ids: tuple[str, ...] # FAILURE_IDS
def load_anchors(path: str = ANCHORS_PATH) -> Anchors         # wraps Phase 1 load_anchor_matrix
def anchors_from_matrix(M: np.ndarray) -> Anchors             # M: (6, D) in ANCHOR_IDS order

@dataclass(frozen=True)
class MarginResult:      # all arrays length n
    fail_cos: np.ndarray      # (n, 5) cos to F1..F5
    n0_cos: np.ndarray        # (n,)
    max_fail_cos: np.ndarray  # (n,)
    failure_idx: np.ndarray   # (n,) int argmax over F
    margin: np.ndarray        # (n,) max_fail_cos − λ·n0_cos
def margin_scores(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT) -> MarginResult
    # X: (n, D) unit rows. Validates shapes; does NOT renormalize silently (assert ‖x‖≈1).

@dataclass(frozen=True)
class ClassResult:
    classification: str        # CLASS_STRUCTURAL if margin > tau else CLASS_ROUTINE (strict >, per PRD)
    failure_mode: str | None   # FAILURE_IDS[failure_idx] when Structural, else None
    margin_score: float
    nearest_failure_mode: str  # always set (useful for FN analysis)
def classify(X: np.ndarray, anchors: Anchors, lam: float = LAMBDA_DEFAULT,
             tau: float = TAU_MARGIN_DEFAULT) -> list[ClassResult]

# daraarvec/drift.py
def collapse_direction(anchors: Anchors) -> np.ndarray
    # d = (mean(F) − n0) / ‖mean(F) − n0‖ ; shape (D,)
def structural_stress(X: np.ndarray, anchors: Anchors, calibrated: bool = True) -> np.ndarray
    # raw = X @ d ; calibrated = (raw − n0·d) / (f̄·d − n0·d)  where f̄ = mean(F) (unnormalized). (n,) float
def drift_velocity(hours: np.ndarray, s: np.ndarray, window_hours: float = DRIFT_WINDOW_HOURS) -> np.ndarray
    # hours: (n,) sorted ascending, hours since an origin. For each i: OLS slope of s over points with
    # hours in [hours[i] − window, hours[i]]; < 2 points or zero time variance → 0.0. Units: stress/hour.
def alert_level(s: float, velocity: float, active_modes: int,
                theta_velocity: float = THETA_VELOCITY_DEFAULT) -> str
    # RED if s ≥ STRESS_RED or (velocity > theta and active_modes ≥ MIN_MODES_FOR_VELOCITY_RED)
    # AMBER if s ≥ STRESS_AMBER ; else GREEN
@dataclass(frozen=True)
class TimelinePoint:
    token_id: str; timestamp: str; hours: float
    stress: float; velocity: float; active_failure_modes: list[str]; alert_level: str
def asset_timeline(token_ids: list[str], timestamps: list[str], X: np.ndarray,
                   results: list[ClassResult], anchors: Anchors,
                   theta_velocity: float = THETA_VELOCITY_DEFAULT,
                   window_hours: float = DRIFT_WINDOW_HOURS) -> list[TimelinePoint]
    # One asset. Sorts by timestamp. Stress computed for every report; velocity, active modes and
    # alerts computed over Structural-Risk reports only (active modes = distinct failure_mode in window).
    # Routine reports get alert_level "GREEN" and velocity of the latest structural point (0.0 if none).
def first_alert(timeline: list[TimelinePoint], level: str = "RED") -> TimelinePoint | None
    # Feeds the computed Counterfactual Save Banner (PRD Module 1).
```
Timestamps: parse with `datetime.fromisoformat`; must carry tz offset; mixed offsets are handled by converting to UTC.

## Inputs from other phases (stub if absent)
| Need | Real source | Stub (`daraarvec/stubs/p2_phase1.py`) |
|---|---|---|
| `load_anchor_matrix()` | P1 `daraarvec/anchors.py` | (6, 1024) fake-embed of `"__anchor_"+id` per overview rule |

Tests should build vectors by hand instead of relying on stub semantics: e.g. orthonormal basis where F_i = e_i, n0 = e_6, and X rows mixed from known anchors, so expected margins/stress are analytic.

## Tests (`tests/test_p2_*.py`)
- Margin: x = F3 exactly → failure F3, margin = 1 − λ·(F3·n0); x = n0 → Routine.
- tau boundary: margin == tau → Routine.
- Stress calibration: s(n0) = 0, s(f̄/‖f̄‖) direction sanity, s(mean F) = 1 within 1e-6 when using unnormalized f̄.
- Drift: linear s = 0.02·h → velocity 0.02 after ≥2 points; single point → 0.
- Alert: table-driven over the three RED/AMBER/GREEN branches incl. velocity rule needing ≥2 modes.
- Timeline: mixed routine/structural, out-of-order timestamps, `first_alert` returns earliest RED.

## Non-goals
- No embedding calls, no model loading, no anchors.npy building (P1).
- No clustering or cluster_id assignment (P3). No λ/τ/θ calibration, no P/R metrics (P5).
- No CSV/JSON I/O, no pipeline orchestration, no UI (Phase 6).
- Do not edit `config.py` thresholds; accept overrides only via function arguments.
