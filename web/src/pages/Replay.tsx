import { useEffect, useMemo, useState } from "react";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, pct, scriptShort } from "../api";
import { ErrorBox, Loading, ModeChip, PageHead, Prov, Scrubber, useAsync } from "../components/ui";
import { Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { toast } from "../components/toast";
import { Radar } from "./Fingerprint";
import "./replay.css";

const LV: Record<string, string> = { RED: "#ff4b00", AMBER: "#e6d14a", GREEN: "#86a47e" };

export default function Replay({ ctx }: { ctx: Ctx }) {
  const r = useAsync(() => api.replay(), []);
  if (r.loading && !r.data) return <div className="page"><Loading what="Reconstructing 96 hours" /></div>;
  if (r.error) return <div className="page"><ErrorBox error={r.error} onRetry={r.reload} /></div>;
  return <ReplayView d={r.data} ctx={ctx} />;
}

function ReplayView({ d, ctx }: { d: any; ctx: Ctx }) {
  const H: any[] = d.hourly;
  const N = H.length;
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const cur = H[i];
  const tNow = +new Date(cur.t);
  const collapse = +new Date(d.meta.collapse);
  const hoursLeft = (collapse - tNow) / 3.6e6;
  const seen = d.rows.filter((r: any) => +new Date(r.timestamp) <= tNow);
  const recent = [...seen].reverse().slice(0, 6);
  const fp = cur.fingerprint || [];
  const mp: Record<string, number> = Object.fromEntries(fp.map((f: any) => [f.mode, f.pressure]));
  const idx = (iso: string | null) => (iso ? Math.round((+new Date(iso) - +new Date(H[0].t)) / ((+new Date(H[N - 1].t) - +new Date(H[0].t)) / (N - 1))) : null);
  const redAt = idx(d.metrics.first_red), amberAt = idx(d.metrics.first_amber);
  const passedRed = redAt != null && i >= redAt;

  return (
    <div className="page replay">
      <PageHead route="replay"
        title={<>Jhulto Pul. <em>96 hours.</em></>}
        what={<>On <b>30 October 2022</b> the Jhulto Pul suspension bridge in Morbi, Gujarat collapsed four days after reopening, killing more than 135 people. This replay asks: <b>if citizens had reported what they saw, when would DaraarVec have raised the alarm?</b> Press ▶ under the bridge to watch the four days unfold.</>}
        sub="The citizen reports here are fictional reconstructions (clearly labelled). The bridge’s history is real. The timings are measured by running the real system — not assumed. This is not a claim the collapse could have been prevented."
        how={{ steps: [
          <>Real, verified facts set the scene: reopening on 26 Oct, collapse on 30 Oct.</>,
          <>A <Term k="synthetic">hand-written set</Term> of plausible citizen reports, in several languages, arrives hour by hour.</>,
          <>DaraarVec reads each report as it arrives — using <b>only</b> what was known at that moment (<Term k="causal">no peeking ahead</Term>).</>,
          <>The bridge drawing reacts to the evidence: each part lights up as reports about that kind of failure build up.</>,
          <>Compare: how the reports would sit in ordinary 21-day queues, versus when DaraarVec would have gone AMBER and RED.</>,
        ] }}
        right={<><Prov k="VERIFIED_HISTORICAL" /><Prov k="SYNTHETIC" /><Prov k="RETROSPECTIVE_EXPERIMENT" /><Prov k="COUNTERFACTUAL" /></>} />

      {d.banner && (
        <div className={`banner ${passedRed ? "lit" : ""}`}>
          <span className="prov COUNTERFACTUAL" title="‘What would the system have shown on this data?’ — not a claim the collapse could have been prevented">Counterfactual</span>
          <div className="btxt">{d.banner.text}</div>
          <div className="bsub mono">{d.banner.computed_from}. {d.banner.prd_hypothesis} Synthetic data — this is not evidence that the collapse could have been prevented.</div>
        </div>
      )}

      <div className="stage console void">
        <div className="hd"><b>Evidence bridge</b><Info text="A symbolic drawing, not the real bridge’s condition. Each part lights up as reports about one failure type build up: cables (F1 corrosion), hangers (F2 joints), deck sag (F3 dead load), sway (F4 overloading), tower foot (F5 foundation)." />
          <span style={{ flex: 1 }} /><span className="mono" style={{ color: hoursLeft < 24 ? "var(--alert)" : "var(--text)" }} title="Hours remaining until the collapse">{hoursLeft > 0.01 ? `${hoursLeft.toFixed(1)} h before collapse` : "collapse"}</span></div>
        <SectionHint>Press <b>▶</b> below to play the 96 hours, or drag the slider. Watch the bridge parts light up and the alert level change as reports arrive.</SectionHint>
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) 300px" }}>
          <Bridge mp={mp} level={cur.asset_alert_level} pressure={cur.pressure} collapsed={hoursLeft <= 0.01} />
          <div style={{ borderLeft: "1px solid var(--line)" }}>
            <Radar fp={fp.length ? fp : ["F1", "F2", "F3", "F4", "F5"].map((m) => ({ mode: m, pressure: 0, band_low: 0, n_independent: 0 }))} />
          </div>
        </div>
        <div className="hud">
          <div><span className="k">Alert level</span><span className="v" style={{ color: LV[cur.asset_alert_level] }}>{cur.asset_alert_level}</span></div>
          <div title="Warning pressure 0–1: AMBER from 0.35, RED from 0.65"><span className="k">Warning pressure</span><span className="v">{f2(cur.pressure)}</span></div>
          <div><span className="k">Reports received</span><span className="v">{seen.length}</span></div>
          <div><span className="k">Structural</span><span className="v">{seen.filter((r: any) => r.failure_mode).length}</span></div>
          <div><span className="k">Languages</span><span className="v">{new Set(seen.map((r: any) => r.label_language)).size}</span></div>
          <div title="Escalations under ordinary grievance handling, where each complaint waits in its own department’s 21-day queue"><span className="k">Escalations without DaraarVec</span><span className="v" style={{ color: "var(--text-3)" }}>0</span></div>
        </div>
        <Scrubber max={N - 1} value={i} onChange={setI} playing={playing} setPlaying={setPlaying} label={`${fmtT(cur.t)} IST`}
          marks={[amberAt != null && { at: amberAt, color: "#e6d14a", title: "first AMBER" }, redAt != null && { at: redAt, color: "#ff4b00", title: "first RED" }].filter(Boolean) as any} />
      </div>

      <div className="lanes2">
        <div className="console">
          <div className="hd"><b>Without DaraarVec</b> · ordinary grievance handling <Prov k="COUNTERFACTUAL" /></div>
          <SectionHint>Each complaint goes to whichever department the citizen picked and waits in that department’s 21-day queue. Nobody links them, so no single officer sees the pattern.</SectionHint>
          <div className="bd">
            <div className="mono dim" style={{ fontSize: 11, marginBottom: 10 }}>{d.conventional.model}</div>
            <div className="bins">
              {Object.keys(d.conventional.departments).map((dep) => {
                const items = seen.filter((r: any) => r.declared_department === dep);
                return (
                  <div key={dep} className="bin">
                    <div className="stack">{items.map((r: any) => <i key={r.token_id} title={r.raw_text} />)}</div>
                    <div className="mono" style={{ fontSize: 10 }}>{dep}</div>
                    <div className="mono dim" style={{ fontSize: 10 }} title="Service-level agreement: deadline to respond">{items.length} open · due in 21 days</div>
                  </div>
                );
              })}
            </div>
            <div className="mono" style={{ fontSize: 12, marginTop: 10 }}>Reports linked across languages: <b>0</b> · urgent vs routine told apart: <b>no</b> · first response due: <b>{fmtT(new Date(+new Date(d.meta.reopening) + 21 * 864e5).toISOString())}</b> <span className="dim">(after the collapse)</span></div>
          </div>
        </div>
        <div className="console">
          <div className="hd"><b>With DaraarVec</b> · measured on this data <Prov k="RETROSPECTIVE_EXPERIMENT" /></div>
          <SectionHint>The line is the bridge’s warning pressure over the 96 hours; dashed lines mark AMBER and RED. Colour shows the alert level at each moment.</SectionHint>
          <div className="bd">
            <PressureStrip H={H} i={i} />
            <div className="row" style={{ marginTop: 10 }}>
              <div className="kpi"><span className="k">First AMBER</span><span className="v" style={{ fontSize: 28, color: "var(--signal)" }}>{fmtT(d.metrics.first_amber)}</span><span className="s">{f2(d.metrics.lead_amber_h, 1)} h before collapse</span></div>
              <div className="kpi"><span className="k">First RED</span><span className="v" style={{ fontSize: 28, color: "var(--alert)" }}>{fmtT(d.metrics.first_red)}</span><span className="s">{f2(d.metrics.lead_red_h, 1)} h before collapse · after {d.metrics.reports_before_red} reports</span></div>
            </div>
          </div>
        </div>
      </div>

      <div className="lanes2">
        <WhatIf d={d} />
        <div className="console">
          <div className="hd"><b>Latest reports</b> · original text, as filed<Info text="The six most recent reports at the moment shown on the slider, newest first. Tag = how DaraarVec classified it; the number is its strength (higher = more clearly structural)." /></div>
          {recent.map((r: any) => (
            <div key={r.token_id} className="arrive">
              <div className="row center" style={{ gap: 8 }}>
                <span className="tok">{fmtT(r.timestamp)}</span>
                {r.failure_mode ? <ModeChip m={r.failure_mode} /> : r.near_miss ? <span className="chip" style={{ color: "var(--signal)" }}>near {r.nearest_failure_mode}</span> : <span className="chip" style={{ color: "var(--text-3)" }}>routine</span>}
                <span className="chip" style={{ color: "var(--text-2)" }}>{r.label_language || scriptShort(r.script)}</span>
                <span style={{ flex: 1 }} /><span className="mono dim" style={{ fontSize: 10.5 }} title="Strength: how much more structural than routine (contrastive margin)">strength {f2(r.margin_score, 3)}</span>
              </div>
              <div className="quote" style={{ marginTop: 4 }}>{r.raw_text}</div>
            </div>
          ))}
          {!recent.length && <div className="bd dim">The bridge has just reopened. No reports yet — press ▶ above to start the clock.</div>}
          <div className="row wrap center" style={{ gap: 8, padding: 12 }}>
            <span className="mono up dim" style={{ fontSize: 10 }}>Explore this bridge:</span>
            <button className="btn" title="See how these reports connect into incidents" onClick={() => ctx.go("genealogy", "replay", d.meta.asset_id)}>Report network</button>
            <button className="btn" title="Rewind every decision the system made" onClick={() => ctx.go("blackbox", "replay", d.meta.asset_id)}>Audit log</button>
            <button className="btn" title="The checklist engineers would have received" onClick={() => ctx.go("inspection", "replay", d.meta.asset_id)}>Inspection brief</button>
          </div>
        </div>
      </div>

      <div className="console" style={{ marginTop: 14 }}>
        <div className="hd"><b>What is real, and what is not</b></div>
        <div className="g2" style={{ padding: 14 }}>
          {Object.entries(d.provenance).map(([k, v]: any) => (
            <div key={k} className="row" style={{ gap: 10, alignItems: "flex-start" }}><Prov k={k} /><span className="muted" style={{ fontSize: 12.5 }}>{v}</span></div>
          ))}
        </div>
      </div>
      <NextStep items={[
        { label: "See how often it’s right", why: "Precision and recall on held-out data — and where it fails.", onClick: () => ctx.go("eval") },
        { label: "Try it on today’s data", why: "Back to the Command Centre with the Morbi demo dataset.", onClick: () => ctx.go("command", "demo", "MORBI_JHULTO_PUL") },
      ]} />
    </div>
  );
}

/* Symbolic bridge. F1 → main cable rust, F2 → suspender stress, F3 → deck sag, F4 → sway, F5 → tower-foot cracks. */
function Bridge({ mp, level, pressure, collapsed }: { mp: Record<string, number>; level: string; pressure: number; collapsed: boolean }) {
  const W = 860, Hh = 380, L = 110, R = 750, deckY = 250;
  const f = (m: string) => Math.min(1, (mp[m] || 0) / 0.6);
  const sag = 8 + f("F3") * 26;
  const sway = f("F4");
  const cableY = (x: number) => { const u = (x - L) / (R - L); return 90 + 4 * 118 * u * (1 - u); };
  const deck = (x: number) => { const u = (x - L) / (R - L); return deckY + 4 * sag * u * (1 - u); };
  const xs = Array.from({ length: 23 }, (_, k) => L + 20 + k * ((R - L - 40) / 22));
  const rust = f("F1");
  const cableCol = `rgb(${Math.round(237 - rust * (237 - 255))},${Math.round(231 - rust * 156)},${Math.round(223 - rust * 223)})`;
  return (
    <svg viewBox={`0 0 ${W} ${Hh}`} style={{ width: "100%", display: "block" }} className={collapsed ? "collapsed" : ""} role="img" aria-label={`Symbolic bridge: alert level ${level}, warning pressure ${pressure.toFixed(2)}`}>
      <defs>
        <linearGradient id="water" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#14202a" /><stop offset="1" stopColor="#0d0c0b" /></linearGradient>
        <filter id="rustglow"><feGaussianBlur stdDeviation={1 + rust * 3} /></filter>
      </defs>
      <rect x={0} y={300} width={W} height={80} fill="url(#water)" />
      {[0, 1, 2, 3].map((k) => <path key={k} d={`M0 ${318 + k * 14} Q ${W / 4} ${312 + k * 14} ${W / 2} ${318 + k * 14} T ${W} ${318 + k * 14}`} stroke="#22313d" fill="none" className="wave" style={{ animationDelay: `${k * .7}s` }} />)}
      <text x={20} y={370} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={10} letterSpacing={3}>MACHCHHU</text>
      {/* towers + F5 cracks */}
      {[L, R].map((x) => (
        <g key={x}>
          <rect x={x - 14} y={70} width={28} height={240} fill="#2a2724" stroke="#3a3632" />
          <rect x={x - 22} y={290} width={44} height={24} fill="#2a2724" stroke="#3a3632" />
          {f("F5") > 0.05 && <path d={`M${x - 8} 314 L${x - 3} 300 L${x - 9} 292 L${x - 1} 280`} stroke="#8fa7c4" strokeWidth={1.4} fill="none" pathLength={1}
            style={{ strokeDasharray: 1, strokeDashoffset: 1 - f("F5"), transition: "stroke-dashoffset .6s" }} />}
          {f("F5") > 0.4 && <path d={`M${x + 10} 314 L${x + 4} 303 L${x + 12} 296`} stroke="#8fa7c4" strokeWidth={1.2} fill="none" />}
        </g>
      ))}
      <g className={`deckgroup ${sway > 0.05 && !collapsed ? "sway" : ""}`} style={{ ["--amp" as any]: `${sway * 5}px`, ["--dur" as any]: `${2.6 - sway * 1.4}s` }}>
        {/* F2 suspenders */}
        {xs.map((x, k) => {
          const stress = f("F2") * (0.5 + 0.5 * Math.sin(k * 1.7));
          return <line key={k} x1={x} y1={cableY(x)} x2={x} y2={deck(x)} stroke={stress > 0.35 ? "#e6d14a" : "rgba(237,231,223,.45)"} strokeWidth={stress > 0.35 ? 1.6 : 1}
            strokeDasharray={stress > 0.7 ? "3 2" : undefined} style={{ transition: "stroke .5s" }} />;
        })}
        {/* F1 main cable */}
        <path d={`M ${L - 60} 300 L ${L} 70 ${xs.map((x) => `L ${x} ${cableY(x)}`).join(" ")} L ${R} 70 L ${R + 60} 300`} fill="none" stroke="#ff4b00" strokeWidth={6} opacity={rust * 0.6} filter="url(#rustglow)" />
        <path d={`M ${L - 60} 300 L ${L} 70 ${xs.map((x) => `L ${x} ${cableY(x)}`).join(" ")} L ${R} 70 L ${R + 60} 300`} fill="none" stroke={cableCol} strokeWidth={2.6} style={{ transition: "stroke .6s" }} />
        {/* F3 deck */}
        <path d={`M ${L} ${deckY} ${Array.from({ length: 41 }, (_, k) => { const x = L + (k * (R - L)) / 40; return `L ${x} ${deck(x)}`; }).join(" ")}`}
          fill="none" stroke={f("F3") > 0.3 ? "#e08a5a" : "#ede7df"} strokeWidth={4 + f("F3") * 5} style={{ transition: "all .6s var(--ease-expo)" }} />
        {level === "RED" && <path d={`M ${(L + R) / 2 - 40} ${deck((L + R) / 2) - 2} l 12 6 l 10 -5 l 14 7 l 9 -4 l 12 6`} stroke="#ff4b00" strokeWidth={2} fill="none" className="crackflash" />}
      </g>
      {/* mechanism legend */}
      {[["F1", "cables (corrosion)"], ["F2", "hangers (joints)"], ["F3", "deck sag (weight)"], ["F4", "sway (crowd)"], ["F5", "tower foot (scour)"]].map(([m, l], k) => (
        <g key={m} transform={`translate(${18 + k * 160}, 24)`}>
          <rect width={8} height={8} y={-7} fill={MODE_HEX[m]} opacity={0.3 + 0.7 * f(m)} />
          <text x={14} fill="var(--text-2)" fontFamily="var(--mono)" fontSize={10}>{m} {l} · {f2(mp[m] || 0)}</text>
        </g>
      ))}
      <text x={W - 18} y={Hh - 14} textAnchor="end" fill={LV[level]} fontFamily="var(--display)" fontSize={34}>{collapsed ? "30 OCT · 18:30 · COLLAPSE" : `${level} · ${pressure.toFixed(2)}`}</text>
    </svg>
  );
}

function PressureStrip({ H, i }: { H: any[]; i: number }) {
  const W = 600, h = 90;
  const X = (k: number) => (k / (H.length - 1)) * W, Y = (v: number) => h - v * h;
  const segs = H.map((p, k) => k > 0 && <line key={k} x1={X(k - 1)} y1={Y(H[k - 1].pressure)} x2={X(k)} y2={Y(p.pressure)} stroke={LV[p.asset_alert_level]} strokeWidth={2} opacity={k <= i ? 1 : 0.18} />);
  return (
    <svg viewBox={`0 0 ${W} ${h + 4}`} style={{ width: "100%", display: "block", background: "var(--void)" }} role="img" aria-label="Warning pressure over the 96 hours">
      {[0.35, 0.65].map((v) => <line key={v} x1={0} x2={W} y1={Y(v)} y2={Y(v)} stroke={v > .5 ? "#ff4b00" : "#e6d14a"} strokeOpacity={.35} strokeDasharray="3 4" />)}
      {segs}
      <line x1={X(i)} x2={X(i)} y1={0} y2={h} stroke="#ede7df" strokeOpacity={0.6} />
    </svg>
  );
}

function WhatIf({ d }: { d: any }) {
  const base = d.params;
  const [p, setP] = useState({ tau: base.tau, lambda: base.lam, cluster_threshold: base.cluster_threshold });
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    setBusy(true);
    const id = setTimeout(() => api.whatif(p).then((r) => { if (live) { setRes(r); setErr(null); } }, (e) => live && setErr(e.message)).finally(() => live && setBusy(false)), 160);
    return () => { live = false; clearTimeout(id); };
  }, [p, tick]);
  const baseLead = d.metrics.lead_red_h;
  const sl = (k: keyof typeof p, lo: number, hi: number, step: number, label: string, sym: string, g: string, hint: string) => (
    <div style={{ display: "grid", gridTemplateColumns: "190px 1fr 54px", gap: 10, alignItems: "center" }}>
      <span style={{ fontSize: 12.5 }}>{label} <span className="mono dim" style={{ fontSize: 10 }}>({sym})</span><Info k={g} /><br /><span className="dim" style={{ fontSize: 11 }}>{hint}</span></span>
      <input type="range" min={lo} max={hi} step={step} value={p[k]} onChange={(e) => setP({ ...p, [k]: +e.target.value })} aria-label={`${label} (${sym})`} />
      <span className="mono tnum" style={{ textAlign: "right" }}>{p[k].toFixed(2)}</span>
    </div>
  );
  const delta = res?.lead_red_h != null && baseLead != null ? res.lead_red_h - baseLead : null;
  const summary = useMemo(() => res && [
    ["Precision", pct(res.precision), "Of the alerts raised, how many were real"], ["Recall", pct(res.recall), "Of the real warnings, how many were caught"],
    ["False alarms", res.fp, "Routine complaints wrongly flagged"], ["Missed reports", res.fn, "Real warnings not flagged"],
  ], [res]);
  return (
    <div className="console">
      <div className="hd"><b>What-if simulator</b><Info text="Re-runs the whole system on the same 96 hours with different settings, so you can see how sensitive the result is. Uses saved AI readings — no new AI calls." /><span style={{ flex: 1 }} />
        {busy && <span className="mono sig" style={{ fontSize: 10 }}>recalculating…</span>}
        <button className="btn" style={{ marginLeft: 10 }} title="Restore the settings the system actually uses" onClick={() => { setP({ tau: base.tau, lambda: base.lam, cluster_threshold: base.cluster_threshold }); toast("Settings reset", "Back to the calibrated values the system really uses.", "info"); }}>Reset to real settings</button></div>
      <SectionHint>Move a slider: the replay re-runs and shows when the bridge would first have gone RED, and how many reports would be missed or wrongly flagged.</SectionHint>
      <div className="bd col" style={{ gap: 8 }}>
        {sl("tau", 0.0, 0.5, 0.01, "Alert sensitivity", "τ", "tau", "lower = more reports flagged")}
        {sl("lambda", 0.8, 1.05, 0.01, "Ignore-routine weight", "λ", "lambda", "higher = more sceptical of everyday complaints")}
        {sl("cluster_threshold", 0.45, 0.9, 0.01, "How similar to group", "cos", "cluster", "higher = reports must match more closely to join an incident")}
        {err && <div className="error-block">⚠ Couldn’t re-run the simulation: {err} <button className="btn" style={{ marginLeft: 8 }} onClick={() => setTick((t) => t + 1)}>Try again</button></div>}
        {res && (
          <div className={busy ? "stale" : ""}>
            <div className="row" style={{ marginTop: 10 }}>
              <div className="kpi"><span className="k">First RED</span><span className="v" style={{ fontSize: 30, color: res.first_red ? "var(--alert)" : "var(--text-3)" }}>{res.first_red ? fmtT(res.first_red) : "never"}</span>
                <span className="s">{res.lead_red_h != null ? `${res.lead_red_h} h before collapse` : "no RED before collapse"}{delta != null && Math.abs(delta) > 0.05 ? ` · ${delta > 0 ? "+" : ""}${delta.toFixed(1)} h vs calibrated` : ""}</span></div>
              {summary!.map(([k, v, t]: any) => <div key={k} className="kpi" title={t}><span className="k">{k}<Info text={t} /></span><span className="v" style={{ fontSize: 30 }}>{v}</span></div>)}
            </div>
            {res.missed.length > 0 && (
              <details style={{ marginTop: 8 }}><summary className="mono up dim" style={{ fontSize: 10, cursor: "pointer" }}>Show missed warnings ({res.missed.length})</summary>
                {res.missed.map((m: any) => <div key={m.token_id} style={{ padding: "6px 0", borderBottom: "1px solid var(--line)" }}><span className="quote" style={{ fontSize: 13 }}>{m.text}</span> <span className="tok">really {m.gold} {MODE_SHORT[m.gold]} · strength {f2(m.margin, 3)}</span></div>)}
              </details>
            )}
            {res.false_alarms.length > 0 && (
              <details><summary className="mono up dim" style={{ fontSize: 10, cursor: "pointer" }}>Show false alarms ({res.false_alarms.length})</summary>
                {res.false_alarms.map((m: any) => <div key={m.token_id} style={{ padding: "6px 0", borderBottom: "1px solid var(--line)" }}><span className="quote" style={{ fontSize: 13 }}>{m.text}</span> <span className="tok">flagged as {m.nearest} · strength {f2(m.margin, 3)}</span></div>)}
              </details>
            )}
            <TechDetails label="Why you shouldn’t pick the ‘best’ setting here">Scored against the replay’s own answer key (synthetic, n = 72). This shows sensitivity, not real-world accuracy. Tuning τ here and reporting the best number would be overfitting — the real values are fixed on a separate calibration split. The simulator re-runs the full causal pipeline on cached vectors.</TechDetails>
          </div>
        )}
      </div>
    </div>
  );
}

