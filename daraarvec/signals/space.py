"""Active scoring space shared by Phase 6 demos: calibration.json (Phase 5) + lens (v2) or raw anchors."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Callable

import numpy as np

from daraarvec.config import (CALIBRATION_PATH, CLUSTER_COS_THRESHOLD, LAMBDA_DEFAULT, LENS_ANCHORS_PATH,
                              TAU_MARGIN_DEFAULT, THETA_VELOCITY_DEFAULT)
from daraarvec.scoring import Anchors, anchors_from_matrix


@dataclass
class ActiveSpace:
    anchors: Anchors
    anchor_path: str                 # file the anchors were read from (Evidential Drift writes a copy of it)
    space: str                       # "lens" | "raw"
    lam: float
    tau: float
    theta_velocity: float
    cluster_threshold: float
    mode_gated: bool
    embed: Callable[[list[str]], np.ndarray]   # texts -> unit rows in this space


def load_calibration(path: str = CALIBRATION_PATH) -> dict:
    # Assumption: without a Phase 5 run we fall back to config defaults in raw space.
    cal = {"lambda": LAMBDA_DEFAULT, "tau": TAU_MARGIN_DEFAULT, "theta_velocity": THETA_VELOCITY_DEFAULT,
           "cluster_threshold": CLUSTER_COS_THRESHOLD, "space": "raw", "mode_gated_clusters": False}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            cal.update(json.load(fh))
    return cal


def load_active_space(anchor_matrix: np.ndarray | None = None, anchor_path: str | None = None) -> ActiveSpace:
    """anchor_matrix/anchor_path override the stored anchors (used by Evidential Drift's live copy)."""
    from daraarvec.embed import embed_texts
    cal = load_calibration()
    if cal["space"] == "lens":
        from daraarvec.lens import load_lens, load_lens_anchor_matrix
        lens = load_lens()
        path = anchor_path or LENS_ANCHORS_PATH
        M = anchor_matrix if anchor_matrix is not None else (
            np.load(path).astype(np.float32) if anchor_path else load_lens_anchor_matrix())

        def embed(texts):
            texts = list(texts)
            return lens.transform(embed_texts(texts), texts)
    else:
        from daraarvec.anchors import load_anchor_matrix
        from daraarvec.config import ANCHORS_PATH
        path = anchor_path or ANCHORS_PATH
        M = anchor_matrix if anchor_matrix is not None else load_anchor_matrix(path)

        def embed(texts):
            return embed_texts(list(texts))
    from daraarvec.anchor_bank import bank_for_calibration
    return ActiveSpace(anchors=anchors_from_matrix(M, bank=bank_for_calibration(cal)), anchor_path=path, space=cal["space"],
                       lam=float(cal["lambda"]), tau=float(cal["tau"]),
                       theta_velocity=float(cal["theta_velocity"]),
                       cluster_threshold=float(cal["cluster_threshold"]),
                       mode_gated=bool(cal.get("mode_gated_clusters", False)), embed=embed)
