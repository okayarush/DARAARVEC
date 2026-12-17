import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Grain, Vignette, ease, easeIO, ramp } from "./components/kit";
import TL from "../assets/timeline.json";

/* ACT 08 — THE ARVA SIGNATURE
   Continues from Act 07's y=590 signal-orange rule and -18deg architectural geometry.
   Reveals DaraarVec as one connected node inside a wider world: ARVA. */

type VecSeg = { x1: number; y1: number; x2: number; y2: number; len: number; t0: number; t1: number; primary?: boolean };

const makeSeg = (x1: number, y1: number, x2: number, y2: number, t0: number, t1: number, primary = false): VecSeg => ({
  x1,
  y1,
  x2,
  y2,
  len: Math.hypot(x2 - x1, y2 - y1),
  t0,
  t1,
  primary,
});

// Deterministic architectural network using orthogonal + 18-deg (tan 18deg ≈ 0.3249) vectors.
// Note: tan(18deg) = 0.32492, cot(72deg) = 0.32492; we use exact dx/dy ratios for crisp linework.
const PRIMARY_SEGS: VecSeg[] = [
  // Surviving y=590 thread reigniting from left across the DaraarVec node
  makeSeg(0, 590, 420, 590, 0, 18, true),
  makeSeg(420, 590, 960, 590, 14, 34, true),
  makeSeg(960, 590, 1520, 590, 28, 48, true),
  makeSeg(1520, 590, 1920, 590, 44, 62, true),
  // 18-deg architectural branches splitting out from the DaraarVec node (420, 590)
  makeSeg(420, 590, 550, 190, 32, 62, true),
  makeSeg(420, 590, 310, 928, 34, 64, true),
  // Branches from central hub (960, 590) & outer hubs
  makeSeg(960, 590, 960, 470, 38, 60, true),
  makeSeg(960, 470, 1340, 470, 52, 76, true),
  makeSeg(960, 470, 620, 470, 52, 76, true),
  makeSeg(1340, 470, 1470, 70, 62, 92, true),
  makeSeg(1340, 470, 1210, 870, 64, 94, true),
  makeSeg(620, 470, 750, 70, 66, 96, true),
  makeSeg(1520, 590, 1650, 190, 54, 86, true),
  // Converging orange vectors toward center (960, 470) before silence
  makeSeg(550, 190, 960, 470, 84, 124, true),
  makeSeg(1470, 70, 960, 470, 88, 126, true),
  makeSeg(1210, 870, 960, 470, 90, 128, true),
  makeSeg(310, 928, 960, 470, 92, 130, true),
];

const SECONDARY_SEGS: VecSeg[] = [
  makeSeg(550, 190, 1650, 190, 46, 82),
  makeSeg(160, 290, 550, 190, 52, 86),
  makeSeg(160, 290, 160, 840, 58, 94),
  makeSeg(160, 840, 1210, 870, 64, 102),
  makeSeg(750, 70, 1470, 70, 68, 104),
  makeSeg(1650, 190, 1780, 780, 70, 108),
  makeSeg(1210, 870, 1780, 780, 74, 112),
  makeSeg(620, 470, 490, 870, 68, 104),
  makeSeg(490, 870, 1210, 870, 76, 114),
];

const NODES: { x: number; y: number; at: number; big?: boolean }[] = [
  { x: 420, y: 590, at: 16, big: true },
  { x: 960, y: 590, at: 32 },
  { x: 1520, y: 590, at: 46 },
  { x: 550, y: 190, at: 58, big: true },
  { x: 960, y: 470, at: 56, big: true },
  { x: 1340, y: 470, at: 72 },
  { x: 620, y: 470, at: 72 },
  { x: 310, y: 928, at: 60 },
  { x: 1650, y: 190, at: 82 },
  { x: 1470, y: 70, at: 88, big: true },
  { x: 1210, y: 870, at: 90, big: true },
  { x: 750, y: 70, at: 92 },
  { x: 160, y: 290, at: 76 },
  { x: 160, y: 840, at: 88 },
  { x: 1780, y: 780, at: 102 },
  { x: 490, y: 870, at: 98 },
];

const GRID_X = [160, 320, 480, 640, 800, 960, 1120, 1280, 1440, 1600, 1760];
const GRID_Y = [135, 270, 405, 540, 675, 810, 945];

const DraftingGrid: React.FC<{ opacity: number }> = ({ opacity }) => (
  <svg width="1920" height="1080" style={{ position: "absolute", opacity }}>
    {GRID_X.map((x) => (
      <line key={`gx${x}`} x1={x} y1={0} x2={x} y2={1080} stroke={C.graphite3} strokeWidth="1" />
    ))}
    {GRID_Y.map((y) => (
      <line key={`gy${y}`} x1={0} y1={y} x2={1920} y2={y} stroke={C.graphite3} strokeWidth="1" />
    ))}
  </svg>
);

const LETTERS = ["A", "R", "V", "A"];

export const Act08Arva: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.arva[0];
  const A = TL.arva;

  // Beats 1 & 2: Surviving orange thread -> branching network -> camera pullback
  if (f < A.silenceFrom) {
    const g = f - TL.acts.arva[0];
    const gridOp = ramp(f, A.threadStart, A.pullbackStart + 20, 0.04, 0.28, easeIO);
    const camScale = ramp(f, A.pullbackStart, A.silenceFrom, 1.42, 1.0, easeIO);
    const nodeLabelOp = ramp(f, A.pullbackStart - 8, A.pullbackStart + 14) * (1 - ramp(f, A.silenceFrom - 12, A.silenceFrom));

    return (
      <AbsoluteFill style={{ background: C.void, overflow: "hidden" }}>
        <AbsoluteFill style={{ transform: `scale(${camScale})`, transformOrigin: "38% 55%" }}>
          <DraftingGrid opacity={gridOp} />
          <svg width="1920" height="1080" style={{ position: "absolute" }}>
            {SECONDARY_SEGS.map((s, i) => {
              const p = ramp(g, s.t0, s.t1, 0, 1, easeIO);
              return (
                <line
                  key={`sec${i}`}
                  x1={s.x1}
                  y1={s.y1}
                  x2={s.x2}
                  y2={s.y2}
                  stroke="rgba(237,231,223,0.18)"
                  strokeWidth="1.25"
                  strokeDasharray={s.len}
                  strokeDashoffset={s.len * (1 - p)}
                />
              );
            })}
            {PRIMARY_SEGS.map((s, i) => {
              const p = ramp(g, s.t0, s.t1, 0, 1, easeIO);
              return (
                <line
                  key={`pri${i}`}
                  x1={s.x1}
                  y1={s.y1}
                  x2={s.x2}
                  y2={s.y2}
                  stroke={C.alert}
                  strokeWidth={i < 4 ? 2.5 : 2}
                  strokeDasharray={s.len}
                  strokeDashoffset={s.len * (1 - p)}
                />
              );
            })}
            {NODES.map((n, i) => {
              const pop = ramp(g, n.at, n.at + 10, 0, 1, ease);
              if (pop <= 0) return null;
              const sz = (n.big ? 10 : 6) * pop;
              return (
                <rect
                  key={`nd${i}`}
                  x={n.x - sz / 2}
                  y={n.y - sz / 2}
                  width={sz}
                  height={sz}
                  fill={n.big ? C.alert : C.text}
                />
              );
            })}
          </svg>
          <div
            style={{
              position: "absolute",
              left: 438,
              top: 598,
              font: `500 13px ${F.mono}`,
              letterSpacing: "0.2em",
              color: C.text2,
              opacity: nodeLabelOp,
              background: "rgba(13,12,11,0.85)",
              padding: "2px 6px",
              borderLeft: `2px solid ${C.alert}`,
            }}
          >
            DARAARVEC
          </div>
        </AbsoluteFill>
        <Vignette strength={0.55} />
        <Grain opacity={0.1} />
      </AbsoluteFill>
    );
  }

  // 6-Frame Silence Breath
  if (f < A.impact) {
    return <AbsoluteFill style={{ background: C.void }} />;
  }

  // Beats 3 & 4: Impact + Diagonal -18deg ARVA Reveal + Signature Hold
  const endFrame = TL.acts.arva[1];
  const driftScale = ramp(f, A.impact, endFrame, 1.0, 1.018, easeIO);
  const bgOp = ramp(f, A.impact, A.impact + 36, 0.06, 0.13, easeIO);
  const ruleW = ramp(f, A.impact + 10, A.impact + 40, 0, 440, easeIO);
  const tagP = ramp(f, A.tagline, A.tagline + 24, 0, 1, easeIO);
  const subP = ramp(f, A.subline, A.subline + 24, 0, 1, easeIO);

  // Diagonal -18deg construction sweep line across the wordmark
  const sweepX = ramp(f, A.impact, A.impact + 32, -240, 1180, easeIO);
  const sweepOp = ramp(f, A.impact, A.impact + 6) * (1 - ramp(f, A.impact + 26, A.impact + 36));

  return (
    <AbsoluteFill style={{ background: C.void, overflow: "hidden" }}>
      {/* Settled architectural universe behind the signature */}
      <AbsoluteFill style={{ transform: `scale(${driftScale})`, transformOrigin: "50% 50%", opacity: bgOp }}>
        <DraftingGrid opacity={1} />
        <svg width="1920" height="1080" style={{ position: "absolute" }}>
          {SECONDARY_SEGS.map((s, i) => (
            <line key={`bsec${i}`} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke={C.text2} strokeWidth="1" />
          ))}
          {PRIMARY_SEGS.map((s, i) => (
            <line key={`bpri${i}`} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke={C.alert} strokeWidth="1.5" />
          ))}
          {NODES.map((n, i) => (
            <rect key={`bnd${i}`} x={n.x - 3} y={n.y - 3} width={6} height={6} fill={n.big ? C.alert : C.text} />
          ))}
        </svg>
      </AbsoluteFill>

      {/* Radial obsidian vignette behind center lockup for guaranteed contrast */}
      <AbsoluteFill
        style={{
          background: "radial-gradient(ellipse at 50% 48%, rgba(13,12,11,0.92) 0%, rgba(13,12,11,0.55) 48%, rgba(13,12,11,0.88) 100%)",
        }}
      />

      {/* Centered ARVA Signature Lockup */}
      <AbsoluteFill style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
        <div style={{ position: "relative", display: "flex", alignItems: "center", justifyContent: "center", padding: "0 24px" }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 46 }}>
            {LETTERS.map((ch, i) => {
              const p = ramp(f, A.impact + i * 5, A.impact + i * 5 + 22, 0, 1, ease);
              const slant = 18;
              const edge = p * (100 + slant);
              const topX = Math.min(100, edge);
              const botX = Math.max(0, Math.min(100, edge - slant));
              return (
                <span
                  key={i}
                  style={{
                    display: "inline-block",
                    font: `700 228px ${F.body}`,
                    color: C.text,
                    lineHeight: 0.96,
                    clipPath: `polygon(0% 0%, ${topX}% 0%, ${botX}% 100%, 0% 100%)`,
                    transform: `translateY(${(1 - p) * 18}px)`,
                  }}
                >
                  {ch}
                </span>
              );
            })}
          </div>

          {/* -18deg signal-orange construction line sweeping across the wordmark */}
          <div
            style={{
              position: "absolute",
              left: sweepX,
              top: -24,
              width: 2,
              height: 270,
              background: C.alert,
              transform: "skewX(-18deg)",
              opacity: sweepOp,
            }}
          />
        </div>

        {/* Precision signal-orange baseline rule */}
        <div style={{ width: ruleW, height: 3, background: C.alert, marginTop: 28, marginBottom: 34 }} />

        {/* Tagline */}
        <div
          style={{
            font: `500 24px ${F.mono}`,
            letterSpacing: "0.30em",
            color: C.text,
            clipPath: `inset(0 ${(1 - tagP) * 100}% 0 0)`,
            textAlign: "center",
          }}
        >
          MADE IN THE WORLD OF <span style={{ color: C.alert }}>ARVA.</span>
        </div>

        {/* Subline */}
        <div
          style={{
            marginTop: 18,
            font: `500 18px ${F.body}`,
            letterSpacing: "0.26em",
            color: C.text2,
            opacity: subP,
            clipPath: `inset(0 ${(1 - subP) * 100}% 0 0)`,
            textAlign: "center",
          }}
        >
          WE BUILD WHAT CONNECTS WHAT'S NEXT.
        </div>
      </AbsoluteFill>

      <Vignette strength={0.55} />
      <Grain opacity={0.1} />
    </AbsoluteFill>
  );
};
