import React, { useEffect, useState } from "react";
import { AbsoluteFill, Easing, Img, continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import { C, F, FONT_PROBES } from "../theme";
import EDL from "../../assets/edl.json";

export const ease = Easing.bezier(0.16, 1, 0.3, 1);           // --ease-expo from the app
export const easeIO = Easing.bezier(0.65, 0, 0.35, 1);
export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const ramp = (f: number, a: number, b: number, from = 0, to = 1, e = ease) => interpolate(f, [a, b], [from, to], { ...clamp, easing: e });

/** Blocks rendering until every brand + Indic font is really loaded (no fallback glyphs in any frame). */
export const FontGate: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [h] = useState(() => delayRender("fonts"));
  useEffect(() => {
    Promise.all(FONT_PROBES.map(([f, s]) => document.fonts.load(f, s))).then(() => document.fonts.ready).then(() => continueRender(h));
  }, [h]);
  return <>{children}</>;
};

/** Restrained film grain: SVG turbulence, re-seeded every 2 frames. */
export const Grain: React.FC<{ opacity?: number; blend?: React.CSSProperties["mixBlendMode"] }> = ({ opacity = 0.09, blend = "overlay" }) => {
  const f = useCurrentFrame();
  const seed = Math.floor(f / 2) % 97;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", mixBlendMode: blend, opacity }}>
      <svg width="1920" height="1080">
        <filter id={`gr${seed}`}><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={seed} stitchTiles="stitch" /><feColorMatrix type="saturate" values="0" /></filter>
        <rect width="1920" height="1080" filter={`url(#gr${seed})`} />
      </svg>
    </AbsoluteFill>
  );
};

/** Vignette for the documentary acts. */
export const Vignette: React.FC<{ strength?: number }> = ({ strength = 0.65 }) => (
  <AbsoluteFill style={{ pointerEvents: "none", background: `radial-gradient(ellipse at 50% 50%, transparent 45%, rgba(0,0,0,${strength}) 100%)` }} />
);

type Box = { x: number; y: number; w: number };
const clips = Object.fromEntries(EDL.clips.map((c) => [c.id, c])) as Record<string, (typeof EDL.clips)[number]>;

/** Plays one EDL clip of REAL app footage (3840×2160 screencast frames) through a slow, eased virtual camera crop. */
export const ScreenCam: React.FC<{ id: string; dur?: number }> = ({ id, dur }) => {
  const f = useCurrentFrame();
  const c = clips[id];
  const n = dur ?? c.frames;
  const k = interpolate(f, [0, n - 1], [0, 1], { ...clamp, easing: easeIO });
  const box: Box = { x: c.crop0.x + (c.crop1.x - c.crop0.x) * k, y: c.crop0.y + (c.crop1.y - c.crop0.y) * k, w: c.crop0.w + (c.crop1.w - c.crop0.w) * k };
  const s = 1920 / box.w;                                     // page px → output px
  const idx = Math.min(c.frames - 1, Math.max(0, Math.round((f / Math.max(1, n - 1)) * (c.frames - 1))));
  return (
    <AbsoluteFill style={{ background: C.concrete, overflow: "hidden" }}>
      <Img src={staticFile(`footage/${id}/${String(idx).padStart(4, "0")}.jpg`)}
        style={{ position: "absolute", width: 1920 * s, height: 1080 * s, left: -box.x * s, top: -box.y * s, maxWidth: "none" }} />
    </AbsoluteFill>
  );
};

/** Provenance chip, same vocabulary as the app (VERIFIED HISTORICAL / SYNTHETIC / RETROSPECTIVE EXPERIMENT / COUNTERFACTUAL / PROPOSAL). */
export const Chip: React.FC<{ k: "VERIFIED HISTORICAL" | "SYNTHETIC" | "RETROSPECTIVE EXPERIMENT" | "COUNTERFACTUAL" | "PROPOSAL" | "REAL APP FOOTAGE" | "BHARATGEN PARAM 2" | "ILLUSTRATIVE" | "PUBLIC PORTAL"; size?: number; dark?: boolean; style?: React.CSSProperties }> = ({ k, size = 15, dark = true, style }) => {
  const col = { "VERIFIED HISTORICAL": C.ok, SYNTHETIC: C.signal, "RETROSPECTIVE EXPERIMENT": C.modes.F5, COUNTERFACTUAL: C.alert, PROPOSAL: C.alert, "REAL APP FOOTAGE": dark ? C.text : C.ink, "BHARATGEN PARAM 2": C.alert, ILLUSTRATIVE: C.signal, "PUBLIC PORTAL": dark ? C.text : C.ink }[k] as string;
  const solid = k === "VERIFIED HISTORICAL";
  return (
    <span style={{ display: "inline-block", font: `500 ${size}px ${F.mono}`, letterSpacing: "0.16em", padding: `${size * 0.35}px ${size * 0.7}px`, color: solid ? C.void : col,
      background: solid ? col : dark ? "rgba(13,12,11,0.82)" : "rgba(243,239,234,0.9)", border: `1.5px ${k === "SYNTHETIC" || k === "COUNTERFACTUAL" || k === "ILLUSTRATIVE" ? "dashed" : "solid"} ${col}`, whiteSpace: "nowrap", ...style }}>{k}</span>
  );
};


/** Bottom-left kinetic step label used over the product footage. */
export const StepLabel: React.FC<{ n: string; title: string; detail?: string; dur: number }> = ({ n, title, detail, dur }) => {
  const f = useCurrentFrame();
  const inn = ramp(f, 2, 14); const out = ramp(f, dur - 6, dur, 0, 1);
  return (
    <div style={{ position: "absolute", left: 56, bottom: 56, display: "flex", alignItems: "stretch", transform: `translateY(${(1 - inn) * 30}px)`, opacity: inn * (1 - out), filter: "drop-shadow(0 12px 30px rgba(0,0,0,0.35))" }}>
      <div style={{ background: C.alert, color: C.void, font: `400 46px ${F.display}`, padding: "14px 20px", display: "flex", alignItems: "center" }}>{n}</div>
      <div style={{ background: C.void, color: C.text, padding: "14px 24px", display: "flex", flexDirection: "column", justifyContent: "center", gap: 6 }}>
        <div style={{ font: `400 38px ${F.display}`, letterSpacing: "0.01em", textTransform: "uppercase", clipPath: `inset(0 ${(1 - ramp(f, 4, 20)) * 100}% 0 0)` }}>{title}</div>
        {detail && <div style={{ font: `500 19px ${F.mono}`, letterSpacing: "0.08em", color: C.text2, textTransform: "uppercase", opacity: ramp(f, 10, 22) }}>{detail}</div>}
      </div>
    </div>
  );
};

/** Wordmark exactly as the app's topbar brand: DARAARVEC + slanted signal slash. */
export const Wordmark: React.FC<{ size: number; color?: string; progress?: number }> = ({ size, color = C.ink, progress = 1 }) => {
  const letters = "DARAARVEC".split("");
  return (
    <div style={{ display: "flex", alignItems: "center", gap: size * 0.12 }}>
      <div style={{ display: "flex", font: `700 ${size}px ${F.body}`, letterSpacing: "0.02em", color, lineHeight: 1 }}>
        {letters.map((l, i) => {
          const p = Math.min(1, Math.max(0, progress * 1.6 - i * 0.07));
          return <span key={i} style={{ display: "inline-block", clipPath: `inset(${(1 - p) * 100}% 0 0 0)`, transform: `translateY(${(1 - p) * size * 0.35}px)` }}>{l}</span>;
        })}
      </div>
      <div style={{ width: size * 0.2, height: size * 0.92, background: C.alert, transform: `skewX(-18deg) scaleY(${Math.min(1, Math.max(0, progress * 2 - 0.9))})`, transformOrigin: "bottom" }} />
    </div>
  );
};
