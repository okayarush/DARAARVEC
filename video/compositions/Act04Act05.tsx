import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Chip, Grain, ScreenCam, StepLabel, ramp, easeIO } from "./components/kit";
import DATA from "../assets/film_data.json";
import TL from "../assets/timeline.json";
import EDL from "../assets/edl.json";

/* ACT 04 — REAL PRODUCT. Every pixel of the UI is an unaltered screencast frame of the running app (EDL in assets/edl.json).
   Labels name what the software is actually doing at that moment, with the live numbers from that run. */

const L = DATA.lab;
const STEPS: Record<string, { n: string; title: string; detail: string }> = {
  lab_type: { n: "01", title: "A citizen report, in Gujarati", detail: `script: ${L.script.toLowerCase()} · identified by unicode ranges, not a model` },
  lab_map: { n: "02", title: "BharatGen Param 2 Embedding", detail: "one live call · meaning → vector · placed on the meaning map" },
  lab_margin: { n: "03", title: "Contrastive margin scoring", detail: `M = ${L.margin.toFixed(3)} > τ ${L.tau.toFixed(2)} → structural risk · ${L.mode} cable corrosion` },
  lab_neigh: { n: "04", title: "Same meaning, other languages", detail: "nearest reports: punjabi · gujarati · hindi · telugu" },
  genealogy: { n: "05", title: "Incident genealogy", detail: "reports join into incidents · same asset + same mechanism only" },
  fingerprint: { n: "06", title: "Failure fingerprint & drift", detail: "five mechanisms · warning pressure over time" },
  inspection: { n: "07", title: "Evidence-backed inspection brief", detail: "every checklist item cites its ticket ids" },
};
const frames = Object.fromEntries(EDL.clips.map((c) => [c.id, c.frames])) as Record<string, number>;

export const Act04Product: React.FC = () => {
  const f = useCurrentFrame();
  const a0 = TL.acts.product[0];
  return (
    <AbsoluteFill style={{ background: C.void }}>
      {TL.product.map(([id, start], i) => {
        const from = (start as number) - a0;
        const next = i + 1 < TL.product.length ? (TL.product[i + 1][1] as number) - a0 : TL.acts.product[1] - a0;
        const dur = next - from;
        return (
          <Sequence key={id as string} from={from} durationInFrames={dur}>
            <ScreenCam id={id as string} dur={dur} />
            <StepLabel {...STEPS[id as string]} dur={dur} />
          </Sequence>
        );
      })}
      {/* persistent honesty ledger */}
      <div style={{ position: "absolute", top: 40, right: 48, display: "flex", gap: 10, opacity: ramp(f, 4, 16) }}>
        <Chip k="REAL APP FOOTAGE" size={14} /><Chip k="SYNTHETIC" size={14} />
      </div>
      {/* the live-call beat: a ring on the top-bar Param 2 counter during the embedding step */}
      <Sequence from={TL.product[1][1] as number - a0} durationInFrames={frames.lab_map}>
        <CallFlash />
      </Sequence>
    </AbsoluteFill>
  );
};

const CallFlash: React.FC = () => {
  const f = useCurrentFrame();
  const k = ramp(f, 0, 10) * (1 - ramp(f, 26, 34));
  return (
    <div style={{ position: "absolute", left: 640, top: 380, opacity: k, transform: `translateY(${(1 - k) * 10}px)` }}>
      <div style={{ font: `400 64px ${F.display}`, color: C.text, background: C.void, padding: "10px 22px", border: `2px solid ${C.alert}` }}>
        PARAM 2 · <span style={{ color: C.alert }}>+1 CALL</span>
      </div>
    </div>
  );
};

/* ACT 05 — BUILT TO BE MEASURED. All numbers from assets/film_data.json ← GET /api/eval (calibrated v3 threshold, held-out test split). */
const E = DATA.eval;

const Counter: React.FC<{ f: number; at: number; label: string; value: number; digits: number; note: string }> = ({ f, at, label, value, digits, note }) => {
  const k = ramp(f, at, at + 24, 0, 1, easeIO);
  return (
    <div style={{ opacity: ramp(f, at, at + 8), transform: `translateY(${(1 - ramp(f, at, at + 14)) * 20}px)` }}>
      <div style={{ font: `500 18px ${F.mono}`, letterSpacing: "0.22em", color: C.mute }}>{label}</div>
      <div style={{ font: `400 132px ${F.display}`, color: label === "RECALL" ? C.alert : C.ink, lineHeight: 0.95, fontVariantNumeric: "tabular-nums" }}>{(value * k).toFixed(digits)}</div>
      <div style={{ font: `400 16px ${F.mono}`, letterSpacing: "0.1em", color: C.mute, marginTop: 8 }}>{note}</div>
    </div>
  );
};

const Matrix: React.FC<{ f: number; at: number }> = ({ f, at }) => {
  const cells = [
    { v: E.tp, l: "TRUE ALERT", bg: C.alert, fg: C.void }, { v: E.fn, l: "MISSED", bg: C.void, fg: C.text },
    { v: E.fp, l: "FALSE ALARM", bg: C.concrete2, fg: C.ink }, { v: E.tn, l: "CORRECTLY QUIET", bg: "transparent", fg: C.ink },
  ];
  const S = 138;
  return (
    <div style={{ position: "absolute", right: 40, top: 318 }}>
      <div style={{ font: `500 15px ${F.mono}`, letterSpacing: "0.18em", color: C.mute, marginBottom: 12, opacity: ramp(f, at, at + 10) }}>CONFUSION MATRIX · TEST SPLIT · n = {E.n_test}</div>
      <div style={{ display: "grid", gridTemplateColumns: `84px ${S}px ${S}px`, gridTemplateRows: `40px ${S}px ${S}px`, gap: 6 }}>
        <div /><div style={hdr(f, at)}>FLAGGED</div><div style={hdr(f, at)}>NOT FLAGGED</div>
        <div style={{ ...hdr(f, at), alignSelf: "center" }}>REALLY<br />STRUCTURAL</div>
        {[0, 1].map((i) => <Cell key={i} c={cells[i]} f={f} at={at + 6 + i * 6} S={S} />)}
        <div style={{ ...hdr(f, at), alignSelf: "center" }}>REALLY<br />ROUTINE</div>
        {[2, 3].map((i) => <Cell key={i} c={cells[i]} f={f} at={at + 18 + (i - 2) * 6} S={S} />)}
      </div>
    </div>
  );
};
const hdr = (f: number, at: number): React.CSSProperties => ({ font: `500 13px ${F.mono}`, letterSpacing: "0.12em", color: C.mute, opacity: ramp(f, at, at + 10), alignSelf: "end" });
const Cell: React.FC<{ c: any; f: number; at: number; S: number }> = ({ c, f, at, S }) => {
  const k = ramp(f, at, at + 14);
  return (
    <div style={{ width: S, height: S, background: c.bg, border: `2px solid ${C.ink}`, display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 12, opacity: k, transform: `scale(${0.92 + 0.08 * k})` }}>
      <div style={{ font: `400 76px ${F.display}`, color: c.fg, lineHeight: 1 }}>{Math.round(c.v * ramp(f, at, at + 20))}</div>
      <div style={{ font: `500 12px ${F.mono}`, letterSpacing: "0.1em", color: c.fg }}>{c.l}</div>
    </div>
  );
};

const Langs: React.FC<{ f: number; at: number }> = ({ f, at }) => {
  const big = E.by_language.filter((r) => (r[1] as number) >= 15);
  const small = E.by_language.length - big.length;
  return (
    <div style={{ position: "absolute", left: 120, top: 760, width: 1020 }}>
      <div style={{ font: `500 15px ${F.mono}`, letterSpacing: "0.18em", color: C.mute, marginBottom: 14, opacity: ramp(f, at, at + 10) }}>ACCURACY BY LANGUAGE · TEST SPLIT</div>
      {big.map((r, i) => {
        const k = ramp(f, at + 4 + i * 5, at + 28 + i * 5, 0, 1, easeIO);
        return (
          <div key={r[0] as string} style={{ display: "grid", gridTemplateColumns: "150px 1fr 90px 80px", alignItems: "center", gap: 16, height: 34, opacity: ramp(f, at + i * 5, at + 10 + i * 5) }}>
            <span style={{ font: `500 18px ${F.mono}`, color: C.ink, letterSpacing: "0.06em" }}>{(r[0] as string).toUpperCase()}</span>
            <div style={{ height: 14, background: C.concrete2 }}><div style={{ height: 14, width: `${(r[2] as number) * 100 * k}%`, background: C.ink }} /></div>
            <span style={{ font: `700 20px ${F.mono}`, color: C.ink, textAlign: "right" }}>{((r[2] as number) * k).toFixed(2)}</span>
            <span style={{ font: `400 15px ${F.mono}`, color: C.mute }}>n={r[1]}</span>
          </div>
        );
      })}
      <div style={{ font: `400 15px ${F.mono}`, color: C.mute, marginTop: 8, letterSpacing: "0.06em", opacity: ramp(f, at + 30, at + 40) }}>+ {small} MORE LANGUAGES WITH n ≤ 3 · SHOWN IN THE APP, TOO FEW TO SCORE HERE</div>
    </div>
  );
};

export const Act05Proof: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.proof[0];
  const P = TL.proof;
  const insertSeq = <Sequence from={P.insert - TL.acts.proof[0]} durationInFrames={TL.acts.proof[1] - P.insert}><ScreenCam id="eval" dur={TL.acts.proof[1] - P.insert} /></Sequence>;
  if (f >= P.insert) {
    return (
      <AbsoluteFill>
        {insertSeq}
        <div style={{ position: "absolute", left: 56, bottom: 56, background: C.void, color: C.text, padding: "14px 22px", font: `400 40px ${F.display}`, opacity: ramp(f, P.insert + 4, P.insert + 14) }}>
          THE SAME NUMBERS, LIVE IN THE APP · <span style={{ color: C.alert }}>PRECISION & RECALL</span>
        </div>
        <div style={{ position: "absolute", top: 40, right: 48, display: "flex", gap: 10 }}><Chip k="REAL APP FOOTAGE" size={14} /><Chip k="SYNTHETIC" size={14} /></div>
      </AbsoluteFill>
    );
  }
  const title = ramp(f, P.title, P.title + 18, 0, 1, easeIO);
  return (
    <AbsoluteFill style={{ background: C.concrete }}>
      <div style={{ position: "absolute", left: 120, top: 84, font: `400 118px ${F.display}`, color: C.ink, lineHeight: 1, clipPath: `inset(0 ${(1 - title) * 100}% 0 0)` }}>
        BUILT TO BE <span style={{ background: C.alert, color: C.void, padding: "0 14px" }}>MEASURED.</span>
      </div>
      <div style={{ position: "absolute", left: 124, top: 220, font: `500 17px ${F.mono}`, letterSpacing: "0.16em", color: C.mute, opacity: ramp(f, P.title + 10, P.title + 24) }}>
        HELD-OUT TEST SPLIT · THRESHOLDS CALIBRATED ON A SEPARATE SPLIT · τ {DATA.calibration.tau.toFixed(2)} · λ {DATA.calibration.lambda.toFixed(2)}
      </div>
      <div style={{ position: "absolute", left: 120, top: 330, display: "flex", gap: 44 }}>
        <Counter f={f} at={P.counters[0]} label="PRECISION" value={E.precision} digits={2} note={`${E.fp} FALSE ALARMS / ${E.tp + E.fp} ALERTS`} />
        <Counter f={f} at={P.counters[1]} label="RECALL" value={E.recall} digits={2} note={`${E.fn} MISSED / ${E.tp + E.fn} STRUCTURAL`} />
        <Counter f={f} at={P.counters[2]} label="F1" value={E.f1} digits={2} note="HARMONIC MEAN" />
        <Counter f={f} at={P.counters[3]} label="ACCURACY" value={E.accuracy} digits={3} note={`${E.tp + E.tn} / ${E.n_test} CORRECT`} />
      </div>
      <Matrix f={f} at={P.matrix} />
      <Langs f={f} at={P.langs} />
      {/* ledger: what was measured, on what, with which model */}
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 70, background: C.void, display: "flex", alignItems: "center", gap: 18, padding: "0 120px", opacity: ramp(f, P.title + 20, P.title + 34) }}>
        <Chip k="SYNTHETIC" size={13} />
        <span style={{ font: `500 18px ${F.mono}`, letterSpacing: "0.06em", color: C.text }}>
          HAND-LABELLED SYNTHETIC REPORTS · {E.n_test} TEST / {E.n_calib} CALIBRATION · SOLE MODEL: BHARATGEN PARAM2-EMBEDDING-1.4B · {DATA.llm_calls} LLMS
        </span>
      </div>
      <Grain opacity={0.14} blend="multiply" />
    </AbsoluteFill>
  );
};
