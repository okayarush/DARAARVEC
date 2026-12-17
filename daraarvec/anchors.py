"""Offline anchor indexing (PRD §5.1). CLI: python -m daraarvec.anchors build [--force]"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

import numpy as np

from daraarvec.config import ANCHOR_IDS, ANCHORS_META_PATH, ANCHORS_PATH, EMBED_DIM

# PRD §5.1 canonical descriptions, verbatim.
ANCHOR_TEXTS: dict[str, str] = {
    "F1": "Main suspension cable rust, frayed steel wires, oxidation, snapping strands, unreplaced load-bearing cables.",
    "F2": "Improper welding of old and new suspenders, loose bolts, creaking metal joints, sheared rivets.",
    "F3": "Heavy metal or aluminium deck sheets replacing light timber, sagging span, unverified structural load.",
    "F4": "Severe overcrowding beyond capacity, violent swaying, rhythmic oscillation, uncontrolled pedestrian load.",
    "F5": "Eroding riverbank soil, exposed bridge pillar base, concrete spalling, widening foundation cracks.",
    "N0": "Peeling paint, dirty walkway, ticket queue, broken streetlights, parking issues, garbage near entrance.",
}
ANCHOR_CATEGORIES: dict[str, tuple[str, str]] = {
    "F1": ("Cable Corrosion & Fracture", "Failure"),
    "F2": ("Joint & Suspender Fatigue", "Failure"),
    "F3": ("Excessive Dead Load", "Failure"),
    "F4": ("Overloading & Resonance", "Failure"),
    "F5": ("Foundation & Pier Scour", "Failure"),
    "N0": ("Routine / Cosmetic Noise", "Hard Negative"),
}


def anchor_phrases(desc: str) -> list[str]:
    return [p.strip().rstrip(".").strip() for p in desc.split(",") if p.strip().rstrip(".").strip()]


def _unit(v: np.ndarray) -> np.ndarray:
    return (v / np.linalg.norm(v, axis=-1, keepdims=True)).astype(np.float32)


def load_anchor_matrix(path: str = ANCHORS_PATH) -> np.ndarray:
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} not built — run `python -m daraarvec.anchors build`")
    m = np.load(path).astype(np.float32)
    if m.shape != (len(ANCHOR_IDS), EMBED_DIM):
        raise ValueError(f"{path}: expected shape {(len(ANCHOR_IDS), EMBED_DIM)}, got {m.shape}")
    return m


def build_anchors(force: bool = False) -> np.ndarray:
    if not force and os.path.exists(ANCHORS_PATH) and os.path.exists(ANCHORS_META_PATH):
        return load_anchor_matrix()
    from daraarvec.embed import embed_texts, model_info

    rows, meta_anchors = [], []
    for aid in ANCHOR_IDS:
        desc = ANCHOR_TEXTS[aid]
        phrases = anchor_phrases(desc)
        vecs = embed_texts([desc] + phrases)
        rows.append(_unit(vecs.mean(axis=0)))
        cat, typ = ANCHOR_CATEGORIES[aid]
        meta_anchors.append({"id": aid, "category": cat, "type": typ, "description": desc, "phrases": phrases})
    mat = np.stack(rows).astype(np.float32)

    os.makedirs(os.path.dirname(ANCHORS_PATH) or ".", exist_ok=True)
    np.save(ANCHORS_PATH, mat)
    info = model_info()
    meta = {"model_id": info["model_id"], "native_dim": info["native_dim"], "embed_dim": info["embed_dim"],
            "pooling": info["pooling"], "built_at": datetime.now(timezone.utc).isoformat(),
            "anchors": meta_anchors,
            "anchor_cosine_matrix": np.round(mat @ mat.T, 6).tolist()}
    with open(ANCHORS_META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return mat


def _print_matrix(m: np.ndarray) -> None:
    c = m @ m.T
    print("      " + "".join(f"{a:>8}" for a in ANCHOR_IDS))
    for a, row in zip(ANCHOR_IDS, c):
        print(f"{a:>6}" + "".join(f"{x:8.4f}" for x in row))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m daraarvec.anchors")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "build":
        from daraarvec.embed import get_call_stats
        m = build_anchors(force=args.force)
        print(f"anchors {m.shape} -> {ANCHORS_PATH}; param2 call stats: {get_call_stats()}")
        _print_matrix(m)


if __name__ == "__main__":
    main()
