# Shared constants. Contract file — do not edit; change via phases/00-overview.md only.
MODEL_ID = "bharatgenai/Param2-Embedding-1.4B"
EMBED_DIM = 1024                      # truncated (Matryoshka) + re-normalized
ANCHOR_IDS = ("F1", "F2", "F3", "F4", "F5", "N0")   # row order of anchors.npy
FAILURE_IDS = ANCHOR_IDS[:5]
NOISE_ID = "N0"
ANCHORS_PATH = "data/anchors.npy"
ANCHORS_META_PATH = "data/anchors_meta.json"
CLASS_STRUCTURAL = "Structural Risk"
CLASS_ROUTINE = "Routine / Safe"
LAMBDA_DEFAULT = 0.90                 # PRD 5.2: λ ∈ [0.85, 1.0]
LAMBDA_GRID = (0.85, 0.90, 0.95, 1.00)
TAU_MARGIN_DEFAULT = 0.25
TAU_CANDIDATES = (0.15, 0.25, 0.35)   # PRD Module 5
CLUSTER_COS_THRESHOLD = 0.78          # PRD 5.2 step 4
STRESS_AMBER = 0.35                   # PRD 5.2 step 5
STRESS_RED = 0.65
THETA_VELOCITY_DEFAULT = 0.01         # stress units per hour; calibrated by Phase 5
DRIFT_WINDOW_HOURS = 24
MIN_MODES_FOR_VELOCITY_RED = 2
CALIBRATION_PATH = "../evaluation/outputs/calibration.json"   # written by Phase 5, optional override of defaults

# ---- v2: Language-Neutral Lens + Corroborated Collapse Pressure (see phases/00-overview.md §v2)
EMBED_SPACE_DEFAULT = "lens"          # "lens" | "raw"
LENS_PATH = "data/lens.npz"
LENS_ANCHORS_PATH = "data/anchors_lens.npy"
LENS_SHRINK = 8.0                     # pseudo-count pulling sparse scripts toward the global mean
CLUSTER_COS_THRESHOLD_LENS = 0.50     # default in lens space; Phase 5 calibrates on calib split
STRESS_MODEL_DEFAULT = "pressure"     # "pressure" (corroborated, asset-level) | "report" (PRD v1 per-report)
PRESSURE_BETA = 0.30                  # one report contributes ≤ 0.30 < STRESS_AMBER: no single citizen trips AMBER
PRESSURE_HALF_LIFE_HOURS = 24.0       # evidence weight halves every 24 h
PRESSURE_HORIZON_HOURS = 96.0         # older evidence (≤ 1/16 weight) is dropped
MIN_POINTS_FOR_VELOCITY = 3           # pressure model: a slope through 2 points is not a trend

# ---- Phase 6: Advanced Signals (pure vector arithmetic; no new models)
JERK_MIN_POINTS = 4                   # quadratic fit needs > 3 points to be more than interpolation
JERK_THETA = THETA_VELOCITY_DEFAULT / DRIFT_WINDOW_HOURS   # stress/h²: curvature adding θ_velocity of slope per window
KNN_K = 7
CONFIDENCE_HIGH = 0.70                # badge thresholds on confidence_score ∈ [0, 1]
CONFIDENCE_LOW = 0.40
RECURRENCE_NEAR_MISS_DELTA = 0.10     # sub-threshold sighting: same nearest mode, margin > τ − δ
RECURRENCE_AMBER_DAYS = 2             # mode recurring on ≥2 distinct days → at least AMBER
RECURRENCE_RED_DAYS = 3               # ≥3 distinct days → escalate one level
EVIDENTIAL_ETA = 0.15                 # base learning rate of the weighted-centroid anchor nudge
EVIDENTIAL_DECAY = 0.5                # η_n = η / (1 + decay·n_prior_updates_of_that_anchor)
EVIDENTIAL_MAX_DRIFT_DEG = 20.0       # an anchor never moves > 20° from its PRD definition
ANCHOR_UPDATE_LOG = "logs/anchor_updates.jsonl"
SHADOW_GRID_HOURS = 1.0
SHADOW_BAND_HOURS = 12                # DTW Sakoe–Chiba band: ±12 h of allowed time warp
SHADOW_FLAG = 0.70
SHADOW_LEVEL_SCALE = (STRESS_RED - STRESS_AMBER) / 3   # DTW level gap of ⅓ alert band → level score e⁻¹
SHADOW_MIN_HOURS = 48                 # day 1 is uninformative: measured, a flat chronic asset scores 0.83 vs Morbi at 24 h
SHADOW_SUSTAIN_HOURS = 6              # a shadow must persist, not blip
JERK_MIN_STRUCTURAL = 3               # curvature must rest on ≥3 structural reports in the window
