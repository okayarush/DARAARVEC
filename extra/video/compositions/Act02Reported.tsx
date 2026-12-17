import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Chip, Grain, Vignette, ramp, easeIO } from "./components/kit";
import { BOX, Fragment, LANG, frags } from "./Act02Act03";
import DATA from "../assets/film_data.json";
import TL from "../assets/timeline.json";
import PORTALS from "../footage/portals/portals.json";

/* ACT 02 — THEY HAD ALREADY REPORTED IT.
   Real public portal pages (captured once, no login, nothing submitted) appear only as framed evidence stills.
   Every ticket, token and status is an ILLUSTRATIVE card in DaraarVec's own design — never a portal imitation.
   The 21-day window is quoted from Aaple Sarkar's own homepage text and is not attributed to Morbi or Gujarat. */

const R = TL.reported;
const CAPTURED = new Date(PORTALS.mh_home_en.captured_at).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).toUpperCase();
const DOMAIN = (u: string) => new URL(u).hostname;

type Crop = { x: number; y: number; w: number; h: number };
/** Crop of a 1920×1080 (CSS px) viewport capture, rendered at width w. */
const Still: React.FC<{ src: string; crop: Crop; w: number; style?: React.CSSProperties }> = ({ src, crop, w, style }) => {
  const s = w / crop.w;
  return (
    <div style={{ position: "relative", width: w, height: crop.h * s, overflow: "hidden", border: `1px solid ${C.graphite3}`, ...style }}>
      <Img src={staticFile(`portals/${src}`)} style={{ position: "absolute", width: 1920 * s, height: 1080 * s, left: -crop.x * s, top: -crop.y * s }} />
    </div>
  );
};

// crops in page CSS px — chosen to show portal identity and published text, never people
const CROP = {
  mhTiles: { x: 300, y: 34, w: 620, h: 349 },      // logos + POST / TRACK GRIEVANCE tiles (photo carousel is right of x≈1090)
  mhLogo: { x: 325, y: 42, w: 470, h: 84 },
  cpLogo: { x: 1436, y: 44, w: 474, h: 84 },       // CPGRAMS wordmark; the banner illustration below is excluded
  mhPending: { x: 270, y: 332, w: 494, h: 98 },    // "About Pending Grievances … 21 days … GR August 24, 2016"
  mhAbout: { x: 930, y: 292, w: 640, h: 108 },     // "… a token number will be generated … within a period of 21 working days"
};

const Cap: React.FC<{ children: React.ReactNode; color?: string; size?: number; style?: React.CSSProperties }> = ({ children, color = C.text3, size = 15, style }) => (
  <div style={{ font: `500 ${size}px ${F.mono}`, letterSpacing: "0.15em", color, whiteSpace: "nowrap", ...style }}>{children}</div>
);

const Big: React.FC<{ f: number; at: number; text: string; accent?: boolean; size?: number }> = ({ f, at, text, accent, size = 104 }) => (
  <div style={{ display: "inline-block", font: `400 ${size}px ${F.display}`, lineHeight: 1, padding: "10px 24px", color: accent ? C.void : C.text, background: accent ? C.alert : C.void,
    opacity: f >= at ? 1 : 0, clipPath: `inset(0 ${(1 - ramp(f, at, at + 16, 0, 1, easeIO)) * 100}% 0 0)` }}>{text}</div>
);

const Stamp: React.FC<{ f: number; at: number; text: string; color?: string }> = ({ f, at, text, color = C.ok }) => {
  if (f < at) return null;
  const k = ramp(f, at, at + 7);
  return <span style={{ display: "inline-block", font: `600 17px ${F.mono}`, letterSpacing: "0.16em", color, border: `2px solid ${color}`, padding: "5px 10px", transform: `scale(${1.25 - 0.25 * k}) rotate(-3deg)`, opacity: k }}>{text}</span>;
};

/** Illustrative ticket in DaraarVec's design. The id is deliberately not a real token format. */
const Ticket: React.FC<{ f: number; at: number; id: string; text: string; lang: string; dept: string; ackAt: number; ack: string; w: number; dim?: number }> = ({ f, at, id, text, lang, dept, ackAt, ack, w, dim = 0 }) => {
  const k = ramp(f, at, at + 14);
  return (
    <div style={{ width: w, background: C.graphite3, borderLeft: `4px solid ${C.signal}`, padding: "18px 22px 20px", opacity: k * (1 - 0.45 * dim), transform: `translateY(${(1 - k) * 28}px)`, boxSizing: "border-box" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Chip k="ILLUSTRATIVE" size={13} />
        <Cap size={13}>NOT A REAL TICKET</Cap>
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 14, marginTop: 14 }}>
        <Cap size={14}>TICKET</Cap><span style={{ font: `400 40px ${F.display}`, color: C.text, lineHeight: 1 }}>{id}</span>
      </div>
      <div style={{ font: `400 25px ${F.indic}`, color: "#d9d2c8", lineHeight: 1.45, marginTop: 10, minHeight: 74 }}>{text}</div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 12 }}>
        <Cap size={13}>{LANG[lang]} · {dept.toUpperCase()}</Cap>
        <Stamp f={f} at={ackAt} text={ack} />
      </div>
    </div>
  );
};

/* ---------- SHOT 1 · THEY DID REPORT IT ---------- */
const Shot1: React.FC<{ f: number }> = ({ f }) => {
  const s1 = DATA.illus.shot1;
  const push = 1 + 0.03 * ramp(f, R.shot1, R.shot2, 0, 1, easeIO);
  return (
    <AbsoluteFill style={{ background: C.void }}>
      <div style={{ position: "absolute", left: 110, top: 96, opacity: ramp(f, R.shot1, R.shot1 + 14) }}>
        <div style={{ display: "flex", gap: 14, alignItems: "center", marginBottom: 14 }}>
          <Chip k="PUBLIC PORTAL" size={14} /><Cap>{DOMAIN(PORTALS.mh_home_en.url).toUpperCase()} · CAPTURED {CAPTURED} · NO ENDORSEMENT</Cap>
        </div>
        <div style={{ transform: `scale(${push})`, transformOrigin: "30% 40%" }}>
          <Still src="mh_home_en_top.png" crop={CROP.mhTiles} w={980} />
        </div>
        <Cap style={{ marginTop: 12 }}>AAPLE SARKAR · GRIEVANCE REDRESSAL PORTAL, GOVERNMENT OF MAHARASHTRA · PUBLIC HOMEPAGE</Cap>
      </div>
      <div style={{ position: "absolute", left: 1170, top: 190 }}>
        <Ticket f={f} at={R.shot1 + 18} id="ILLUS-0001" text={s1.text} lang={s1.lang} dept={s1.dept} ackAt={R.token} ack="TOKEN ISSUED" w={640} />
        <Cap size={13} style={{ marginTop: 12, opacity: ramp(f, R.shot1 + 30, R.shot1 + 44) }}>TEXT FROM THE SYNTHETIC DATASET · ILLUSTRATIVE WORKFLOW</Cap>
      </div>
      <div style={{ position: "absolute", left: 96, top: 836 }}><Big f={f} at={R.say1} text="THEY DID REPORT IT." size={150} /></div>
    </AbsoluteFill>
  );
};

/* ---------- SHOT 2 · EVERY WARNING BECAME JUST ANOTHER TICKET ---------- */
const PANELS = [
  { name: "AAPLE SARKAR · MAHARASHTRA", still: { src: "mh_home_en_top.png", crop: CROP.mhLogo }, url: PORTALS.mh_home_en.url },
  { name: "CPGRAMS · GOVERNMENT OF INDIA", still: { src: "cpgrams_home.png", crop: CROP.cpLogo }, url: PORTALS.cpgrams_home.url },
  { name: "SWAGAT · GUJARAT", still: null, url: PORTALS.swagat_gujarat.url },
];
const Shot2: React.FC<{ f: number }> = ({ f }) => {
  const W = 520, G = 70;
  const split = ramp(f, R.split, R.split + 26, 0, 1, easeIO);
  return (
    <AbsoluteFill style={{ background: C.void }}>
      {PANELS.map((p, i) => {
        const dx = (i - 1) * 60 * split;
        const t = DATA.illus.shot2[i];
        return (
          <div key={i} style={{ position: "absolute", left: 120 + i * (W + G) + dx, top: 90, width: W, opacity: ramp(f, R.shot2 + i * 6, R.shot2 + i * 6 + 12) }}>
            <Cap size={14} color={C.text2}>{p.name}</Cap>
            <div style={{ marginTop: 10, height: W * 84 / 474 + 2, background: "#fff" }}>
              {p.still ? <Still src={p.still.src} crop={p.still.crop} w={W} style={{ border: "none" }} /> : (
                <div style={{ height: "100%", background: C.void, border: `1.5px dashed ${C.text3}`, boxSizing: "border-box", display: "flex", flexDirection: "column", justifyContent: "center", paddingLeft: 22, gap: 8 }}>
                  <span style={{ font: `400 38px ${F.display}`, color: C.text2, lineHeight: 1 }}>SWAGAT</span>
                  <Cap size={13}>NAMED ONLY · NOT CAPTURED (CAPTCHA)</Cap>
                </div>
              )}
            </div>
            <Cap size={12} style={{ marginTop: 8 }}>{DOMAIN(p.url).toUpperCase()}{p.still ? ` · CAPTURED ${CAPTURED}` : ""}</Cap>
            <div style={{ marginTop: 26 }}>
              <Ticket f={f} at={R.acks[i] - 10} id={`ILLUS-000${i + 2}`} text={t.text} lang={t.lang} dept={t.dept} ackAt={R.acks[i]} ack="ACKNOWLEDGED" w={W} dim={split} />
            </div>
          </div>
        );
      })}
      {/* walls between the desks */}
      {[0, 1].map((i) => (
        <div key={i} style={{ position: "absolute", left: 120 + W + G / 2 + i * (W + G) - 2 + (i === 0 ? -30 : 30) * split, top: 80, width: 4, height: 600 * split, background: C.alert }} />
      ))}
      <div style={{ position: "absolute", left: 96, top: 770, display: "flex", flexDirection: "column", gap: 10, alignItems: "flex-start" }}>
        <Big f={f} at={R.say2} text="BUT EVERY WARNING BECAME" size={96} />
        <Big f={f} at={R.say2 + 14} text="JUST ANOTHER TICKET." size={96} accent />
      </div>
      <div style={{ position: "absolute", right: 56, bottom: 40, display: "flex", gap: 12, alignItems: "center", opacity: ramp(f, R.shot2 + 10, R.shot2 + 24) }}>
        <Cap>PORTAL IDENTITY FROM PUBLIC HOMEPAGES · TICKETS ARE ILLUSTRATIVE · NO ENDORSEMENT</Cap>
      </div>
    </AbsoluteFill>
  );
};

/* ---------- SHOT 3 · THE TICKET HAS A LIFECYCLE ---------- */
const DAYS = 21;               // quoted from the captured Aaple Sarkar homepage text (see CROP.mhPending / mhAbout)
const Shot3: React.FC<{ f: number }> = ({ f }) => {
  const X0 = 140, X1 = 1780, Y = 420;
  const day = ramp(f, R.dayStart, R.dayEnd, 0, DAYS, easeIO);
  const xDay = (d: number) => X0 + (X1 - X0) * d / DAYS;
  const steps: [number, string][] = [[0, "SUBMITTED"], [0.5, "TOKEN"], [3, "ROUTED TO OFFICE"], [DAYS, "NOT RESOLVED? CITIZEN MAY CONTACT THE NODAL OFFICER"]];
  // structural risk: a crack that grows on its own clock, not the ticket's
  const crackP = ramp(f, R.shot3 + 20, R.shot4 - 8, 0, 1, (t) => t * t);
  const pts: [number, number][] = []; let x = X0, y = 600, seed = 7;
  while (x < X1) { seed = (seed * 9301 + 49297) % 233280; x += 26 + (seed / 233280) * 30; y = 600 + ((seed % 37) - 18) * 1.4; pts.push([Math.min(x, X1), y]); }
  const crackX = X0 + (X1 - X0) * crackP;
  const vis = pts.filter((p) => p[0] <= crackX);
  return (
    <AbsoluteFill style={{ background: C.void }}>
      <div style={{ position: "absolute", left: 120, top: 70, display: "flex", gap: 40, opacity: ramp(f, R.shot3, R.shot3 + 14) }}>
        <div>
          <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 10 }}><Chip k="PUBLIC PORTAL" size={13} /><Cap size={13}>AAPLE SARKAR HOMEPAGE · CAPTURED {CAPTURED}</Cap></div>
          <Still src="mh_home_en.png" crop={CROP.mhPending} w={760} />
        </div>
        <div style={{ paddingTop: 34 }}>
          <Still src="mh_home_en.png" crop={CROP.mhAbout} w={860} />
          <Cap size={13} style={{ marginTop: 10 }}>GR DATED 24 AUG 2016 · PART B, SR 6 · AS QUOTED ON THE PORTAL</Cap>
        </div>
      </div>
      {/* the ticket's clock */}
      <Cap size={14} color={C.text2} style={{ position: "absolute", left: X0, top: Y - 62 }}>ONE TICKET · PUBLISHED RESOLUTION WINDOW · {DAYS} DAYS</Cap>
      <div style={{ position: "absolute", left: X0, top: Y, width: X1 - X0, height: 2, background: C.text3 }} />
      {Array.from({ length: DAYS + 1 }, (_, d) => (
        <div key={d} style={{ position: "absolute", left: xDay(d) - 1, top: Y - (d % 7 === 0 ? 14 : 8), width: 2, height: d % 7 === 0 ? 28 : 16, background: d <= day ? C.text : C.graphite3 }} />
      ))}
      {[0, 7, 14, DAYS].map((d) => <Cap key={d} size={13} style={{ position: "absolute", left: xDay(d) - 20, top: Y + 22 }}>DAY {d}</Cap>)}
      <div style={{ position: "absolute", left: xDay(day) - 10, top: Y - 10, width: 20, height: 20, background: C.signal }} />
      {steps.map(([d, label], i) => {
        const at = R.dayStart + (d / DAYS) * (R.dayEnd - R.dayStart);
        if (f < at) return null;
        const last = d === DAYS;
        return (
          <Cap key={i} size={14} color={last ? C.signal : C.text2} style={{ position: "absolute", opacity: ramp(f, at, at + 8),
            ...(last ? { right: 1920 - X1, top: Y - 44 } : { left: xDay(d) + (i === 0 ? 0 : 6), top: Y + 50 + i * 24 }) }}>{last ? `DAY ${DAYS} · ` : ""}{label}</Cap>
        );
      })}
      {/* the structure's clock */}
      <Cap size={14} color={C.alert} style={{ position: "absolute", left: X0, top: 548 }}>STRUCTURAL RISK · NO RESOLUTION WINDOW</Cap>
      <svg width="1920" height="1080" style={{ position: "absolute", left: 0, top: 0 }}>
        <polyline points={[[X0, 600], ...vis, [crackX, vis.length ? vis[vis.length - 1][1] : 600]].map((p) => p.join(",")).join(" ")} fill="none" stroke={C.alert} strokeWidth={3 + 3 * crackP} strokeLinejoin="miter" />
      </svg>
      <div style={{ position: "absolute", left: 96, top: 760, display: "flex", flexDirection: "column", gap: 10, alignItems: "flex-start" }}>
        <Big f={f} at={R.say3a} text="THE TICKET HAS A LIFECYCLE." size={92} />
        <Big f={f} at={R.say3b} text="THE STRUCTURAL RISK DOESN'T WAIT." size={92} accent />
      </div>
      <Cap size={13} style={{ position: "absolute", right: 56, bottom: 40, opacity: ramp(f, R.shot3 + 10, R.shot3 + 24) }}>ONE STATE PORTAL'S PUBLISHED TIMELINE · ILLUSTRATIVE WORKFLOW · NOT A MORBI OR GUJARAT RECORD</Cap>
    </AbsoluteFill>
  );
};

/* ---------- SHOT 4 · THE DATA EXISTED ---------- */
// a dense wall of isolated tickets; it clears to the 10 fragments Act 03 will join
const CW = 272, CH = 92;
const CELLS: { x: number; y: number }[] = [];
for (let r = 0; r < 9; r++) for (let c = 0; c < 6; c++) CELLS.push({ x: 60 + c * 300 + (r % 2) * 22, y: 34 + r * 112 });
const DEPT_TINT: Record<string, string> = { "Roads & Bridges": C.text2, Traffic: "#9a8f80", Tourism: "#8c96a3", Sanitation: "#7f8f78", "Municipal Maintenance": "#a3907f", Electrical: "#a39a6e" };
const Shot4: React.FC<{ f: number }> = ({ f }) => {
  const cards = DATA.tickets.slice(0, CELLS.length);
  const same = ramp(f, R.sameAsset, R.sameAsset + 12);
  const fade = ramp(f, R.fade, R.fade + 26, 0, 1, easeIO);
  const textOn = f >= R.say4a && f < R.fade + 4;
  return (
    <AbsoluteFill style={{ background: C.void }}>
      {cards.map((t, i) => {
        const c = CELLS[i];
        const a = ramp(f, R.shot4 + ((i * 7) % 27), R.shot4 + ((i * 7) % 27) + 8);
        return (
          <div key={i} style={{ position: "absolute", left: c.x, top: c.y, width: CW, height: CH, background: C.graphite3, borderLeft: `3px solid ${same > 0 ? C.alert : DEPT_TINT[t.dept] || C.text3}`, padding: "10px 14px", boxSizing: "border-box", opacity: a * (1 - fade) }}>
            <Cap size={12} color={C.text2}>{t.dept.toUpperCase()}</Cap>
            <Cap size={12} style={{ marginTop: 6 }}>{t.t.slice(8, 10)} OCT {t.t.slice(11, 16)} · {(LANG[t.lang] || t.lang).toUpperCase()}</Cap>
            <div style={{ position: "relative", marginTop: 6, height: 16 }}>
              <Cap size={12} style={{ position: "absolute", opacity: 1 - same }}>{t.loc.toUpperCase()}</Cap>
              <Cap size={12} color={C.alert} style={{ position: "absolute", opacity: same }}>SAME ASSET · {t.asset.replace(/_/g, " ")}</Cap>
            </div>
          </div>
        );
      })}
      {frags.map((_, i) => <Fragment key={i} i={i} f={f} appear={R.fragsIn + i * 2} joined={0} />)}
      <AbsoluteFill style={{ background: C.void, opacity: textOn ? 0.5 : 0 }} />
      {textOn && (
        <div style={{ position: "absolute", left: 0, right: 0, top: 400, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <Big f={f} at={R.say4a} text="THE DATA EXISTED." size={110} />
          <Big f={f} at={R.say4b} text="THE CONNECTION DIDN'T." size={110} accent />
        </div>
      )}
      <div style={{ position: "absolute", right: 56, bottom: 40, display: "flex", gap: 12, alignItems: "center", opacity: ramp(f, R.shot4, R.shot4 + 14) }}>
        <Cap>{DATA.replay.n_reports} CITIZEN REPORTS · {new Set(DATA.tickets.map((t) => t.dept)).size} DEPARTMENTS · ONE BRIDGE · MORBI REPLAY DATASET</Cap><Chip k="SYNTHETIC" size={14} />
      </div>
    </AbsoluteFill>
  );
};

export const Act02Reported: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.reported[0];
  const Shot = f < R.shot2 ? Shot1 : f < R.shot3 ? Shot2 : f < R.shot4 ? Shot3 : Shot4;
  return (
    <AbsoluteFill style={{ background: C.void }}>
      <Shot f={f} />
      <Vignette strength={0.45} />
      <Grain opacity={0.1} />
    </AbsoluteFill>
  );
};
