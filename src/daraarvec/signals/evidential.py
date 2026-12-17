"""Evidential Drift — engineer feedback nudges a failure-mode anchor by weighted-centroid averaging.

    confirm:  a' = unit((1 − η)·a + η·x)        (toward the confirmed report)
    reject:   a' = unit((1 + η)·a − η·x)        (away from the rejected report)
    η_n = η / (1 + decay · n), n = prior updates of that anchor   (later feedback moves it less)

No gradients, no training: one vector average per review. Guard rail: an anchor is never allowed more
than EVIDENTIAL_MAX_DRIFT_DEG from its original (PRD §5.1) direction, so a run of bad or malicious
reviews cannot redefine a failure mode. Every update is logged (jsonl summary + npz before/after/delta).

Single action: review_alert(...) — also served over HTTP by `python -m daraarvec.signals.evidential serve`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

import numpy as np

from daraarvec.config import (ANCHOR_IDS, ANCHOR_UPDATE_LOG, EVIDENTIAL_DECAY, EVIDENTIAL_ETA,
                              EVIDENTIAL_MAX_DRIFT_DEG, FAILURE_IDS)

VERDICTS = ("confirm", "reject")


def _unit(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    if n == 0:
        raise ValueError("zero vector")
    return v / n


def _angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.degrees(np.arccos(np.clip(_unit(a) @ _unit(b), -1.0, 1.0))))


def nudge(anchor: np.ndarray, x: np.ndarray, verdict: str, eta: float) -> np.ndarray:
    """Pure update rule (unit vectors in, unit vector out)."""
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}")
    if not 0 < eta < 1:
        raise ValueError("eta must be in (0, 1)")
    a, x = _unit(anchor), _unit(x)
    return _unit((1 - eta) * a + eta * x) if verdict == "confirm" else _unit((1 + eta) * a - eta * x)


def clamp_drift(new: np.ndarray, original: np.ndarray, max_deg: float = EVIDENTIAL_MAX_DRIFT_DEG) -> tuple[np.ndarray, bool]:
    """Project back onto the cone of half-angle max_deg around the original anchor if it strayed outside."""
    o, v = _unit(original), _unit(new)
    if _angle_deg(o, v) <= max_deg:
        return v, False
    perp = v - (v @ o) * o
    if np.linalg.norm(perp) < 1e-12:
        return o, True
    t = np.radians(max_deg)
    return _unit(np.cos(t) * o + np.sin(t) * _unit(perp)), True


@dataclass(frozen=True)
class AnchorUpdate:
    seq: int
    ts: str
    token_id: str
    failure_mode: str
    verdict: str
    eta: float
    anchor_shift_deg: float          # angle between before and after
    drift_from_original_deg: float   # cumulative drift after this update
    clamped: bool
    delta_l2: float
    report_cos_before: float         # cos(report, anchor) before / after
    report_cos_after: float
    vectors_file: str                # npz with before, after, delta, report


class AnchorStore:
    """Mutable anchor matrix (rows in ANCHOR_IDS order) persisted to `path`.

    The first update snapshots the pristine matrix to <path>.orig.npy; drift is always measured against it,
    and reset() restores it. Assumption: the evaluation harness keeps reading the pristine anchor file, so
    demos should point the store at a working copy (see AnchorStore.working_copy) — the production
    endpoint points it at the live anchor file.
    """

    def __init__(self, path: str, log_path: str = ANCHOR_UPDATE_LOG):
        self.path, self.log_path = path, log_path
        self.orig_path = path[:-4] + ".orig.npy" if path.endswith(".npy") else path + ".orig.npy"
        self.vec_dir = os.path.splitext(log_path)[0]
        self.matrix = np.load(path).astype(np.float64)
        if self.matrix.shape[0] != len(ANCHOR_IDS):
            raise ValueError(f"{path}: expected {len(ANCHOR_IDS)} anchor rows, got {self.matrix.shape}")
        self.original = (np.load(self.orig_path).astype(np.float64) if os.path.exists(self.orig_path)
                         else self.matrix.copy())
        self.n_updates = {a: 0 for a in ANCHOR_IDS}
        self._seq = 0
        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as fh:
                for line in fh:
                    rec = json.loads(line)
                    if rec.get("anchor_path") == self.path:
                        self.n_updates[rec["failure_mode"]] += 1
                    self._seq = max(self._seq, int(rec["seq"]))

    @classmethod
    def working_copy(cls, source: str, dest: str, log_path: str) -> "AnchorStore":
        """Fresh copy of `source` at `dest`, with its own (truncated) update log."""
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        shutil.copyfile(source, dest)
        for p in (dest[:-4] + ".orig.npy", log_path):
            if os.path.exists(p):
                os.remove(p)
        vec_dir = os.path.splitext(log_path)[0]
        if os.path.isdir(vec_dir):
            shutil.rmtree(vec_dir)
        return cls(dest, log_path)

    def row(self, mode: str) -> np.ndarray:
        return self.matrix[ANCHOR_IDS.index(mode)]

    def update(self, failure_mode: str, x: np.ndarray, verdict: str, token_id: str = "",
               eta: float | None = None) -> AnchorUpdate:
        if failure_mode not in FAILURE_IDS:
            # Assumption: engineers review structural alerts only; N0 is a fixed hard negative.
            raise ValueError(f"failure_mode must be one of {FAILURE_IDS}")
        i = ANCHOR_IDS.index(failure_mode)
        base = EVIDENTIAL_ETA if eta is None else eta
        eff = base / (1.0 + EVIDENTIAL_DECAY * self.n_updates[failure_mode])
        before = self.matrix[i].copy()
        after, clamped = clamp_drift(nudge(before, x, verdict, eff), self.original[i])
        if not os.path.exists(self.orig_path):
            np.save(self.orig_path, self.original.astype(np.float32))
        self.matrix[i] = after
        np.save(self.path, self.matrix.astype(np.float32))
        self.n_updates[failure_mode] += 1
        self._seq += 1
        os.makedirs(self.vec_dir, exist_ok=True)
        vf = os.path.join(self.vec_dir, f"{self._seq:05d}.npz")
        np.savez(vf, before=before.astype(np.float32), after=after.astype(np.float32),
                 delta=(after - before).astype(np.float32), report=_unit(x).astype(np.float32))
        xu = _unit(x)
        upd = AnchorUpdate(
            seq=self._seq, ts=datetime.now(timezone.utc).isoformat(timespec="seconds"), token_id=token_id,
            failure_mode=failure_mode, verdict=verdict, eta=round(eff, 6),
            anchor_shift_deg=round(_angle_deg(before, after), 4),
            drift_from_original_deg=round(_angle_deg(self.original[i], after), 4), clamped=clamped,
            delta_l2=round(float(np.linalg.norm(after - before)), 6),
            report_cos_before=round(float(xu @ _unit(before)), 6), report_cos_after=round(float(xu @ after), 6),
            vectors_file=vf)
        os.makedirs(os.path.dirname(self.log_path) or ".", exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({**asdict(upd), "anchor_path": self.path}, ensure_ascii=False) + "\n")
        return upd

    def reset(self) -> None:
        if os.path.exists(self.orig_path):
            shutil.copyfile(self.orig_path, self.path)
            self.matrix = np.load(self.path).astype(np.float64)


def review_alert(token_id: str, raw_text: str, failure_mode: str, verdict: str,
                 store: AnchorStore | None = None, space=None) -> dict:
    """THE single action: an engineer confirms/rejects one alert → anchor moves → re-scored margin returned."""
    from daraarvec.scoring import anchors_from_matrix, margin_scores
    from daraarvec.signals.space import load_active_space
    space = space or load_active_space()
    store = store or AnchorStore(space.anchor_path)
    x = space.embed([raw_text])
    before = float(margin_scores(x, anchors_from_matrix(store.matrix.astype(np.float32), bank=space.anchors.bank), space.lam).margin[0])
    upd = store.update(failure_mode, x[0], verdict, token_id)
    after = float(margin_scores(x, anchors_from_matrix(store.matrix.astype(np.float32), bank=space.anchors.bank), space.lam).margin[0])
    return {**asdict(upd), "margin_before": round(before, 6), "margin_after": round(after, 6)}


# ------------------------------------------------------------------------------------------------ demo loop
def demo_loop(out_dir: str = "../evaluation/outputs/phase6", eta: float | None = None) -> dict:
    """flag → confirm → anchor moves → re-score a similar HELD-OUT report → margin rises; plus a reject case.

    Uses the validation test split. Demo selection reads gold labels (to pick an illustrative pair: a
    missed report and its most similar *different* flagged report of the same gold mode) — selection only;
    the update itself sees just the confirmed report's vector. Collateral effect on the whole test split
    is reported so the gain is not shown in isolation.
    """
    import pandas as pd
    from daraarvec.config import CLASS_STRUCTURAL
    from daraarvec.scoring import anchors_from_matrix, classify, margin_scores
    from daraarvec.signals.space import load_active_space

    sp = load_active_space()
    store = AnchorStore.working_copy(sp.anchor_path, os.path.join(out_dir, "anchors_live.npy"),
                                     os.path.join(out_dir, "anchor_updates.jsonl"))
    df = pd.read_csv("data/validation_labeled.csv", dtype=str, keep_default_na=False)
    df = df[df["split"] == "test"].reset_index(drop=True)
    X = sp.embed(df["raw_text"].tolist())
    gold_struct = (df["gold_label"] == CLASS_STRUCTURAL).values

    def score(M):
        A = anchors_from_matrix(M.astype(np.float32), bank=sp.anchors.bank)
        res = classify(X, A, sp.lam, sp.tau)
        pred = np.array([r.classification == CLASS_STRUCTURAL for r in res])
        tp = int((pred & gold_struct).sum())
        return margin_scores(X, A, sp.lam).margin, {
            "precision": tp / max(1, int(pred.sum())), "recall": tp / max(1, int(gold_struct.sum())),
            "tp": tp, "fp": int((pred & ~gold_struct).sum()), "fn": int((~pred & gold_struct).sum())}

    m0, metrics0 = score(store.matrix)
    S = X @ X.T
    steps = []

    # --- confirm: held-out target = a missed structural report; confirmed = most similar flagged same-mode report
    gm = df["gold_failure_mode"].values
    flagged = m0 > sp.tau
    cand = []
    for t in np.flatnonzero(gold_struct & ~flagged):
        peers = [j for j in np.flatnonzero(flagged & gold_struct & (gm == gm[t])) if j != t]
        if peers:
            j = max(peers, key=lambda j: S[t, j])
            cand.append((S[t, j], t, j))
    if cand:
        _, t, j = max(cand)
        before_t = float(m0[t])
        upd = store.update(gm[j], X[j], "confirm", df["token_id"][j], eta)
        m1, metrics1 = score(store.matrix)
        steps.append({"action": "confirm", "update": asdict(upd),
                      "reviewed": {"token_id": df["token_id"][j], "raw_text": df["raw_text"][j],
                                   "language": df["language"][j], "margin_before": round(float(m0[j]), 4),
                                   "margin_after": round(float(m1[j]), 4)},
                      "held_out": {"token_id": df["token_id"][t], "raw_text": df["raw_text"][t],
                                   "language": df["language"][t], "gold_failure_mode": gm[t],
                                   "cos_to_reviewed": round(float(S[t, j]), 4),
                                   "margin_before": round(before_t, 4), "margin_after": round(float(m1[t]), 4),
                                   "tau": sp.tau, "crossed_threshold": bool(before_t <= sp.tau < m1[t])},
                      "test_split_before": metrics0, "test_split_after": metrics1})
        m0, metrics0 = m1, metrics1

    # --- reject: a false alarm (gold routine, flagged) → anchor moves away → most similar other routine report drops
    flagged = m0 > sp.tau
    res = classify(X, anchors_from_matrix(store.matrix.astype(np.float32), bank=sp.anchors.bank), sp.lam, sp.tau)
    fps = np.flatnonzero(flagged & ~gold_struct)
    if fps.size:
        j = int(fps[np.argmax(m0[fps])])
        others = [t for t in np.flatnonzero(~gold_struct) if t != j]
        t = max(others, key=lambda t: S[j, t])
        before_t = float(m0[t])
        upd = store.update(res[j].failure_mode, X[j], "reject", df["token_id"][j], eta)
        m2, metrics2 = score(store.matrix)
        steps.append({"action": "reject", "update": asdict(upd),
                      "reviewed": {"token_id": df["token_id"][j], "raw_text": df["raw_text"][j],
                                   "language": df["language"][j], "margin_before": round(float(m0[j]), 4),
                                   "margin_after": round(float(m2[j]), 4)},
                      "held_out": {"token_id": df["token_id"][t], "raw_text": df["raw_text"][t],
                                   "language": df["language"][t], "gold_failure_mode": gm[t],
                                   "cos_to_reviewed": round(float(S[j, t]), 4),
                                   "margin_before": round(before_t, 4), "margin_after": round(float(m2[t]), 4),
                                   "tau": sp.tau},
                      "test_split_before": metrics0, "test_split_after": metrics2})
    return {"space": sp.space, "anchor_file": store.path, "update_log": store.log_path,
            "eta": EVIDENTIAL_ETA if eta is None else eta, "decay": EVIDENTIAL_DECAY,
            "max_drift_deg": EVIDENTIAL_MAX_DRIFT_DEG, "steps": steps}


# ------------------------------------------------------------------------------------------------ HTTP endpoint
def serve(port: int = 8765, anchor_path: str | None = None) -> None:
    """POST /review {"token_id","raw_text","failure_mode","verdict"} → update record + margins (stdlib only)."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from daraarvec.signals.space import load_active_space
    space = load_active_space(anchor_path=anchor_path)
    store = AnchorStore(anchor_path or space.anchor_path)

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/review":
                self.send_error(404)
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                out = review_alert(body["token_id"], body["raw_text"], body["failure_mode"], body["verdict"],
                                   store=store, space=space)
                code = 200
            except (KeyError, ValueError) as e:
                out, code = {"error": str(e)}, 400
            data = json.dumps(out, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    print(f"Evidential Drift endpoint on http://127.0.0.1:{port}/review  (anchors: {store.path})")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Evidential Drift")
    ap.add_argument("cmd", choices=["serve", "demo"])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--anchors", default=None, help="anchor file to update (default: active anchors)")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        serve(a.port, a.anchors)
    else:
        print(json.dumps(demo_loop(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
