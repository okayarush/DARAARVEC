import { ReactNode, useEffect, useRef, useState } from "react";
import { Level, MODE_COLOR, MODE_SHORT, reduced, scriptShort } from "../api";
import { navOf } from "../nav";
import { HowItWorks } from "./help";

export function useAsync<T>(fn: () => Promise<T>, deps: any[]) {
  const [s, set] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    set((p) => ({ data: p.data, loading: true }));
    fn().then((data) => live && set({ data, loading: false }), (e) => live && set({ error: String(e.message || e), loading: false }));
    return () => { live = false; };
  }, [...deps, tick]);
  return { ...s, reload: () => setTick((t) => t + 1) };
}

export const Loading = ({ what = "Loading" }: { what?: string }) => (
  <div className="loading-block"><div>{what}</div><div className="scan" /></div>
);
/** Error with a plain explanation and a retry. The raw message stays visible for engineers. */
export const ErrorBox = ({ error, onRetry, hint }: { error: string; onRetry?: () => void; hint?: string }) => {
  const offline = /fetch|network|ECONN|502|503|504/i.test(error);
  return (
    <div className="error-block" role="alert">
      <div style={{ fontWeight: 700, marginBottom: 4 }}>⚠ {hint || (offline ? "Couldn’t reach the DaraarVec server." : "Something went wrong loading this.")}</div>
      <div style={{ opacity: .85 }}>{offline ? "Check that the backend is running (port 8000), then try again." : "Details: "}{!offline && error}</div>
      {offline && <div style={{ opacity: .6, marginTop: 4 }}>Details: {error}</div>}
      {onRetry && <button className="btn" style={{ marginTop: 10, borderColor: "var(--alert)", color: "var(--alert)" }} onClick={onRetry}>Try again ↻</button>}
    </div>
  );
};

export function Lvl({ l }: { l?: Level | string | null }) {
  if (!l) return <span className="lvl NA">N/A</span>;
  return <span className={`lvl ${l}`}>{l === "RED" ? "● " : ""}{l}</span>;
}

export function ModeChip({ m, full }: { m?: string | null; full?: boolean }) {
  if (!m) return <span className="chip" style={{ color: "var(--text-3)" }}>—</span>;
  return (
    <span className="chip" style={{ color: MODE_COLOR[m] }}>
      <span className="dot" style={{ background: MODE_COLOR[m], width: 6, height: 6 }} />
      {m}{full ? ` · ${MODE_SHORT[m]}` : ""}
    </span>
  );
}

export const Script = ({ s }: { s: string }) => (
  <span className="chip" title={`Script (deterministic Unicode ranges): ${s}`} style={{ color: "var(--text-2)" }}>{scriptShort(s)}</span>
);

const PROV_TEXT: Record<string, string> = {
  SYNTHETIC: "Demo data — hand-written fictional reports, not real citizens.",
  VERIFIED_HISTORICAL: "Real, publicly reported facts (Gujarat SIT findings). No historical citizen reports are claimed.",
  RETROSPECTIVE_EXPERIMENT: "Real AI (Param 2) and real scoring were run on the data shown — the numbers are genuinely computed, not mocked.",
  COUNTERFACTUAL: "‘What the system would have shown on this data.’ Not a claim that the collapse could have been prevented.",
  UPLOADED: "Records an officer uploaded in this session.",
};
export const Prov = ({ k }: { k: keyof typeof PROV_TEXT | string }) => (
  <span className={`prov ${k}`} title={PROV_TEXT[k]} aria-label={`${k.replace(/_/g, " ")}: ${PROV_TEXT[k]}`} tabIndex={0}>{k.replace(/_/g, " ")}</span>
);

/** Page header: breadcrumb (where am I) · title · plain “you’re looking at” (what is this) · optional how-it-works. */
export function PageHead({ route, n, section, title, what, sub, right, how }: {
  route?: string; n?: string; section?: string; title: ReactNode; what?: ReactNode; sub?: ReactNode; right?: ReactNode;
  how?: { steps: ReactNode[]; tech?: ReactNode };
}) {
  const nv = route ? navOf(route) : undefined;
  return (
    <>
      <div className="slabel">
        {nv ? <><span className="crumb-g">{nv.group}</span> / <b>{nv.n}</b> {nv.label}{section ? <span className="crumb-g"> · {section}</span> : null}</> : <><b>{n}</b> / {section}</>}
      </div>
      <div className="page-head">
        <div>
          <h1>{title}</h1>
          {what && <div className="page-what"><span className="k">What is this?</span><span>{what}</span></div>}
          {sub && <p className="sub">{sub}</p>}
        </div>
        <div className="row center wrap" style={{ justifyContent: "flex-end" }}>{right}</div>
      </div>
      {how && <HowItWorks paper steps={how.steps} tech={how.tech} />}
    </>
  );
}

/** Counts up to `value` with an expo ease. Encodes "this number was just computed". */
export function Counter({ value, decimals = 0, duration = 1100 }: { value: number; decimals?: number; duration?: number }) {
  const [v, setV] = useState(reduced() ? value : 0);
  const from = useRef(0);
  useEffect(() => {
    if (reduced()) { setV(value); return; }
    const start = performance.now(), a = from.current;
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / duration);
      const e = 1 - Math.pow(2, -10 * p);
      setV(a + (value - a) * (p === 1 ? 1 : e));
      if (p < 1) raf = requestAnimationFrame(tick); else from.current = value;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return <span className="tnum">{v.toFixed(decimals)}</span>;
}

export function Tip({ x, y, children }: { x: number; y: number; children: ReactNode }) {
  const left = Math.min(x + 14, window.innerWidth - 360);
  return <div className="tip" style={{ left, top: y + 14 }}>{children}</div>;
}

export function Drawer({ title, onClose, children, right }: { title: ReactNode; onClose: () => void; children: ReactNode; right?: ReactNode }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <>
      <div className="scrim noprint" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true">
        <div className="hd">
          <div style={{ flex: 1 }}>{title}</div>
          {right}
          <button className="x noprint" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <div className="bd">{children}</div>
      </aside>
    </>
  );
}

/** Timeline scrubber with play — shared by replay-driven views. */
export function Scrubber({ max, value, onChange, label, playing, setPlaying, marks }: {
  max: number; value: number; onChange: (v: number) => void; label: string;
  playing: boolean; setPlaying: (p: boolean) => void; marks?: { at: number; color: string; title: string }[];
}) {
  useEffect(() => {
    if (!playing) return;
    if (value >= max) { setPlaying(false); return; }
    const id = setTimeout(() => onChange(Math.min(max, value + 1)), 140);
    return () => clearTimeout(id);
  }, [playing, value, max]);
  return (
    <div className="scrub">
      <button className="play" onClick={() => { if (value >= max) onChange(0); setPlaying(!playing); }} aria-label={playing ? "Pause playback" : "Play through time"} title={playing ? "Pause" : "Play: watch reports arrive in order"}>
        {playing ? "❚❚" : "▶"}
      </button>
      <div style={{ position: "relative" }}>
        <input type="range" min={0} max={max} value={value} onChange={(e) => { setPlaying(false); onChange(+e.target.value); }} aria-label="Timeline: drag to move through time" title="Drag to move through time" />
        {marks?.map((m, i) => (
          <div key={i} title={m.title} style={{ position: "absolute", left: `calc(${(m.at / max) * 100}% - 1px)`, top: -2, width: 2, height: 6, background: m.color, pointerEvents: "none" }} />
        ))}
      </div>
      <div className="t">{label}</div>
    </div>
  );
}
