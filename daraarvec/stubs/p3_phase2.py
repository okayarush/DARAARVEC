# STUB — replace with daraarvec.scoring (Phase 2)
"""Phase 3 fakes for Phase 2: every row is Structural Risk / F1. Demo + integration only."""
from dataclasses import dataclass
from typing import Optional

import numpy as np

from daraarvec.config import CLASS_STRUCTURAL, LAMBDA_DEFAULT, TAU_MARGIN_DEFAULT


# STUB — replace with daraarvec.scoring.ClassResult (Phase 2)
@dataclass(frozen=True)
class ClassResult:
    classification: str
    failure_mode: Optional[str]
    margin_score: float
    nearest_failure_mode: str


# STUB — replace with daraarvec.scoring.load_anchors (Phase 2)
def load_anchors(path: str = "") -> None:
    return None


# STUB — replace with daraarvec.scoring.classify (Phase 2)
def classify(X: np.ndarray, anchors=None, lam: float = LAMBDA_DEFAULT,
             tau: float = TAU_MARGIN_DEFAULT) -> list:
    return [ClassResult(CLASS_STRUCTURAL, "F1", 1.0, "F1") for _ in range(len(X))]
