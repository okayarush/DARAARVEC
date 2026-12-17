import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { C, F } from "./theme";
import { Chip, Grain, ScreenCam, Wordmark, ramp, easeIO } from "./components/kit";
import DATA from "../assets/film_data.json";
import TL from "../assets/timeline.json";

/* ACT 06 — MORBI RETROSPECTIVE (real Replay screen, playing) + IMPLEMENTATION (real proposal screen).
   Every claim carries its provenance: VERIFIED HISTORICAL / SYNTHETIC / COUNTERFACTUAL / PROPOSAL. */
const RP = DATA.replay;

export const Act06Retro: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.retro[0];
  const R = TL.retro;
  const dRep = R.impl - R.replay, dImp = TL.acts.retro[1] - R.impl;
  if (f < R.impl) {
    const g = f - R.replay;
    const chip = (i: number) => ({ opacity: ramp(g, 6 + i * 8, 16 + i * 8), transform: `translateX(${(1 - ramp(g, 6 + i * 8, 20 + i * 8)) * -24}px)` });
    const big = ramp(g, 62, 80, 0, 1, easeIO);
    return (
      <AbsoluteFill>
        <Sequence durationInFrames={dRep}><ScreenCam id="replay" dur={dRep} /></Sequence>
        <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(13,12,11,0.88) 0%, rgba(13,12,11,0.55) 38%, transparent 62%)" }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(13,12,11,1) 0%, rgba(13,12,11,1) 240px, rgba(13,12,11,0) 330px)" }} />
        <AbsoluteFill style={{ background: `linear-gradient(0deg, rgba(13,12,11,${0.92 * big}) 0%, rgba(13,12,11,${0.75 * big}) 30%, transparent 52%)` }} />
        <div style={{ position: "absolute", left: 64, top: 64, display: "flex", flexDirection: "column", gap: 14 }}>
          <div style={chip(0)}><Chip k="VERIFIED HISTORICAL" size={19} /> <span style={cap}>COLLAPSE · 30 OCT 2022 · ~18:30 IST</span></div>
          <div style={chip(1)}><Chip k="SYNTHETIC" size={19} /> <span style={cap}>{RP.n_reports} HAND-AUTHORED CITIZEN REPORTS</span></div>
          <div style={chip(2)}><Chip k="COUNTERFACTUAL" size={19} /> <span style={cap}>ALERT TIMELINE, RUN CAUSALLY</span></div>
        </div>
        <div style={{ position: "absolute", left: 64, bottom: 72, opacity: big }}>
          <div style={{ font: `500 20px ${F.mono}`, letterSpacing: "0.2em", color: C.text2 }}>MORBI FORENSIC REPLAY · FIRST RED</div>
          <div style={{ font: `400 132px ${F.display}`, color: C.text, lineHeight: 1, clipPath: `inset(0 ${(1 - big) * 100}% 0 0)` }}>{RP.lead_red_label}</div>
          <div style={{ font: `400 62px ${F.display}`, color: C.alert, lineHeight: 1.1 }}>{Math.round(RP.lead_red_h)} H BEFORE THE COLLAPSE TIME</div>
          <div style={{ font: `500 21px ${F.mono}`, color: C.text, letterSpacing: "0.05em", marginTop: 14, maxWidth: 1100, opacity: ramp(g, 86, 100) }}>
            ON SYNTHETIC DATA · AFTER {RP.reports_before_red} REPORTS · NOT EVIDENCE THE COLLAPSE COULD HAVE BEEN PREVENTED
          </div>
        </div>
        <Grain opacity={0.08} />
      </AbsoluteFill>
    );
  }
  const g = f - R.impl;
  return (
    <AbsoluteFill>
      <Sequence from={R.impl - TL.acts.retro[0]} durationInFrames={dImp}><ScreenCam id="impl" dur={dImp} /></Sequence>
      <div style={{ position: "absolute", left: 56, bottom: 56, display: "flex", alignItems: "stretch", opacity: ramp(g, 3, 13), transform: `translateY(${(1 - ramp(g, 3, 16)) * 24}px)` }}>
        <div style={{ background: C.alert, color: C.void, font: `400 46px ${F.display}`, padding: "14px 20px" }}>MH</div>
        <div style={{ background: C.void, padding: "14px 24px" }}>
          <div style={{ font: `400 40px ${F.display}`, color: C.text }}>ALONGSIDE AAPLE SARKAR · MAHARASHTRA</div>
          <div style={{ font: `500 18px ${F.mono}`, letterSpacing: "0.08em", color: C.text2 }}>READ-ONLY SIDECAR · NOTHING WRITTEN BACK · SUBJECT TO AUTHORISED ACCESS</div>
        </div>
      </div>
      <div style={{ position: "absolute", top: 40, right: 48, display: "flex", gap: 10 }}><Chip k="PROPOSAL" size={14} dark={false} /><Chip k="REAL APP FOOTAGE" size={14} /></div>
      <div style={{ position: "absolute", top: 90, right: 48, font: `500 18px ${F.mono}`, color: C.ink, background: "rgba(243,239,234,0.92)", padding: "6px 10px", opacity: ramp(g, 10, 20) }}>
        NO GOVERNMENT HAS ENDORSED DARAARVEC OR GRANTED IT ACCESS
      </div>
    </AbsoluteFill>
  );
};
const cap: React.CSSProperties = { font: `500 21px ${F.mono}`, letterSpacing: "0.12em", color: C.text, marginLeft: 10 };

/* ACT 07 — MANIFESTO */
export const Act07Manifesto: React.FC = () => {
  const f = useCurrentFrame() + TL.acts.manifesto[0];
  const M = TL.manifesto;
  if (f >= M.black) return <AbsoluteFill style={{ background: C.void }} />;
  const words = f < M.wordmark;
  const l1 = ramp(f, M.line1, M.line1 + 14, 0, 1, easeIO), l2 = ramp(f, M.line2, M.line2 + 14, 0, 1, easeIO);
  const wm = ramp(f, M.wordmark, M.wordmark + 30);
  const tag = ramp(f, M.tagline, M.tagline + 20, 0, 1, easeIO);
  const out = ramp(f, M.black - 14, M.black);
  return (
    <AbsoluteFill style={{ background: C.void }}>
      {words ? (
        <div style={{ position: "absolute", left: 110, top: 250 }}>
          <div style={{ font: `400 214px ${F.display}`, color: C.text, lineHeight: 0.92, clipPath: `inset(0 ${(1 - l1) * 100}% 0 0)` }}>THE NEXT WARNING</div>
          <div style={{ font: `400 214px ${F.display}`, color: C.text, lineHeight: 0.92, clipPath: `inset(0 ${(1 - l2) * 100}% 0 0)` }}>
            SHOULDN'T GO <span style={{ color: C.alert }}>UNCONNECTED.</span>
          </div>
        </div>
      ) : (
        <AbsoluteFill style={{ opacity: 1 - out }}>
          <div style={{ position: "absolute", left: 110, top: 360 }}><Wordmark size={190} color={C.text} progress={wm} /></div>
          <div style={{ position: "absolute", left: 0, top: 590, height: 6, width: `${100 * ramp(f, M.wordmark, M.wordmark + 24, 0, 1, easeIO)}%`, background: C.alert }} />
          <div style={{ position: "absolute", left: 114, top: 640, font: `400 72px ${F.display}`, color: C.text, opacity: tag, clipPath: `inset(0 ${(1 - tag) * 100}% 0 0)` }}>
            FIND THE CRACK BEFORE THE COLLAPSE.
          </div>
          <div style={{ position: "absolute", left: 114, bottom: 50, font: `400 14px ${F.mono}`, color: C.text3, letterSpacing: "0.1em", opacity: ramp(f, M.tagline + 10, M.tagline + 24) }}>
            REAL APP FOOTAGE · SYNTHETIC DEMO DATA · SOLE MODEL: BHARATGEN PARAM 2 EMBEDDING · MAP DATA © OPENSTREETMAP CONTRIBUTORS (ODbL) · ORIGINAL SCORE
          </div>
        </AbsoluteFill>
      )}
      <Grain opacity={0.1} />
    </AbsoluteFill>
  );
};
