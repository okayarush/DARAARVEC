from typing import Literal, Optional, TypedDict

AlertLevel = Literal["GREEN", "AMBER", "RED"]
Classification = Literal["Structural Risk", "Routine / Safe"]

class GrievanceRecord(TypedDict):          # PRD 7.1 — exact CSV columns, this order
    token_id: str            # ^[A-Z]{2}-\d{4}-\d{5}$
    timestamp: str           # ISO-8601 with offset, e.g. 2022-10-28T14:20:00+05:30
    asset_id: str            # e.g. MORBI_JHULTO_PUL
    ward_or_location: str
    raw_text: str            # UTF-8, original script, never translated
    declared_department: str

class ClassificationOutput(TypedDict):     # PRD 7.2 — exact keys
    token_id: str
    classification: Classification
    failure_mode: Optional[str]   # "F1".."F5"; None when Routine
    margin_score: float
    cluster_id: Optional[str]     # f"{asset_id}_CLUSTER_{n:02d}"; None when Routine/unclustered
    structural_stress_s_t: float
    alert_level: AlertLevel       # Routine reports are always GREEN; structural ones may be escalated by jerk/recurrence (Phase 6)
    # Phase 6 Advanced Signals:
    jerk: float                   # d²s/dt² of the asset's stress curve at this report (stress/h²)
    confidence_score: float       # k-NN neighbourhood agreement ∈ [0, 1]; 1 = uncontested
    recurrence_count: int         # distinct days this asset's failure mode recurred (0 when Routine)

class EnrichedOutput(ClassificationOutput):  # Phase 6 emits; extra keys only here
    asset_id: str
    timestamp: str
    raw_text: str
    script: str
    drift_velocity: float
    active_failure_modes: list[str]

class LabeledRecord(GrievanceRecord):       # Phase 4 → Phase 5 (validation_labeled.csv columns, after the 6 above)
    gold_label: Classification
    gold_failure_mode: str        # "F1".."F5" or "N0"
    language: str                 # gu, hi, mr, bn, ta, te, kn, ml, pa, or, ur, en, hinglish, ...
    tier: Literal["clear_failure", "clear_noise", "adversarial_near_miss", "emotional_nonstructural"]
    duplicate_group: str          # same physical observation across languages share an id; "" if unique
    split: Literal["calib", "test"]
