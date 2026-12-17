import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Chip, Grain, Vignette, Wordmark, ramp, easeIO } from "./components/kit";
import DATA from "../assets/film_data.json";
import TL from "../assets/timeline.json";

/* Shared fragment layout (Act02Reported ends on it, Act03 joins it).
   ACT 03 — THE REVEAL: one signal-orange line joins them in arrival order (exactly the order DaraarVec ingests them),
   silence, then the identity. Both acts share one layout so the line lands on the same fragments. */

export const LANG: Record<string, string> = { gu: "GUJARATI", hi: "HINDI", mr: "MARATHI", en: "ENGLISH", hinglish: "HINGLISH", ur: "URDU", pa: "PUNJABI", bn: "BENGALI", ta: "TAMIL" };
export const BOX = [
  { x: 96, y: 96, w: 560 }, { x: 742, y: 168, w: 470 }, { x: 1330, y: 84, w: 500 },
  { x: 150, y: 380, w: 500 }, { x: 760, y: 430, w: 560 }, { x: 1390, y: 360, w: 440 },
  { x: 86, y: 690, w: 520 }, { x: 700, y: 760, w: 520 }, { x: 1300, y: 640, w: 520 }, { x: 1040, y: 900, w: 560 },
];
export const frags = DATA.fragments.slice(0, BOX.length);
export const anchor = (i: number) => ({ x: BOX[i].x + 1, y: BOX[i].y + 74 });
export const fmt = (iso: string) => `${iso.slice(8, 10)} OCT ${iso.slice(11, 16)}`;            // timestamps are already IST (+05:30)
export const N_LANG = new Set(frags.map((x) => x.lang)).size;

export const Fragment: React.FC<{ i: number; f: number; appear: number; joined: number }> = ({ i, f, appear, joined }) => {
  const b = BOX[i], fr = frags[i];
  const a = ramp(f, appear, appear + 10);
  const wipe = ramp(f, appear, appear + 16, 0, 1, easeIO);
  const jitter = Math.sin((f + i * 17) / 11) * 3 * (1 - joined);
  const ink = joined > 0 ? C.text : "#cfc8bf";
  const isRtl = fr.script === "Arabic";
  return (
    <div style={{ position: "absolute", left: b.x + jitter, top: b.y, width: b.w, opacity: a * (joined > 0 ? 1 : 0.82) }}>
      <div style={{ font: `500 16px ${F.mono}`, letterSpacing: "0.14em", color: joined > 0 ? C.alert : C.text3, marginBottom: 10, display: "flex", gap: 14, background: C.void, width: "fit-content", paddingRight: 8 }}>
        <span>{fmt(fr.t)} IST</span><span>·</span><span>{LANG[fr.lang] || fr.script.toUpperCase()}</span>
        {joined > 0 && <span style={{ color: C.modes[fr.mode], opacity: joined }}>· {fr.mode}</span>}
      </div>
      <div style={{ height: 96, overflow: "hidden", background: C.void, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)`, borderLeft: `3px solid ${joined > 0 ? C.alert : C.graphite3}`, paddingLeft: 16, direction: isRtl ? "rtl" : "ltr", textAlign: isRtl ? "right" : "left" }}>
        <div style={{ font: `400 ${fr.script.startsWith("Latin") ? 28 : 31}px ${F.indic}`, lineHeight: 1.5, color: ink }}>{fr.text}</div>
      </div>
    </div>
  );
};

export const Card: React.FC<{ f: number; at: number; until: number; text: string; accent?: boolean }> = ({ f, at, until, text, accent }) => {
  if (f < at || f >= until) return null;
  const k = ramp(f, at, at + 12);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 470, display: "flex", justifyContent: "center" }}>
      <div style={{ background: accent ? C.alert : C.void, padding: "18px 34px", transform: `translateY(${(1 - k) * 24}px)`, opacity: k, border: `1px solid ${C.graphite3}` }}>
        <div style={{ font: `400 104px ${F.display}`, color: accent ? C.void : C.text, lineHeight: 1, letterSpacing: "0.01em", clipPath: `inset(0 ${(1 - ramp(f, at, at + 16, 0, 1, easeIO)) * 100}% 0 0)` }}>{text}</div>
      </div>
    </div>
  );
};

export const Act03Reveal: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.reveal[0];
  const R = TL.reveal;
  const pts = frags.map((_, i) => anchor(i));
  const segLen = pts.slice(1).map((p, i) => Math.hypot(p.x - pts[i].x, p.y - pts[i].y));
  const total = segLen.reduce((a, b) => a + b, 0);
  const prog = ramp(f, R.lineStart, R.lineEnd, 0, 1, easeIO) * total;
  let acc = 0; const reached = pts.map((_, i) => { if (i === 0) return prog > 0 ? 1 : 0; acc += segLen[i - 1]; return prog >= acc ? 1 : 0; });
  const d = "M" + pts.map((p) => `${p.x},${p.y}`).join("L");

  if (f < R.silenceFrom) return (
    <AbsoluteFill style={{ background: C.void }}>
      <svg width="1920" height="1080" style={{ position: "absolute" }}>
        <path d={d} fill="none" stroke={C.alert} strokeWidth="3" strokeDasharray={total} strokeDashoffset={total - prog} strokeLinejoin="round" />
      </svg>
      {frags.map((_, i) => <Fragment key={i} i={i} f={f} appear={-100} joined={reached[i]} />)}
      <svg width="1920" height="1080" style={{ position: "absolute" }}>
        {pts.map((p, i) => reached[i] ? <rect key={i} x={p.x - 8} y={p.y - 8} width="16" height="16" fill={C.alert} /> : null)}
      </svg>
      <AbsoluteFill style={{ background: C.void, opacity: 0.62 * ramp(f, R.finalLine - 4, R.finalLine + 8) }} />
      {f >= R.finalLine && (
        <div style={{ position: "absolute", left: 0, right: 0, top: 380, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
          <div style={{ font: `400 100px ${F.display}`, color: C.text, lineHeight: 1, background: C.void, padding: "10px 28px", clipPath: `inset(0 ${(1 - ramp(f, R.finalLine, R.finalLine + 16, 0, 1, easeIO)) * 100}% 0 0)` }}>THE WARNINGS WERE NEVER SILENT.</div>
          <div style={{ font: `400 100px ${F.display}`, color: C.void, lineHeight: 1, background: C.alert, padding: "10px 28px", clipPath: `inset(0 ${(1 - ramp(f, R.finalLine2, R.finalLine2 + 16, 0, 1, easeIO)) * 100}% 0 0)` }}>THEY WERE JUST NEVER CONNECTED.</div>
        </div>
      )}
      <div style={{ position: "absolute", right: 56, bottom: 44, display: "flex", gap: 12, alignItems: "center" }}>
        <span style={{ font: `400 15px ${F.mono}`, letterSpacing: "0.14em", color: C.text2 }}>JOINED IN ARRIVAL ORDER · {N_LANG} LANGUAGES · 1 BRIDGE</span><Chip k="SYNTHETIC" size={14} />
      </div>
      <Vignette strength={0.5} />
      <Grain opacity={0.1} />
    </AbsoluteFill>
  );
  if (f < R.impact) return <AbsoluteFill style={{ background: C.void }} />;     // 6 frames of silence

  const w = ramp(f, R.impact, R.impact + 34);
  const tag = ramp(f, R.tagline, R.tagline + 18, 0, 1, easeIO);
  return (
    <AbsoluteFill style={{ background: C.concrete, transform: `scale(${1 + 0.035 * ramp(f, R.impact, TL.acts.reveal[1], 0, 1, easeIO)})`, transformOrigin: "20% 50%" }}>
      {/* the signal line persists as a structural rule across the frame */}
      <div style={{ position: "absolute", left: 0, top: 640, height: 6, width: `${100 * ramp(f, R.impact, R.impact + 20, 0, 1, easeIO)}%`, background: C.alert }} />
      <div style={{ position: "absolute", left: 120, top: 330 }}>
        <Wordmark size={210} progress={w} />
      </div>
      <div style={{ position: "absolute", left: 120, top: 700, display: "flex", alignItems: "baseline", gap: 26, opacity: tag }}>
        <span style={{ font: `400 96px ${F.display}`, color: C.ink, lineHeight: 1 }}>THE CRACK IS A</span>
        <span style={{ font: `400 96px ${F.display}`, color: C.void, background: C.alert, padding: "0 16px", lineHeight: 1.05, clipPath: `inset(0 ${(1 - ramp(f, R.tagline + 6, R.tagline + 22, 0, 1, easeIO)) * 100}% 0 0)` }}>SIGNAL.</span>
      </div>
      <div style={{ position: "absolute", left: 124, top: 270, font: `500 20px ${F.mono}`, letterSpacing: "0.22em", color: C.mute, opacity: ramp(f, R.impact + 20, R.impact + 40) }}>
        CROSS-LINGUAL INFRASTRUCTURE INTELLIGENCE
      </div>
      {f >= R.platforms && (
        <div style={{ position: "absolute", left: 124, top: 846 }}>
          <div style={{ font: `400 50px ${F.display}`, color: C.ink, lineHeight: 1.08, clipPath: `inset(0 ${(1 - ramp(f, R.platforms, R.platforms + 16, 0, 1, easeIO)) * 100}% 0 0)` }}>DARAARVEC DOESN'T REPLACE THESE PLATFORMS.</div>
          <div style={{ font: `400 50px ${F.display}`, color: C.alert, lineHeight: 1.08, clipPath: `inset(0 ${(1 - ramp(f, R.platforms + 14, R.platforms + 30, 0, 1, easeIO)) * 100}% 0 0)` }}>IT CONNECTS THE WARNINGS THEY ALREADY HOLD.</div>
          <div style={{ marginTop: 16, font: `500 16px ${F.mono}`, letterSpacing: "0.16em", color: C.mute, opacity: ramp(f, R.platforms + 30, R.platforms + 44) }}>
            A READ-ONLY LAYER ALONGSIDE EXISTING GRIEVANCE PORTALS · NO INTEGRATION OR ENDORSEMENT EXISTS TODAY
          </div>
        </div>
      )}
      <Grain opacity={0.16} blend="multiply" />
    </AbsoluteFill>
  );
};
