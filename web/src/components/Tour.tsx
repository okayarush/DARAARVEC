import { ReactNode, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, MODE_HEX, MODE_SHORT, reduced } from "../api";
import { toast } from "./toast";
import "./tour.css";

export const TOUR_KEY = "dv.tour.v1";

type Step = { target?: string; kicker: string; title: string; body: ReactNode; demo?: (p: { ctx: Ctx; next: () => void }) => ReactNode };

/* ================================================================ step demos (interactive, not paragraphs) */

/** 1 · three languages, one incident */
function ConnectDemo() {
  const [on, setOn] = useState(false);
  const chips = [
    { t: "પુલ ખૂબ હલે છે", l: "Gujarati" },
    { t: "पुल ज़ोर से हिल रहा है", l: "Hindi" },
    { t: "the bridge is swaying a lot", l: "English" },
  ];
  return (
    <div className="td">
      <div className={`td-connect ${on ? "on" : ""}`}>
        {chips.map((c, i) => (
          <div key={i} className="td-chip" style={{ ["--i" as any]: i }}><span className="indic">{c.t}</span><small>{c.l}</small></div>
        ))}
        <div className="td-incident">
          <b>1 incident</b><span>3 people · 3 languages</span><span style={{ color: MODE_HEX.F4 }}>● F4 · {MODE_SHORT.F4}</span>
        </div>
      </div>
      <button className="btn hot" onClick={() => setOn((v) => !v)}>{on ? "↺ Separate them again" : "Connect them →"}</button>
      <div className="td-note">{on ? "Different words, same meaning — so DaraarVec treats them as one warning backed by three people." : "Three citizens, three languages, no shared words. Would a keyword search connect them?"}</div>
    </div>
  );
}

/** 2 · a report travelling through the pipeline */
function PipelineDemo() {
  const [st, setSt] = useState(-1);
  const stages = ["Checked", "Read by Param 2", "Sorted"];
  useEffect(() => {
    if (st < 0 || st >= 3) return;
    const id = setTimeout(() => setSt((s) => s + 1), reduced() ? 50 : 750);
    return () => clearTimeout(id);
  }, [st]);
  return (
    <div className="td">
      <div className="td-row mono">AA-2022-00417 · 29 Oct 18:40 · <span className="indic">“पुल पर सैकड़ों लोग, पूरा पुल झूल रहा है”</span></div>
      <div className="td-pipe">
        {stages.map((s, i) => <div key={s} className={`td-stage ${st > i ? "done" : st === i ? "on" : ""}`}><b>0{i + 1}</b>{s}</div>)}
      </div>
      <div className="td-lanes">
        {["Structural", "Near-miss", "Routine"].map((l, i) => <div key={l} className={`td-lane ${st >= 3 && i === 0 ? "hit" : ""}`}>{l}{st >= 3 && i === 0 && <span className="td-drop">● report</span>}</div>)}
      </div>
      <button className="btn hot" onClick={() => setSt(0)} disabled={st >= 0 && st < 3}>{st >= 3 ? "↺ Send another" : st >= 0 ? "Processing…" : "Send a report through →"}</button>
      <div className="td-note">Broken rows (no text, bad date) are set aside and listed — never silently dropped. Routine complaints keep their normal 21-day queue.</div>
    </div>
  );
}

/** 3 · live: two languages land on the same failure type; a routine one is rejected */
const LIVE = [
  { text: "पुल पर सैकड़ों लोग, पूरा पुल ज़ोर से झूल रहा है", lang: "Hindi" },
  { text: "hundreds of people on the bridge and the whole bridge is swinging badly", lang: "English" },
  { text: "પુલ ના ગેટ પાસે કચરો અને સ્ટ્રીટ લાઈટ બંધ", lang: "Gujarati" },
];
function LanguageDemo() {
  const [res, setRes] = useState<(any | null)[]>([null, null, null]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const run = async () => {
    setBusy(true); setErr(null); setRes([null, null, null]);
    try {
      for (let i = 0; i < LIVE.length; i++) {
        const r = await api.score(LIVE[i].text);
        setRes((p) => p.map((x, j) => (j === i ? r : x)));
      }
    } catch (e: any) { setErr(String(e.message || e)); } finally { setBusy(false); }
  };
  return (
    <div className="td">
      {LIVE.map((l, i) => {
        const r = res[i];
        const struct = r?.classification === "Structural Risk";
        return (
          <div key={i} className="td-live">
            <span className="indic">{l.text}</span>
            <small>{l.lang}</small>
            <span className="td-res">
              {r ? (struct
                ? <b style={{ color: MODE_HEX[r.failure_mode] }}>● {r.failure_mode} · {MODE_SHORT[r.failure_mode]}</b>
                : <b style={{ color: "var(--text-3)" }}>○ Ordinary complaint</b>)
                : busy ? <span className="td-spin">reading…</span> : <span className="dim">—</span>}
            </span>
          </div>
        );
      })}
      <button className={`btn hot ${busy ? "busy" : ""}`} onClick={run}>{busy ? "Asking Param 2" : res[0] ? "↺ Run again" : "Score these live →"}</button>
      {err ? <div className="td-note err">Couldn’t reach the model ({err}). What you would see: the Hindi and English reports both land on <b>F4 · Overloading</b>; the Gujarati one about litter is recognised as an ordinary complaint.</div>
        : <div className="td-note">This is a real call to the AI. It compares <i>meaning</i>, so the Hindi and English sentences land on the same failure type, while the Gujarati complaint about litter is set aside as routine.</div>}
    </div>
  );
}

/** 4 · reports joining into an incident over time */
function GenealogyDemo() {
  const [t, setT] = useState(reduced() ? 6 : 2);
  const nodes = [
    { x: 30, y: 60, l: "GU", at: 0 }, { x: 80, y: 30, l: "HI", at: 1 }, { x: 95, y: 88, l: "EN", at: 2 },
    { x: 150, y: 50, l: "HI", at: 3 }, { x: 205, y: 80, l: "GU", at: 4 }, { x: 235, y: 32, l: "HI·", at: 5 },
  ];
  const edges: [number, number, "x" | "e"][] = [[0, 1, "x"], [1, 2, "x"], [0, 2, "x"], [2, 3, "x"], [3, 4, "x"], [3, 5, "e"], [1, 3, "x"]];
  return (
    <div className="td">
      <svg viewBox="0 0 270 120" className="td-gen" role="img" aria-label="Reports joining into one incident over time">
        {edges.map(([a, b, k], i) => nodes[a].at < t && nodes[b].at < t && (
          <line key={i} x1={nodes[a].x} y1={nodes[a].y} x2={nodes[b].x} y2={nodes[b].y} className={k === "e" ? "echo" : "cross"} />
        ))}
        {nodes.map((n, i) => n.at < t && (
          <g key={i} className="nd"><circle cx={n.x} cy={n.y} r={9} /><text x={n.x} y={n.y + 3}>{n.l.replace("·", "")}</text></g>
        ))}
      </svg>
      <label className="td-slider">
        <span>Time →</span>
        <input type="range" min={1} max={6} value={t} onChange={(e) => setT(+e.target.value)} aria-label="Move time forward" />
        <span className="mono">{t} report{t > 1 ? "s" : ""}</span>
      </label>
      <div className="legend"><span><i style={{ width: 18, height: 2, background: "var(--alert)" }} />same problem, different language</span><span><i style={{ width: 18, borderTop: "2px dashed var(--text-2)" }} />echo (same thing retold)</span></div>
      <div className="td-note">Drag time forward. Each new report joins the incident it describes. Echoes are linked but <b>don’t</b> add extra weight.</div>
    </div>
  );
}

/** 5 · the real alert arithmetic, made tangible */
function PressureDemo() {
  type R = { age: number; cl: number };
  const [rs, setRs] = useState<R[]>([]);
  const beta = 0.3, s = 0.85;
  const counts: Record<number, number> = {};
  rs.forEach((r) => (counts[r.cl] = (counts[r.cl] || 0) + 1));
  const P = 1 - Math.exp(rs.filter((r) => r.age <= 96).reduce((acc, r) => acc + Math.log1p(-beta * s * Math.pow(0.5, r.age / 24)) / Math.sqrt(counts[r.cl]), 0));
  const lvl = P >= 0.65 ? "RED" : P >= 0.35 ? "AMBER" : "GREEN";
  const nextCl = rs.length ? Math.max(...rs.map((r) => r.cl)) + 1 : 0;
  return (
    <div className="td">
      <div className="td-meter">
        <div className="meter" style={{ color: lvl === "RED" ? "var(--alert)" : lvl === "AMBER" ? "var(--signal)" : "var(--ok)" }}>
          <div className="fill" style={{ width: `${P * 100}%` }} />
          <div className="tick" style={{ left: "35%" }} /><div className="tick" style={{ left: "65%" }} />
        </div>
        <div className="meter-l"><span>0</span><span style={{ marginLeft: "26%" }}>Amber 0.35</span><span>Red 0.65</span><span>1</span></div>
        <div className="td-pv"><span className={`lvl ${lvl}`}>{lvl}</span><b className="tnum">{P.toFixed(2)}</b><span>warning pressure from {rs.length} report{rs.length === 1 ? "" : "s"}</span></div>
      </div>
      <div className="td-btns">
        <button className="btn hot" onClick={() => setRs((r) => [...r, { age: 0, cl: nextCl }])}>+ Independent report</button>
        <button className="btn" disabled={!rs.length} onClick={() => setRs((r) => [...r, { age: 0, cl: r[r.length - 1].cl }])}>+ Echo (re-post)</button>
        <button className="btn" disabled={!rs.length} onClick={() => setRs((r) => r.map((x) => ({ ...x, age: x.age + 24 })))}>Wait 24 h</button>
        <button className="btn" disabled={!rs.length} onClick={() => setRs([])}>Reset</button>
      </div>
      <div className="td-note">
        {rs.length === 0 ? "Try it: add one report. Can a single worried citizen trigger an alert?"
          : rs.length === 1 ? "One report alone can never reach AMBER — by design. Add another independent one."
          : lvl === "RED" ? "Several independent people agree → RED: escalate to engineers. Now try waiting — old evidence fades by half every 24 h."
          : "Independent reports add up fast; echoes of the same report count for much less."}
        <span className="dim"> Illustrative, using the real formula (each report ≤ 0.30, 24 h half-life).</span>
      </div>
    </div>
  );
}

/** 6 · the officer’s path */
function ActDemo({ ctx, next }: { ctx: Ctx; next: () => void }) {
  const path: [string, string, string][] = [
    ["command", "Pick a RED asset", "Command Centre"],
    ["fingerprint", "See what is failing", "Failure Fingerprint"],
    ["genealogy", "Check who reported it", "Incident Genealogy"],
    ["inspection", "Print the checklist", "Inspection Brief"],
    ["triage", "Escalate to PWD", "Batch Triage"],
  ];
  return (
    <div className="td">
      <ol className="td-path">
        {path.map(([r, a, m], i) => <li key={r}><b>0{i + 1}</b><span>{a}<small>{m}</small></span></li>)}
      </ol>
      <button className="btn hot" onClick={() => { next(); ctx.go("fingerprint", ctx.bid, ctx.aid); toast("Tour complete", "You’re now investigating the top asset. Press Help (top right) any time for the glossary or to replay the tour.", "ok"); }}>
        Investigate the top asset now →
      </button>
      <div className="td-note">Every screen has a <b>“What is this?”</b> line, <span className="td-i">i</span> icons for any term, and a “What next?” strip at the bottom.</div>
    </div>
  );
}

const STEPS: Step[] = [
  { target: "head", kicker: "01 · What DaraarVec does", title: "It connects warnings people already give.",
    body: "Citizens complain about bridges and buildings every day — in different languages, to different offices. DaraarVec spots when they describe the same danger.", demo: () => <ConnectDemo /> },
  { target: "kpis", kicker: "02 · How reports enter", title: "Upload a grievance export. It sorts itself.",
    body: "An officer uploads the complaints file from the existing grievance portal (or loads the sample) in Batch Triage. Each row is checked, read, and placed in a lane.", demo: () => <PipelineDemo /> },
  { target: "nav-lab", kicker: "03 · How languages are understood", title: "Meaning, not keywords.",
    body: "One AI model (Param 2) turns each sentence into meaning-numbers. Sentences that mean the same thing get similar numbers — whatever the language or script.", demo: () => <LanguageDemo /> },
  { target: "incidents", kicker: "04 · How reports become incidents", title: "Scattered reports, one growing incident.",
    body: "Reports about the same physical problem are linked, even across languages, so ten people describing one crack count as one incident with ten witnesses.", demo: () => <GenealogyDemo /> },
  { target: "drift", kicker: "05 · How risk alerts are generated", title: "No single report can raise the alarm.",
    body: "Each asset has a warning pressure from 0 to 1. Independent reports push it up; time makes it fade. AMBER and RED are reached only when evidence agrees.", demo: () => <PressureDemo /> },
  { target: "incidents", kicker: "06 · How an officer acts", title: "From alert to inspection order in five clicks.",
    body: "Pick the asset, check what is failing and who reported it, print the engineer’s checklist, and escalate. Every decision is logged and can be rewound.", demo: (p) => <ActDemo {...p} /> },
];

/* ================================================================ spotlight shell */
export default function Tour({ ctx, onClose }: { ctx: Ctx; onClose: () => void }) {
  const [i, setI] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const card = useRef<HTMLDivElement>(null);
  const step = STEPS[i];
  const next = useCallback(() => (i < STEPS.length - 1 ? setI(i + 1) : onClose()), [i, onClose]);
  const prev = useCallback(() => setI((x) => Math.max(0, x - 1)), []);

  const measure = useCallback(() => {
    const el = step.target ? document.querySelector(`[data-tour="${step.target}"]`) : null;
    setRect(el ? el.getBoundingClientRect() : null);
  }, [step]);
  useLayoutEffect(() => {
    const el = step.target ? document.querySelector(`[data-tour="${step.target}"]`) : null;
    el?.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
    measure();
    const t = setTimeout(measure, 420);   // after smooth scroll / page fonts settle
    card.current?.focus();
    return () => clearTimeout(t);
  }, [i, measure]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT") return;
      if (e.key === "Escape") onClose(); else if (e.key === "ArrowRight") next(); else if (e.key === "ArrowLeft") prev();
    };
    window.addEventListener("keydown", k); window.addEventListener("resize", measure);
    document.querySelector(".main")?.addEventListener("scroll", measure);
    return () => { window.removeEventListener("keydown", k); window.removeEventListener("resize", measure); document.querySelector(".main")?.removeEventListener("scroll", measure); };
  }, [next, prev, onClose, measure]);

  // card placement: beside the target if there is room, otherwise below/above, otherwise centred
  const W = 440, vw = window.innerWidth, vh = window.innerHeight, pad = 10;
  const ch = card.current?.offsetHeight || 460;
  let pos: React.CSSProperties = { left: (vw - W) / 2, top: Math.max(16, (vh - ch) / 2) };
  if (rect) {
    const clampT = (t: number) => Math.max(16, Math.min(t, vh - ch - 16));
    if (rect.right + pad + 16 + W < vw) pos = { left: rect.right + pad + 16, top: clampT(rect.top) };
    else if (rect.left - pad - 16 - W > 0) pos = { left: rect.left - pad - 16 - W, top: clampT(rect.top) };
    else if (rect.bottom + pad + 16 + ch < vh) pos = { left: Math.max(16, Math.min(rect.left, vw - W - 16)), top: rect.bottom + pad + 16 };
    else if (rect.top - pad - 16 - ch > 0) pos = { left: Math.max(16, Math.min(rect.left, vw - W - 16)), top: rect.top - pad - 16 - ch };
  }

  return (
    <div className="tour" role="dialog" aria-modal="true" aria-labelledby="tour-title">
      {rect ? <div className="tour-spot" style={{ left: rect.left - pad, top: rect.top - pad, width: rect.width + pad * 2, height: rect.height + pad * 2 }} />
        : <div className="tour-scrim" />}
      <div className="tour-card" ref={card} tabIndex={-1} style={{ ...pos, width: W }} key={i}>
        <div className="tour-k">{step.kicker}<span>{i + 1} / {STEPS.length}</span></div>
        <h2 id="tour-title">{step.title}</h2>
        <p>{step.body}</p>
        {step.demo?.({ ctx, next })}
        <div className="tour-nav">
          <button className="tour-skip" onClick={onClose}>Skip tour</button>
          <div className="tour-dots" role="tablist" aria-label="Tour steps">
            {STEPS.map((s, j) => <button key={j} role="tab" aria-selected={j === i} aria-label={`Step ${j + 1}: ${s.kicker}`} className={j === i ? "on" : j < i ? "done" : ""} onClick={() => setI(j)} />)}
          </div>
          {i > 0 && <button className="btn" onClick={prev}>← Back</button>}
          <button className="btn solid" onClick={next}>{i === STEPS.length - 1 ? "Finish" : "Next →"}</button>
        </div>
        <div className="tour-keys">Use <kbd className="kbd">←</kbd> <kbd className="kbd">→</kbd> to move · <kbd className="kbd">Esc</kbd> to close · replay any time from Help</div>
      </div>
    </div>
  );
}
