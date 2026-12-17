"""Language-Neutral Lens — a fitted, label-free linear correction of Param2 embedding space.

Why: raw Param2 vectors share a large common component (anisotropy) plus a per-script offset.
Every anchor sits at cos 0.73–0.92 to every other, same-asset reports sit at ~0.70 whether or not
they describe the same thing, and English anchors carry an "English-ness" direction that vernacular
reports lack. The lens removes both:

    z = unit(x − μ_k),   μ_k = w·mean(script k) + (1 − w)·mean(all),   w = n_k / (n_k + shrink)

where k is the deterministic Unicode script key of the text (Latin split into English / Hinglish).
μ is fitted on an UNLABELED background corpus (no gold labels are read). Anchors are rebuilt in lens
space from their own phrase embeddings. Pure numpy; never calls the model except through
embed_texts when building the default lens.

CLI: python -m daraarvec.lens fit [--force]
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass

import numpy as np

from daraarvec.config import (ANCHOR_IDS, EMBED_DIM, LENS_ANCHORS_PATH, LENS_PATH, LENS_SHRINK)
from daraarvec.script_tag import latin_variant, tag_script

BACKGROUND_SOURCES = {
    "validation_calib": "data/validation_labeled.csv",      # raw_text of split == "calib" only
    "export": "data/aaple_sarkar_morbi_export.csv",         # unlabeled portal export
}


def script_key(text: str) -> str:
    s = tag_script(text)
    return f"Latin/{latin_variant(text)}" if s == "Latin" else s


def _unit(M: np.ndarray) -> np.ndarray:
    M = np.asarray(M, dtype=np.float64)
    n = np.linalg.norm(M, axis=-1, keepdims=True)
    if np.any(n == 0):
        raise ValueError("zero vector after lens transform")
    return (M / n).astype(np.float32)


@dataclass(frozen=True)
class Lens:
    mu: np.ndarray                      # (D,) global mean
    script_means: dict[str, np.ndarray] # key -> (D,)
    script_counts: dict[str, int]
    shrink: float = LENS_SHRINK

    def offset(self, text: str) -> np.ndarray:
        k = script_key(text)
        n = self.script_counts.get(k, 0)
        if n == 0:
            return self.mu
        w = n / (n + self.shrink)
        return w * self.script_means[k] + (1.0 - w) * self.mu

    def transform(self, X: np.ndarray, texts: list[str]) -> np.ndarray:
        """(n, D) unit rows in lens space; texts give each row's script."""
        X = np.asarray(X, dtype=np.float64)
        texts = list(texts)
        if X.ndim != 2 or X.shape[0] != len(texts):
            raise ValueError(f"X {X.shape} and {len(texts)} texts disagree")
        if X.shape[0] == 0:
            return np.zeros((0, X.shape[1] if X.ndim == 2 else EMBED_DIM), dtype=np.float32)
        return _unit(X - np.stack([self.offset(t) for t in texts]))

    def save(self, path: str = LENS_PATH) -> None:
        keys = sorted(self.script_means)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        np.savez(path, mu=self.mu.astype(np.float32),
                 means=np.stack([self.script_means[k] for k in keys]).astype(np.float32),
                 keys=np.array(keys), counts=np.array([self.script_counts[k] for k in keys]),
                 shrink=np.array(self.shrink))


def fit_lens(X: np.ndarray, texts: list[str], shrink: float = LENS_SHRINK) -> Lens:
    """Fit on an unlabeled background corpus (rows of raw unit embeddings + their texts)."""
    X = np.asarray(X, dtype=np.float64)
    texts = list(texts)
    if X.ndim != 2 or X.shape[0] != len(texts) or X.shape[0] < 2:
        raise ValueError("fit_lens needs ≥2 rows with matching texts")
    keys = np.array([script_key(t) for t in texts], dtype=object)
    means = {str(k): X[keys == k].mean(axis=0) for k in sorted(set(keys))}
    counts = {k: int((keys == k).sum()) for k in means}
    return Lens(mu=X.mean(axis=0), script_means=means, script_counts=counts, shrink=float(shrink))


def load_lens(path: str = LENS_PATH) -> Lens:
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} not built — run `python -m daraarvec.lens fit`")
    z = np.load(path, allow_pickle=False)
    keys = [str(k) for k in z["keys"]]
    return Lens(mu=z["mu"].astype(np.float64),
                script_means={k: z["means"][i].astype(np.float64) for i, k in enumerate(keys)},
                script_counts={k: int(z["counts"][i]) for i, k in enumerate(keys)},
                shrink=float(z["shrink"]))


def lens_anchor_matrix(lens: Lens, phrase_vectors: dict[str, np.ndarray],
                       phrase_texts: dict[str, list[str]]) -> np.ndarray:
    """(6, D) anchors in lens space: unit(mean(lens(phrases)))."""
    return _unit(np.stack([lens.transform(phrase_vectors[a], phrase_texts[a]).mean(axis=0)
                           for a in ANCHOR_IDS]))


def load_lens_anchor_matrix(path: str = LENS_ANCHORS_PATH) -> np.ndarray:
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} not built — run `python -m daraarvec.lens fit`")
    m = np.load(path).astype(np.float32)
    if m.shape != (len(ANCHOR_IDS), EMBED_DIM):
        raise ValueError(f"{path}: expected {(len(ANCHOR_IDS), EMBED_DIM)}, got {m.shape}")
    return m


def _anchor_phrases() -> tuple[dict[str, list[str]], dict[str, np.ndarray]]:
    from daraarvec.anchors import ANCHOR_TEXTS, anchor_phrases
    from daraarvec.embed import embed_texts
    texts = {a: [ANCHOR_TEXTS[a]] + anchor_phrases(ANCHOR_TEXTS[a]) for a in ANCHOR_IDS}
    return texts, {a: embed_texts(texts[a]) for a in ANCHOR_IDS}


def background_texts() -> list[str]:
    """Unlabeled background corpus: calib-split texts + portal export texts (no label columns read)."""
    import pandas as pd
    out: list[str] = []
    v = pd.read_csv(BACKGROUND_SOURCES["validation_calib"], dtype=str, usecols=["raw_text", "split"])
    out += v.loc[v["split"] == "calib", "raw_text"].tolist()
    e = pd.read_csv(BACKGROUND_SOURCES["export"], dtype=str, usecols=["raw_text"])
    out += e["raw_text"].tolist()
    return out


def build_default_lens(force: bool = False) -> tuple[Lens, np.ndarray]:
    """Fit lens on background corpus + anchor phrases, save lens.npz and anchors_lens.npy."""
    if not force and os.path.exists(LENS_PATH) and os.path.exists(LENS_ANCHORS_PATH):
        return load_lens(), load_lens_anchor_matrix()
    from daraarvec.embed import embed_texts
    ptexts, pvecs = _anchor_phrases()
    bg = background_texts()
    allt = bg + [t for a in ANCHOR_IDS for t in ptexts[a]]
    allX = np.vstack([embed_texts(bg)] + [pvecs[a] for a in ANCHOR_IDS])
    lens = fit_lens(allX, allt)
    lens.save()
    M = lens_anchor_matrix(lens, pvecs, ptexts)
    np.save(LENS_ANCHORS_PATH, M)
    with open(LENS_PATH.replace(".npz", "_meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"background": BACKGROUND_SOURCES, "n_background": len(allt),
                   "labels_used": False, "shrink": lens.shrink, "script_counts": lens.script_counts,
                   "anchor_cosine_matrix": np.round(M @ M.T, 4).tolist()}, fh, indent=2)
    return lens, M


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Fit the Language-Neutral Lens")
    ap.add_argument("cmd", choices=["fit"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    lens, M = build_default_lens(force=a.force)
    raw = np.load("data/anchors.npy")
    off = ~np.eye(len(ANCHOR_IDS), dtype=bool)
    print(f"scripts: {lens.script_counts}")
    print(f"anchor cos (raw)  mean {float((raw @ raw.T)[off].mean()):.3f}  max {float((raw @ raw.T)[off].max()):.3f}")
    print(f"anchor cos (lens) mean {float((M @ M.T)[off].mean()):.3f}  max {float((M @ M.T)[off].max()):.3f}")


if __name__ == "__main__":
    main()
