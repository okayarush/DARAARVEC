import { useEffect, useMemo, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, MODES, reduced } from "../api";
import { ErrorBox, Loading, Lvl, PageHead, Prov, Scrubber, useAsync } from "../components/ui";
import { Empty, Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { LEVEL_WORDS } from "../nav";

export default function Fingerprint({ ctx }: { ctx: Ctx }) {
  const a = useAsync(() => (ctx.aid ? api.asset(ctx.bid, ctx.aid) : Promise.resolve(null)), [ctx.bid, ctx.aid]);
  if (a.loading && !a.data) return <div className="page"><Loading what="Computing fingerprint" /></div>;
  if (a.error) return <div className="page"><ErrorBox error={a.error} onRetry={a.reload} /></div>;
  if (!a.data) return <div className="page"><FPEmpty ctx={ctx} none /></div>;
  return <FPView d={a.data} ctx={ctx} />;
}

const FPEmpty = ({ ctx, none }: { ctx: Ctx; none?: boolean }) => (
  <>
    <PageHead route="fingerprint" title={<>Five mechanisms. <em>Five</em> trajectories.</>}
      what="Which kind of structural failure is building up for one asset, and how fast." />
    <Empty paper title={none ? "No asset selected" : "No structural warnings for this asset yet — that’s good news"}
      body={none ? "Choose an asset from the ‘Asset’ menu in the top bar, or pick one in the Command Centre." : "None of this asset’s reports describe a structural problem, so there is no fingerprint to draw. Pick a RED or AMBER asset from the top bar or the Command Centre."}
      action={<button className="btn solid" onClick={() => ctx.go("command")}>Pick an asset in Command Centre →</button>} />
  </>
);

function FPView({ d, ctx }: { d: any; ctx: Ctx }) {
  const hourly: any[] = d.hourly.filter((h: any) => h.fingerprint);
  const N = hourly.length;
  const [i, setI] = useState(N - 1);
  const [playing, setPlaying] = useState(false);
  const [strata, setStrata] = useState(false);
  const cur = hourly[Math.max(0, Math.min(N - 1, i))];
  const stepH = N > 1 ? hourly[1].hours - hourly[0].hours : 1;
  const ghost = hourly[Math.max(0, i - Math.round(24 / stepH))];
  const vel = useMemo(() => { if (!cur) return null; // last causal state at or before this hour
    const tl = d.asset.timeline; let v = null as any;
    for (const s of tl) if (+new Date(s.t) <= +new Date(cur.t)) v = s; return v;
  }, [cur, d]);
  if (!N) return <div className="page"><FPEmpty ctx={ctx} /></div>;
  const top = [...cur.fingerprint].sort((a: any, b: any) => b.pressure - a.pressure)[0];
  return (
    <div className="page">
      <PageHead route="fingerprint"
        title={<>Five mechanisms. <em>Five</em> trajectories.</>}
        what={<>Which kind of structural failure is building up for <b>{d.asset.asset_id}</b>, and how fast. Right now the strongest signal is <b style={{ color: MODE_HEX[top.mode] }}>{top.mode} · {MODE_SHORT[top.mode]}</b>, and the asset is <b>{cur.asset_alert_level}</b> ({LEVEL_WORDS[cur.asset_alert_level]}).</>}
        how={{ steps: [
          <>Every structural report adds <Term k="pressure">warning pressure</Term> to the failure type it describes. Older reports fade by half every 24 h.</>,
          <>Several <Term k="independent">independent</Term> people count for more than one person repeating themselves.</>,
          <>The radar shows all five types at once — the further a spoke reaches, the more evidence for that kind of failure.</>,
          <>The ribbon at the bottom shows the same pressure over time. Drag the slider or click the ribbon to see any past hour.</>,
        ], tech: <>Each failure mode carries its own Corroborated Pressure along its own direction in Param 2 space (no averaged collapse axis). P = 1 − Π(1 − β·sⱼ·2^(−Δt/24h))^(1/√kⱼ), β = 0.30. Velocity: rolling 24 h OLS slope; RED also if velocity &gt; θ = {d.params.theta_velocity}/h with ≥ 2 modes active.</> }}
        right={<><Lvl l={cur.asset_alert_level} /><Prov k={d.synthetic ? "SYNTHETIC" : "UPLOADED"} /><Prov k="RETROSPECTIVE_EXPERIMENT" /></>} />
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 0.9fr) minmax(0, 1.1fr)", gap: 14 }}>
        <div className="console void ticks">
          <div className="hd"><b><Term k="fingerprint">Fingerprint</Term></b> · {d.asset.asset_id}<span style={{ flex: 1 }} /><span className="mono">as of {fmtT(cur.t)} IST</span></div>
          <SectionHint>Each spoke is one way a structure fails. The further the orange shape reaches along a spoke, the more evidence for that kind of failure.</SectionHint>
          <Radar fp={cur.fingerprint} ghost={ghost?.fingerprint} />
          <div className="legend" style={{ padding: "0 14px 12px", lineHeight: 1.6 }}>
            <span>━ solid: evidence now</span><span>▨ hatched: what remains if the single strongest report is removed</span><span>┄ outline: 24 h earlier</span><span>ticks: independent reports</span>
          </div>
        </div>
        <div className="col">
          <div className="console">
            <div className="hd"><b>Evidence by failure type</b> at this hour</div>
            <SectionHint>Read across a row: how much pressure, from how many reports, how many independent people, and whether it’s rising.</SectionHint>
            <table className="t">
              <thead><tr><th>Failure type<Info k="modes" /></th><th className="mono">Pressure<Info k="pressure" /></th><th>Range<Info k="band" /></th><th>Reports<Info text="Structural reports for this type. +n = near-misses that almost counted." /></th><th>Indep.<Info k="independent" /></th><th>Rising?<Info k="slope" /></th><th>Evidence<Info text={<><b>CORROBORATED</b>: several independent people agree. <b>THIN</b>: only one or two independent reports so far.</>} /></th></tr></thead>
              <tbody>{cur.fingerprint.map((f: any) => (
                <tr key={f.mode}>
                  <td><span className="mono" style={{ color: MODE_HEX[f.mode] }}>{f.mode}</span> <span className="dim" style={{ fontSize: 11 }}>{MODE_SHORT[f.mode]}</span></td>
                  <td className="mono" style={{ fontWeight: 700 }}>{f2(f.pressure)}</td>
                  <td className="mono dim" style={{ whiteSpace: "nowrap" }}>{f2(f.band_low)}–{f2(f.pressure)}</td>
                  <td className="mono">{f.n_reports}{f.near_miss_sightings ? <span className="sig"> +{f.near_miss_sightings}</span> : ""}</td>
                  <td className="mono">{f.n_independent}</td>
                  <td className="mono" style={{ fontSize: 11 }} title={f.slope_status}>{f.slope_per_h == null ? <span className="dim">too few reports</span> : <>{f.slope_per_h > 0.0005 ? "↑ " : f.slope_per_h < -0.0005 ? "↓ " : "→ "}{(f.slope_per_h > 0 ? "+" : "") + f.slope_per_h.toFixed(4)}/h</>}</td>
                  <td><span className="chip" style={{ color: f.evidence === "CORROBORATED" ? "var(--alert)" : f.evidence === "THIN" ? "var(--signal)" : "var(--text-3)" }}>{f.evidence}</span></td>
                </tr>))}</tbody>
            </table>
          </div>
          <div className="console">
            <div className="hd"><b>Asset state</b> at this moment<Info k="causal" /></div>
            <div className="row" style={{ gap: 0 }}>
              <div className="kpi" style={{ flex: 1.3 }}><span className="k">Warning pressure<Info k="pressure" /></span><span className="v" style={{ color: cur.pressure >= 0.65 ? "var(--alert)" : cur.pressure >= 0.35 ? "var(--signal)" : "var(--text)" }}>{f2(cur.pressure)}</span>
                <div className="meter" style={{ color: cur.pressure >= 0.65 ? "var(--alert)" : cur.pressure >= 0.35 ? "var(--signal)" : "var(--ok)", marginTop: 6 }}>
                  <div className="fill" style={{ width: `${Math.min(1, cur.pressure) * 100}%` }} /><div className="tick" style={{ left: "35%" }} /><div className="tick" style={{ left: "65%" }} /></div>
                <div className="meter-l"><span>green</span><span>amber 0.35</span><span>red 0.65</span></div></div>
              <div className="kpi"><span className="k"><Term k="drift">Drift velocity</Term></span><span className="v">{vel ? (vel.velocity >= 0 ? "+" : "") + (vel.velocity * 100).toFixed(2) : "—"}</span><span className="s">{vel ? (vel.velocity > 0.0005 ? "rising" : vel.velocity < -0.0005 ? "falling" : "steady") : ""} · points per 100 h</span></div>
              <div className="kpi"><span className="k">Reports seen</span><span className="v">{cur.n_seen}</span><span className="s">of {d.asset.n_reports} so far</span></div>
            </div>
          </div>
          <TechDetails paper label="Method notes & caveats"><div>{d.caveat}</div><div style={{ marginTop: 6 }}>θ (speed limit) = {d.params.theta_velocity}/h. Drift velocity shown ×100.</div></TechDetails>
        </div>
      </div>
      <div className="console void" style={{ marginTop: 14 }}>
        <div className="hd"><b><Term k="drift">Collapse drift</Term></b> · warning pressure over time<span style={{ flex: 1 }} />
          <button className="btn" aria-pressed={strata} onClick={() => setStrata(!strata)} title={strata ? "Show one combined line" : "Show one band per failure type"}>{strata ? "Show combined" : "Split by failure type"}</button></div>
        <SectionHint>Taller and more orange = stronger warning. Dashed lines mark the <span style={{ color: "var(--signal)" }}>AMBER</span> and <span style={{ color: "var(--alert)" }}>RED</span> levels. <b>Click the ribbon</b> or drag the slider to jump to any hour — the panels above update.</SectionHint>
        <Ribbon hourly={hourly} i={i} strata={strata} onPick={setI} />
        <Scrubber max={N - 1} value={i} onChange={setI} playing={playing} setPlaying={setPlaying} label={`${fmtT(cur.t)} IST`} />
      </div>
      <NextStep items={[
        { label: "Who reported it?", why: "See how the individual reports connect into incidents.", onClick: () => ctx.go("genealogy") },
        { label: "Print the inspection brief", why: "A checklist for engineers, focused on the strongest failure types.", onClick: () => ctx.go("inspection") },
        { label: "What almost triggered?", why: "Reports just below the alert line for this batch.", onClick: () => ctx.go("nearmiss") },
      ]} />
    </div>
  );
}

export function Radar({ fp, ghost }: { fp: any[]; ghost?: any[] }) {
  const S = 420, c = S / 2, R = 150;
  const ang = (k: number) => -Math.PI / 2 + (k * 2 * Math.PI) / 5;
  const pt = (k: number, v: number) => [c + Math.cos(ang(k)) * R * v, c + Math.sin(ang(k)) * R * v];
  const poly = (vals: number[]) => vals.map((v, k) => pt(k, Math.max(0.02, v)).join(",")).join(" ");
  const p = fp.map((f) => f.pressure), lo = fp.map((f) => f.band_low);
  return (
    <svg viewBox={`-70 -8 ${S + 140} ${S + 16}`} style={{ width: "100%", maxHeight: 470, display: "block" }} role="img" aria-label="Radar of warning pressure for each of the five failure types">
      <defs>
        <pattern id="rh" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="#ff4b00" strokeWidth="1.2" strokeOpacity=".55" /></pattern>
        <radialGradient id="rg"><stop offset="0" stopColor="#ff4b00" stopOpacity=".55" /><stop offset="1" stopColor="#ff4b00" stopOpacity=".12" /></radialGradient>
      </defs>
      {[0.2, 0.35, 0.5, 0.65, 0.8, 1].map((r) => (
        <polygon key={r} points={poly([r, r, r, r, r])} fill="none" stroke={r === 0.35 ? "#e6d14a" : r === 0.65 ? "#ff4b00" : "rgba(237,231,223,.09)"} strokeOpacity={r === 0.35 || r === 0.65 ? 0.4 : 1} strokeDasharray={r === 0.35 || r === 0.65 ? "3 4" : undefined} />
      ))}
      {fp.map((_, k) => { const [x, y] = pt(k, 1.04); return <line key={k} x1={c} y1={c} x2={x} y2={y} stroke="rgba(237,231,223,.12)" />; })}
      {ghost && <polygon points={poly(ghost.map((f: any) => f.pressure))} fill="none" stroke="rgba(237,231,223,.45)" strokeDasharray="4 4" className="morph" />}
      <polygon points={poly(p)} fill="url(#rg)" stroke="#ff4b00" strokeWidth={2} className="morph" />
      <path d={`M${poly(p).split(" ").join(" L")} Z M${poly(lo).split(" ").reverse().join(" L")} Z`} fill="url(#rh)" fillRule="evenodd" className="morph" />
      {fp.map((f, k) => {
        const ticks = Array.from({ length: Math.min(12, f.n_independent) }, (_, j) => j);
        return (
          <g key={f.mode}>
            {ticks.map((j) => { const [x, y] = pt(k, 0.12 + j * 0.075); const a = ang(k) + Math.PI / 2;
              return <line key={j} x1={x - Math.cos(a) * 4} y1={y - Math.sin(a) * 4} x2={x + Math.cos(a) * 4} y2={y + Math.sin(a) * 4} stroke={MODE_HEX[f.mode]} strokeWidth={1.5} />; })}
            <circle cx={pt(k, Math.max(0.02, f.pressure))[0]} cy={pt(k, Math.max(0.02, f.pressure))[1]} r={4} fill={MODE_HEX[f.mode]} className="morph" />
            {(() => { const [x, y] = pt(k, 1.22); const anchor = Math.abs(x - c) < 10 ? "middle" : x > c ? "start" : "end"; return (
              <g>
                <text x={x} y={y - 6} textAnchor={anchor} fill={MODE_HEX[f.mode]} fontFamily="var(--display)" fontSize={20}>{f.mode}</text>
                <text x={x} y={y + 8} textAnchor={anchor} fill="var(--text-2)" fontFamily="var(--mono)" fontSize={9.5}>{MODE_SHORT[f.mode].toUpperCase()}</text>
                <text x={x} y={y + 21} textAnchor={anchor} fill="var(--text)" fontFamily="var(--mono)" fontSize={10.5} fontWeight={700}>{f.pressure.toFixed(2)} · {f.n_independent} obs</text>
              </g>); })()}
          </g>
        );
      })}
      <style>{`.morph{transition:all .5s var(--ease-expo)}`}</style>
    </svg>
  );
}

/** Particle "seismic" ribbon: each hour is a column of dots whose lit height is the pressure. */
function Ribbon({ hourly, i, strata, onPick }: { hourly: any[]; i: number; strata: boolean; onPick: (i: number) => void }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(1100);
  const H = 300;
  useEffect(() => {
    const ro = new ResizeObserver((e) => setW(e[0].contentRect.width));
    if (wrap.current) ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const cv = ref.current!; const dpr = window.devicePixelRatio || 1;
    cv.width = w * dpr; cv.height = H * dpr;
    const ctx = cv.getContext("2d")!; ctx.scale(dpr, dpr);
    const padL = 44, padR = 16, top = 16, bot = 28, N = hourly.length;
    const X = (k: number) => padL + (k / Math.max(1, N - 1)) * (w - padL - padR);
    const bands = strata ? MODES.map((m, k) => ({ m, y0: top + k * ((H - top - bot) / 5), h: (H - top - bot) / 5 - 6 })) : [{ m: null as any, y0: top, h: H - top - bot }];
    let raf = 0;
    const draw = (t: number) => {
      ctx.clearRect(0, 0, w, H);
      ctx.font = "10px JetBrains Mono"; ctx.fillStyle = "rgba(237,231,223,.4)";
      for (const b of bands) {
        const base = b.y0 + b.h;
        if (!strata) {
          for (const [thr, col] of [[0.35, "rgba(230,209,74,.5)"], [0.65, "rgba(255,75,0,.6)"]] as const) {
            const y = base - thr * b.h; ctx.strokeStyle = col; ctx.setLineDash([3, 5]); ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke(); ctx.setLineDash([]);
            ctx.fillText(thr.toFixed(2), 8, y + 3);
          }
        } else { ctx.fillStyle = MODE_HEX[b.m]; ctx.font = "14px Anton"; ctx.fillText(b.m, 10, b.y0 + b.h / 2 + 5); ctx.font = "10px JetBrains Mono"; }
        const step = 5;
        for (let k = 0; k < N; k++) {
          const hk = hourly[k];
          const v = b.m ? hk.fingerprint.find((f: any) => f.mode === b.m).pressure : hk.pressure;
          const x = X(k), lit = k <= i;
          const rows = Math.floor(b.h / step);
          for (let r = 0; r < rows; r++) {
            const fr = r / rows;
            const wave = reduced() ? 0 : Math.sin(t * 0.0016 + k * 0.33 + r * 0.21) * 1.4 * (v + 0.1);
            const y = base - r * step + wave;
            if (fr <= v) {
              const col = b.m ? MODE_HEX[b.m] : fr >= 0.65 ? "#ff4b00" : fr >= 0.35 ? "#e6d14a" : "#ede7df";
              ctx.globalAlpha = lit ? 0.35 + 0.65 * (1 - (v - fr) / Math.max(v, 0.01)) * 0.9 : 0.1;
              ctx.fillStyle = col; ctx.fillRect(x - 1, y - 1, 2.2, 2.2);
            } else if (r % 3 === 0) { ctx.globalAlpha = 0.07; ctx.fillStyle = "#ede7df"; ctx.fillRect(x - 0.5, y - 0.5, 1, 1); }
          }
        }
        ctx.globalAlpha = 1;
      }
      // scrub head
      const xh = X(i); ctx.strokeStyle = "#ff4b00"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(xh, top - 6); ctx.lineTo(xh, H - bot + 4); ctx.stroke();
      ctx.fillStyle = "#ff4b00"; ctx.beginPath(); ctx.arc(xh, top - 6, 3 + (reduced() ? 0 : Math.sin(t * 0.006) * 1.2), 0, Math.PI * 2); ctx.fill();
      // time axis
      ctx.fillStyle = "rgba(237,231,223,.45)";
      const every = Math.max(1, Math.round(N / 8));
      for (let k = 0; k < N; k += every) ctx.fillText(fmtT(hourly[k].t), X(k) - 30, H - 8);
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [w, hourly, i, strata]);
  return (
    <div ref={wrap} style={{ position: "relative" }}>
      <canvas ref={ref} style={{ width: "100%", height: H, display: "block", cursor: "crosshair" }} role="img" aria-label="Warning pressure over time; click to jump to an hour (or use the slider below)" title="Click to jump to this hour"
        onClick={(e) => { const r = (e.target as HTMLCanvasElement).getBoundingClientRect(); const fr = (e.clientX - r.left - 44) / (r.width - 60); onPick(Math.max(0, Math.min(hourly.length - 1, Math.round(fr * (hourly.length - 1))))); }} />
    </div>
  );
}
