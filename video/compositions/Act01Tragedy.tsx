import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Grain, Vignette, ramp, easeIO } from "./components/kit";
import OSM from "../assets/data/morbi_osm.json";
import TL from "../assets/timeline.json";

/* ACT 01 — THE TRAGEDY. Monochrome. Real OpenStreetMap geometry of Morbi (© OSM contributors, ODbL), centred on the
   Jhulto Pul, slowly pushing in; it resolves into a schematic elevation of a suspension footbridge; a single fracture
   line is drawn across the deck (no fall, no imagery of the event). Then black and the fact. */

type P = [number, number];
function rng(seed: number) {
  return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
/** Same midpoint-displacement fracture as web/src/pages/Intro.tsx. */
function fracture(a: P, b: P, depth: number, rough: number, r: () => number): P[] {
  if (depth === 0) return [a, b];
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
  const off = (r() - 0.5) * rough * len;
  const m: P = [mx - (dy / len) * off, my + (dx / len) * off];
  const L = fracture(a, m, depth - 1, rough, r), R = fracture(m, b, depth - 1, rough, r);
  return [...L.slice(0, -1), ...R];
}
const toPath = (pts: number[] | P[]) => {
  const flat = (Array.isArray(pts[0]) ? (pts as P[]).flat() : (pts as number[]));
  let d = ""; for (let i = 0; i < flat.length; i += 2) d += (i ? "L" : "M") + flat[i] + "," + flat[i + 1]; return d;
};

const STYLE: Record<string, [string, number]> = {
  water: ["#8a857e", 9], river: ["#8a857e", 14], canal: ["#5a5652", 5], major: ["#b9b3ab", 7], minor: ["#7d7871", 4.5], res: ["#4a4642", 2.2], rail: ["#6d675f", 3],
};

const MapLayer: React.FC<{ f: number }> = ({ f }) => {
  const paths = useMemo(() => Object.entries(OSM.layers).flatMap(([k, ls]) => (ls as number[][]).map((l, i) => ({ k, i, d: toPath(l) }))), []);
  const s = 0.11 * Math.pow(5.2, ramp(f, 0, 190, 0, 1, easeIO));     // px per metre: city → river crossing
  const op = ramp(f, 18, 60) * (1 - ramp(f, 128, 170));
  return (
    <AbsoluteFill style={{ opacity: op }}>
      <svg width="1920" height="1080" viewBox="0 0 1920 1080">
        <g transform={`translate(1060 560) scale(${s}) rotate(-8)`}>
          {paths.map(({ k, i, d }) => <path key={k + i} d={d} fill="none" stroke={STYLE[k][0]} strokeWidth={STYLE[k][1] / s * 0.55} strokeLinecap="round" strokeLinejoin="round" />)}
        </g>
        {/* the bridge location (OSM way 604295549), no other marking */}
        <circle cx="1060" cy="560" r={14 + 6 * Math.sin(f / 9)} fill="none" stroke={C.text} strokeWidth="1.5" opacity={ramp(f, 70, 95)} />
        <text x="1092" y="548" fill={C.text2} style={{ font: `500 17px ${F.mono}`, letterSpacing: "0.14em" }} opacity={ramp(f, 80, 105)}>JHULTO PUL · MACHCHHU RIVER</text>
        <text x="1092" y="574" fill={C.text3} style={{ font: `400 15px ${F.mono}`, letterSpacing: "0.12em" }} opacity={ramp(f, 86, 110)}>22.8183° N · 70.8429° E</text>
      </svg>
    </AbsoluteFill>
  );
};

const Elevation: React.FC<{ f: number }> = ({ f }) => {
  const T1 = 470, T2 = 1450, top = 360, deck = 650, sag = 610, river = 770;
  const draw = ramp(f, 120, 175, 0, 1, easeIO);
  const op = ramp(f, 118, 140) * (1 - ramp(f, 196, 204));
  const cable = `M${T1},${top} Q${(T1 + T2) / 2},${2 * sag - top - 40} ${T2},${top}`;
  const cy = (x: number) => { const u = (x - T1) / (T2 - T1); return (1 - u) ** 2 * top + 2 * (1 - u) * u * (2 * sag - top - 40) + u * u * top; };
  const hangers = Array.from({ length: 26 }, (_, i) => T1 + ((i + 1) * (T2 - T1)) / 27);
  const crack = useMemo(() => fracture([960, deck - 70], [968, deck + 95], 6, 0.9, rng(30102022)), []);
  const crackLen = ramp(f, 160, 186, 0, 1, easeIO);
  const L = 2400;
  return (
    <AbsoluteFill style={{ opacity: op, transform: `scale(${1.0 + 0.05 * ramp(f, 120, 200, 0, 1, easeIO)})` }}>
      <svg width="1920" height="1080">
        <g stroke={C.text} fill="none" strokeLinecap="square">
          <path d={`M180,${river} L1740,${river}`} stroke={C.text3} strokeWidth="1.5" strokeDasharray="2 10" />
          {[T1, T2].map((x) => <path key={x} d={`M${x - 22},${deck + 90} L${x - 22},${top} L${x + 22},${top} L${x + 22},${deck + 90}`} strokeWidth="3" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} />)}
          <path d={cable} strokeWidth="2.5" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} />
          <path d={`M${T1 - 260},${top + 260} L${T1},${top}`} strokeWidth="1.5" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} stroke={C.text2} />
          <path d={`M${T2 + 260},${top + 260} L${T2},${top}`} strokeWidth="1.5" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} stroke={C.text2} />
          {hangers.map((x, i) => <line key={i} x1={x} x2={x} y1={cy(x)} y2={cy(x) + (deck - cy(x)) * ramp(f, 132 + i, 160 + i)} strokeWidth="1" stroke={C.text2}
            opacity={Math.abs(x - 964) < 60 ? 1 - ramp(f, 172, 190) * 0.8 : 1} />)}
          <path d={`M${T1 - 60},${deck} L${T2 + 60},${deck}`} strokeWidth="4" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} />
          <path d={toPath(crack)} stroke={C.concrete} strokeWidth="2.2" strokeDasharray={600} strokeDashoffset={600 * (1 - crackLen)} />
        </g>
        <text x="180" y="860" fill={C.text3} style={{ font: `400 15px ${F.mono}`, letterSpacing: "0.16em" }} opacity={ramp(f, 140, 160)}>ELEVATION · SCHEMATIC · NOT TO SCALE</text>
      </svg>
    </AbsoluteFill>
  );
};

export const Act01Tragedy: React.FC = () => {
  const f = useCurrentFrame();
  const t = TL.tragedy;
  const head = ramp(f, t.date, t.date + 26) * (1 - ramp(f, 186, 198));
  const place = ramp(f, t.place, t.place + 24) * (1 - ramp(f, 186, 198));
  const lost = ramp(f, t.lost, t.lost + 22, 0, 1);
  return (
    <AbsoluteFill style={{ background: C.void, filter: "grayscale(1)" }}>
      <MapLayer f={f} />
      <Elevation f={f} />
      <div style={{ position: "absolute", left: 120, top: 120, opacity: head }}>
        <div style={{ font: `400 120px ${F.display}`, color: C.text, letterSpacing: "0.01em", lineHeight: 1, clipPath: `inset(0 ${(1 - ramp(f, t.date, t.date + 30)) * 100}% 0 0)` }}>OCTOBER 30, 2022</div>
        <div style={{ font: `500 30px ${F.mono}`, color: C.text2, letterSpacing: "0.32em", marginTop: 18, opacity: place }}>MORBI, GUJARAT</div>
      </div>
      {f >= t.lost && f < 262 && (
        <AbsoluteFill style={{ background: C.void, justifyContent: "center", paddingLeft: 120 }}>
          <div style={{ font: `400 200px ${F.display}`, color: C.text, lineHeight: 0.95, opacity: lost, transform: `translateY(${(1 - lost) * 14}px)` }}>135 LIVES LOST.</div>
          <div style={{ font: `400 22px ${F.mono}`, color: C.text3, letterSpacing: "0.2em", marginTop: 30, opacity: ramp(f, t.lost + 30, t.lost + 50) }}>JHULTO PUL SUSPENSION BRIDGE · 30 OCT 2022 · ~18:30 IST</div>
        </AbsoluteFill>
      )}
      {f >= 262 && <AbsoluteFill style={{ background: C.void }} />}
      <Vignette strength={0.7} />
      <Grain opacity={0.13} />
    </AbsoluteFill>
  );
};
