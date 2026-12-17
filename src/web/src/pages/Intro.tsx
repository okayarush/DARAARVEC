import { useEffect, useMemo, useRef, useState } from "react";
import { api, MODE_HEX, MODE_SHORT, reduced, scriptShort } from "../api";
import "./intro.css";

/* Seeded RNG so the crack is the same every visit (a fingerprint, not noise). */
function rng(seed: number) {
  return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
type P = [number, number];
/** Midpoint displacement: recursive, displacement halves at each level → a fractal fracture line. */
function fracture(a: P, b: P, depth: number, rough: number, r: () => number): P[] {
  if (depth === 0) return [a, b];
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
  const off = (r() - 0.5) * rough * len;
  const m: P = [mx - (dy / len) * off, my + (dx / len) * off];
  const L = fracture(a, m, depth - 1, rough, r), R = fracture(m, b, depth - 1, rough, r);
  return [...L.slice(0, -1), ...R];
}
const toPath = (pts: P[]) => "M" + pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("L");

const ANCHOR_POS: Record<string, P> = { F1: [0.14, 0.38], F2: [0.3, 0.2], F3: [0.43, 0.44], F4: [0.75, 0.25], F5: [0.72, 0.56], N0: [0.88, 0.8] };

export default function Intro({ onEnter, onSkipTour }: { onEnter: () => void; onSkipTour: () => void }) {
  const [phase, setPhase] = useState(reduced() ? 4 : 0); // 0 title · 1 crack · 2 void · 3 converge · 4 done
  const [frags, setFrags] = useState<any[]>([]);
  const [vw, setVw] = useState({ w: window.innerWidth, h: window.innerHeight });
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const f = () => setVw({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener("resize", f);
    return () => window.removeEventListener("resize", f);
  }, []);
  useEffect(() => {
    api.evaluation().then((ev) => {
      const tau = ev.confusion_zone.tau;
      const cz = new Map<string, any>(ev.confusion_zone.points.filter((p: any) => p.kind !== "anchor").map((p: any) => [p.id, p]));
      const pts = ev.simulator_pca.points.filter((p: any) => p.kind === "report" && cz.has(p.id));
      // a deterministic, language-diverse sample of real fixture reports
      const r = rng(17);
      const byLang: Record<string, any[]> = {};
      pts.forEach((p: any) => (byLang[p.language] ||= []).push(p));
      const picked: any[] = [];
      for (let round = 0; picked.length < 84 && round < 30; round++)
        for (const l of Object.keys(byLang).sort()) if (byLang[l][round]) picked.push(byLang[l][round]);
      setFrags(picked.slice(0, 84).map((p, i) => {
        const c = cz.get(p.id);
        const pred = c.margin > tau ? c.nearest_failure_mode : "N0";
        return { ...p, pred, margin: c.margin, sx: r(), sy: r(), jx: (r() - 0.5), jy: (r() - 0.5), i, rot: (r() - 0.5) * 8 };
      }));
    }).catch(() => setFrags([]));
  }, []);
  useEffect(() => {
    if (phase >= 4) return;
    const t = [900, 2500, 1500, 3400][phase];
    const id = setTimeout(() => setPhase((p) => p + 1), t);
    return () => clearTimeout(id);
  }, [phase]);

  const { main, branches, mid } = useMemo(() => {
    const r = rng(1903);
    const { w, h } = vw;
    const main = fracture([w * 0.63, -10], [w * 0.36, h + 10], 8, 0.34, r);
    const branches: P[][] = [];
    for (let k = 0; k < 7; k++) {
      const i = Math.floor(main.length * (0.12 + r() * 0.76));
      const s = main[i];
      const ang = (r() > 0.5 ? 0 : Math.PI) + (r() - 0.5) * 1.1;
      const L = 60 + r() * 220;
      branches.push(fracture(s, [s[0] + Math.cos(ang) * L, s[1] + Math.sin(ang) * L * 0.6], 5, 0.45, r));
    }
    return { main, branches, mid: main[Math.floor(main.length / 2)] };
  }, [vw]);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    frags.forEach((f) => (c[f.pred] = (c[f.pred] || 0) + 1));
    return c;
  }, [frags]);
  const langs = new Set(frags.map((f) => f.language)).size;

  const fragStyle = (f: any): React.CSSProperties => {
    const { w, h } = vw;
    if (phase < 3) {
      return { transform: `translate(${f.sx * (w - 260) + 20}px, ${f.sy * (h - 140) + 70}px) rotate(${f.rot}deg)`, opacity: phase >= 2 ? 1 : 0,
        transitionDelay: `${f.i * 9}ms` };
    }
    const [ax, ay] = ANCHOR_POS[f.pred];
    const spread = 26 + Math.max(0, 0.9 - Math.abs(f.margin)) * 46; // weaker margin → sits further from the anchor
    return { transform: `translate(${ax * w + f.jx * spread * 2}px, ${ay * h + f.jy * spread * 1.4}px) rotate(0deg)`, opacity: 1,
      transitionDelay: `${(f.i % 28) * 22}ms` };
  };

  return (
    <div className={`intro ph${phase}`} ref={box}>
      <svg className="crack" width={vw.w} height={vw.h} aria-hidden>
        <defs>
          <filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6" /></filter>
        </defs>
        <path className="crack-glow" d={toPath(main)} />
        <path className="crack-main" d={toPath(main)} pathLength={1} />
        {branches.map((b, i) => <path key={i} className="crack-branch" d={toPath(b)} pathLength={1} style={{ animationDelay: `${1.0 + i * 0.13}s` }} />)}
      </svg>

      <div className="void" style={{ clipPath: phase >= 2 ? `circle(150% at ${mid[0]}px ${mid[1]}px)` : `circle(0px at ${mid[0]}px ${mid[1]}px)` }}>
        <div className="void-grid" />
        {phase >= 3 && Object.entries(ANCHOR_POS).map(([m, [x, y]]) => (
          <div key={m} className="anchor" style={{ left: x * vw.w, top: y * vw.h, color: MODE_HEX[m] }}>
            <div className="ring" />
            <div className="lab"><b>{m}</b> {MODE_SHORT[m]}<span>{counts[m] || 0}</span></div>
          </div>
        ))}
        {frags.map((f) => (
          <div key={f.id} className={`frag ${phase >= 3 ? "landed" : ""}`} style={fragStyle(f)}>
            <span className="dot" style={{ background: phase >= 3 ? MODE_HEX[f.pred] : "var(--text-2)" }} />
            <span className="ft">{f.text.length > 46 ? f.text.slice(0, 44) + "…" : f.text}</span>
            <span className="fl">{f.language}</span>
          </div>
        ))}
        <div className={`void-cap ${phase >= 2 ? "in" : ""}`}>
          {phase < 3 ? (
            <><span className="mono up">01 / Collect</span><h2 className="display">{frags.length} citizen reports.<br />{langs} languages.<br />No shared words.</h2>
              <p>Each line is a (demo) citizen complaint, written the way people actually write — in their own language and script.</p></>
          ) : (
            <><span className="mono up">02 / Connect</span><h2 className="display">One engineering<br />vocabulary.</h2>
              <p>Each dot is a report. The AI understood its <b>meaning</b> — not its words — and moved it to the kind of structural problem it describes.
                Grey dots were recognised as ordinary complaints. Demo reports, real AI.</p></>
          )}
        </div>
      </div>

      <section className="title">
        <div className="mono up kicker">/ Cross-lingual infrastructure intelligence</div>
        <h1 className="display brandmark">{"DARAARVEC".split("").map((c, i) => <span key={i} style={{ animationDelay: `${i * 45}ms` }}>{c}</span>)}<i className="slash" /></h1>
        <div className="claim display">
          <span>The</span> <span className="hot">crack</span><br /><span>is a</span> <span>signal.</span>
        </div>
        <p className="lede">दरार · તિરાડ · daraar — <em>crack</em>. India doesn’t have a shortage of warnings. It has a shortage of systems that connect them.</p>
      </section>
      <ol className="steps mono">
        {["Collect", "Connect", "Analyse", "Anticipate", "Act"].map((s, i) => (
          <li key={s} className={phase >= Math.min(4, i) ? "on" : ""}><b>0{i + 1}</b>{s.toUpperCase()}</li>
        ))}
        <li className="coord">22.8173° N<br />70.8378° E<br /><span>MORBI · JHULTO PUL</span></li>
      </ol>

      <div className="intro-foot">
        <button className="btn hot" onClick={onEnter}>Enter &amp; take the 1-minute tour <span className="arr">→</span></button>
        <button className="btn ghost-skip" onClick={onSkipTour} title="Go straight to the Command Centre (you can start the tour later from Help)">Skip tour</button>
        {phase < 4 && <button className="btn ghost-skip" onClick={() => setPhase(4)} title="Jump to the end of the animation">Skip animation</button>}
        <span className="mono up dim small" title="Param 2 turns sentences into meaning-numbers. No chatbot (LLM) generates any text.">One AI model (BharatGen Param 2) · no chatbots · nothing generated</span>
      </div>
    </div>
  );
}

