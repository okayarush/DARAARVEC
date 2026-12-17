import { useMemo, useState } from "react";
import * as d3 from "d3";
import type { Ctx } from "../App";
import { api, f2, MODE_HEX, MODE_SHORT, MODES } from "../api";
import { ErrorBox, ModeChip, PageHead, Prov, Script, useAsync } from "../components/ui";
import { Empty, Info, Kbd, NextStep, SectionHint, TechDetails, Term } from "../components/help";

const TIER_LABEL: Record<string, string> = { clear_failure: "Clear structural warnings", clear_noise: "Tricky ordinary complaints", adversarial_near_miss: "Hard borderline cases" };
const TIER_HELP: Record<string, string> = {
  clear_failure: "Reports that clearly describe a structural problem. The system should flag these.",
  clear_noise: "‘Hard-negative traps’: everyday complaints that mention a bridge or even the word ‘crack’ — but aren’t structural. The system should NOT flag these.",
  adversarial_near_miss: "Reports designed to be ambiguous, e.g. hinting at danger without naming it. Watch how close they get to the alert line.",
};

export default function Lab({ ctx }: { ctx: Ctx }) {
  const presets = useAsync(() => api.presets(), []);
  const ev = useAsync(() => api.evaluation(), []);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [hist, setHist] = useState<any[]>([]);
  const cur = hist[0];
  const run = async (t: string) => {
    if (!t.trim()) return;
    setBusy(true); setErr(null);
    try { const r = await api.score(t.trim()); setHist((h) => [r, ...h].slice(0, 12)); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const tiers: Record<string, any[]> = {};
  (presets.data?.presets || presets.data?.items || []).forEach((p: any) => (tiers[p.tier] ||= []).push(p));
  if (presets.data && !Object.keys(tiers).length) {
    Object.entries(presets.data).forEach(([k, v]: any) => { if (k !== "_meta" && Array.isArray(v)) tiers[k] = v; });
  }

  return (
    <div className="page">
      <PageHead route="lab"
        title={<>Type it <em>any way</em> you'd say it</>}
        what={<>Type a report like a citizen would — in any Indian language, script, Hinglish or English — and see which structural problem it points to, and why.</>}
        right={<><Prov k="RETROSPECTIVE_EXPERIMENT" /></>}
        how={{ steps: [
          <>Your sentence is sent once to <Term k="param2">Param 2</Term>, which turns its meaning into a list of numbers (an <Term k="embedding">embedding</Term>).</>,
          <>Those numbers are compared with five reference descriptions of structural failure — and one of <Term k="n0">ordinary complaints</Term>.</>,
          <>If the report is clearly closer to a failure type than to ordinary complaints, it is a <b>structural warning</b>. Just short of that, it’s a <Term k="nearmiss">near-miss</Term>.</>,
          <>The map on the right shows where your sentence lands among 210 labelled example reports.</>,
        ], tech: <>One Param 2 call → 1024-d unit vector (lens space). Contrastive margin M = best failure-phrase match − λ·closest routine type + α·vote of the 7 most similar labelled reports. Structural iff M &gt; τ; near-miss iff τ − 0.12 &lt; M ≤ τ. Script detection uses Unicode ranges, not a model.</> }} />
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,1.1fr)", gap: 14 }}>
        <div className="col">
          <div className="console">
            <div className="hd"><b>1 · Write a citizen report</b><span style={{ flex: 1 }} />{cur?.embedding && <span title="Sentences seen before are reused from a cache, so the AI isn’t called again">{cur.embedding.cache_hit ? "seen before · no AI call needed" : `${cur.embedding.model_calls} AI call`}</span>}</div>
            <div className="bd">
              <textarea className="textarea" aria-label="Citizen report text, any language" value={text} onChange={(e) => setText(e.target.value)} placeholder="पुल के केबल में जंग लगी है और दो तार टूट गए हैं…"
                onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run(text); }} />
              <div className="row center" style={{ marginTop: 10 }}>
                <span className="mono dim" style={{ fontSize: 10, flex: 1 }}><Kbd>⌘</Kbd>/<Kbd>Ctrl</Kbd> + <Kbd>Enter</Kbd> to analyse</span>
                <button className={`btn hot ${busy ? "busy" : ""}`} disabled={busy || !text.trim()} onClick={() => run(text)} title="Send this sentence to the AI and see how it is classified">{busy ? "Reading meaning" : <>Analyse <span className="arr">→</span></>}</button>
              </div>
              {err && <div style={{ marginTop: 10 }}><ErrorBox error={err} onRetry={() => run(text)} /></div>}
            </div>
            <div className="mono up dim" style={{ fontSize: 10, padding: "10px 14px 0" }}>…or try an example (click to analyse it)</div>
            {presets.error && <div style={{ padding: 14 }}><ErrorBox error={presets.error} hint="Couldn’t load the examples." onRetry={presets.reload} /></div>}
            <div style={{ borderTop: "1px solid var(--line)" }}>
              {Object.entries(tiers).map(([tier, ps]) => (
                <div key={tier} style={{ padding: "10px 14px", borderBottom: "1px solid var(--line)" }}>
                  <div className="mono up dim" style={{ fontSize: 10, marginBottom: 6, display: "flex", alignItems: "center", gap: 6 }}>{TIER_LABEL[tier] || tier}<Info text={TIER_HELP[tier] || ""} /> <Prov k="SYNTHETIC" /></div>
                  <div className="row wrap" style={{ gap: 6 }}>
                    {ps.map((p: any, i: number) => (
                      <button key={i} className="btn" style={{ textTransform: "none", letterSpacing: 0, fontFamily: "var(--indic)", fontSize: 12, padding: "5px 9px" }}
                        title={`${p.language} · correct answer: ${p.gold_failure_mode === "N0" ? "ordinary complaint" : `${p.gold_failure_mode} ${MODE_SHORT[p.gold_failure_mode]}`} — “${p.raw_text}”`} onClick={() => { setText(p.raw_text); run(p.raw_text); }}>{p.label}</button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
          {cur ? <Result r={cur} /> : (
            <Empty paper title="No report analysed yet"
              body={<>Type a sentence above and press <b>Analyse</b>, or click one of the examples. You’ll see the verdict here — <b>Structural risk</b>, <b>Near-miss</b> or <b>Routine</b> — with the reasons.</>} />
          )}
        </div>
        <div className="col">
          <div className="console void">
            <div className="hd"><b>Meaning map</b><Info k="pca" /><span style={{ flex: 1 }} />210 example reports</div>
            <SectionHint>Each dot is an example report, coloured by its correct answer. Similar meanings sit close together. <b>Hover a dot</b> to read it. Your sentence appears as a large ringed dot marked <b>YOU</b>; diamonds are the reference points for each failure type.</SectionHint>
            {ev.data ? <Map pts={ev.data.simulator_pca.points} hist={hist} /> : ev.error ? <div style={{ padding: 14 }}><ErrorBox error={ev.error} hint="Couldn’t load the meaning map." onRetry={ev.reload} /></div> : <div className="skeleton" style={{ height: 520 }} />}
            <div style={{ margin: 12 }}>
              <TechDetails label="About this map (PCA)">
                A <Term k="pca">PCA</Term> projection: a 2-D shadow of a 1024-dimensional space, so points that overlap here can still be far apart.
                Classification never uses this projection — it is only a view of the same vectors, to make the hard cases visible.
                {ev.data && <> PC1+PC2 explain {(ev.data.simulator_pca.evr[0] * 100 + ev.data.simulator_pca.evr[1] * 100).toFixed(1)}% of variance. 210 validation reports + 6 anchors.</>}
              </TechDetails>
            </div>
          </div>
          {cur?.neighbours && (
            <div className="console">
              <div className="hd"><b>Most similar example reports</b><Info text="The five example reports whose meaning is closest to yours, with their correct answer. The number is similarity (1 = identical meaning)." /><span style={{ flex: 1 }} />similarity</div>
              {cur.neighbours.map((n: any) => (
                <div key={n.token_id} style={{ display: "grid", gridTemplateColumns: "1fr 64px 60px", gap: 10, padding: "8px 14px", borderBottom: "1px solid var(--line)", alignItems: "center" }}>
                  <span className="quote" style={{ fontSize: 13 }}>{n.text}</span>
                  <span title={n.gold === "N0" ? "Ordinary complaint" : MODE_SHORT[n.gold]}><ModeChip m={n.gold} /></span><span className="mono tnum" style={{ textAlign: "right", fontSize: 11 }}>{n.cos.toFixed(3)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
      <NextStep items={[
        { label: "Analyse a whole batch", why: "Upload a grievance export and sort hundreds of reports at once.", onClick: () => ctx.go("triage") },
        { label: "See how often it’s right", why: "Precision, recall and the cases it gets wrong.", onClick: () => ctx.go("eval") },
      ]} />
    </div>
  );
}

function Result({ r }: { r: any }) {
  const lo = -0.4, hi = 1.0, x = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const structural = r.classification === "Structural Risk";
  return (
    <div className="console" key={r.text} style={{ animation: "pageIn .6s var(--ease-expo)" }}>
      <div className="hd"><b>2 · Verdict</b><span style={{ flex: 1 }} />written in <Script s={r.script} /></div>
      <div className="bd">
        <div className="row center" style={{ gap: 14 }}>
          <div className="display" style={{ fontSize: 44, color: structural ? "var(--alert)" : r.near_miss ? "var(--signal)" : "var(--text-2)" }}>
            {structural ? "Structural risk" : r.near_miss ? "Near-miss" : "Routine"}</div>
          {structural && <ModeChip m={r.failure_mode} full />}
          {!structural && <span className="mono dim" style={{ fontSize: 11 }}>closest type: {r.nearest_failure_mode} · {MODE_SHORT[r.nearest_failure_mode]}</span>}
        </div>
        <p className="plain-lead" style={{ margin: "12px 0 0" }}>
          {structural ? <>This sounds clearly more like <b>{MODE_SHORT[r.failure_mode]}</b> than an ordinary complaint. In a real batch it would be flagged and counted toward this asset’s warning pressure.</>
            : r.near_miss ? <>This leans toward <b>{MODE_SHORT[r.nearest_failure_mode]}</b> but stops just short of the alert line. It would go to near-miss review for a human glance.</>
            : <>This reads like an <b>ordinary complaint</b>. It would stay in the routine queue.</>}
        </p>
        <div className="mono up dim" style={{ fontSize: 10, marginTop: 16 }}>How strongly it points to a structural problem<Info k="margin" /></div>
        {/* margin gauge */}
        <div style={{ position: "relative", height: 54, marginTop: 18 }}>
          <div style={{ position: "absolute", left: 0, right: 0, top: 22, height: 8, background: "var(--graphite-3)" }} />
          <div style={{ position: "absolute", left: x(r.tau - 0.12), width: `calc(${x(r.tau)} - ${x(r.tau - 0.12)})`, top: 22, height: 8, background: "repeating-linear-gradient(-45deg, var(--signal) 0 3px, transparent 3px 6px)", opacity: .6 }} />
          <div style={{ position: "absolute", left: x(r.tau), right: 0, top: 22, height: 8, background: "rgba(255,75,0,.25)" }} />
          <div style={{ position: "absolute", left: x(r.tau), top: 12, height: 28, width: 2, background: "var(--text)" }} />
          <div className="mono" style={{ position: "absolute", left: x(r.tau), top: 0, fontSize: 10, transform: "translateX(-50%)", whiteSpace: "nowrap" }}>alert line (τ {r.tau})</div>
          <div className="mono dim" style={{ position: "absolute", left: 0, top: 0, fontSize: 9.5 }}>← routine</div>
          <div className="mono dim" style={{ position: "absolute", right: 0, top: 0, fontSize: 9.5 }}>structural →</div>
          <div className="needle" style={{ position: "absolute", left: x(Math.max(lo, Math.min(hi, r.margin_score))), top: 16, width: 4, height: 20, background: structural ? "var(--alert)" : r.near_miss ? "var(--signal)" : "var(--text-2)", transform: "translateX(-50%)", transition: "left 1s var(--ease-expo)" }} />
          <div className="mono" style={{ position: "absolute", left: x(Math.max(lo, Math.min(hi, r.margin_score))), top: 38, fontSize: 11, fontWeight: 700, transform: "translateX(-50%)" }}>M {r.margin_score.toFixed(3)}</div>
        </div>
        <div className="mono up dim" style={{ fontSize: 10, marginTop: 14 }}>Match with each failure type</div>
        <div style={{ marginTop: 6 }}>
          {MODES.map((m) => (
            <div key={m} style={{ display: "grid", gridTemplateColumns: "30px 1fr 52px 70px", gap: 8, alignItems: "center", marginBottom: 3 }}>
              <span className="mono" style={{ fontSize: 11, color: MODE_HEX[m] }} title={MODE_SHORT[m]}>{m}</span>
              <div style={{ height: 5, background: "var(--graphite-3)" }}><div style={{ height: "100%", width: `${Math.max(0, r.fail_cos[m]) * 100}%`, background: MODE_HEX[m], transition: "width .9s var(--ease-expo)" }} /></div>
              <span className="mono tnum" style={{ fontSize: 11 }}>{r.fail_cos[m].toFixed(3)}</span>
              <span className="mono dim tnum" style={{ fontSize: 10 }}>stress {f2(r.mode_stress[m])}</span>
            </div>
          ))}
        </div>
        {r.near_miss_explain && <div className="caveat" style={{ marginTop: 10 }}><b>Why not flagged:</b> {r.near_miss_explain.why_not}{r.near_miss_explain.would_change.map((s: string, i: number) => <div key={i}>→ {s}</div>)}</div>}
        <TechDetails label="The arithmetic">
          <span className="f">M = {r.max_fail_cos.toFixed(3)} ({r.nearest_failure_mode} phrase match) − {r.lambda} × {r.n0_cos.toFixed(3)} (closest routine type){r.knn_vote != null && <> + {r.alpha} × {r.knn_vote >= 0 ? "+" : ""}{r.knn_vote.toFixed(3)} (vote of similar labelled reports)</>} = {r.margin_score.toFixed(3)}{"\n"}decision: M {r.margin_score > r.tau ? ">" : "≤"} τ {r.tau} → {r.classification}</span>
          Bars = <Term k="cosine">cosine similarity</Term> to each failure anchor; “stress” = calibrated projection on the collapse direction (<Term k="stress">report stress</Term>). λ = {r.lambda} (<Term k="lambda">routine weight</Term>).
        </TechDetails>
      </div>
    </div>
  );
}

function Map({ pts, hist }: { pts: any[]; hist: any[] }) {
  const W = 640, H = 520, pad = 28;
  const all = [...pts, ...hist.map((h) => h.pca)];
  const xs = d3.scaleLinear().domain(d3.extent(all, (p: any) => p.x) as any).nice().range([pad, W - pad]);
  const ys = d3.scaleLinear().domain(d3.extent(all, (p: any) => p.y) as any).nice().range([H - pad, pad]);
  const [hover, setHover] = useState<any>(null);
  const reports = useMemo(() => pts.filter((p) => p.kind === "report"), [pts]);
  return (
    <div style={{ position: "relative" }}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block" }} role="img" aria-label="Map of example reports grouped by meaning; hover dots to read them">
        {xs.ticks(8).map((t) => <line key={"x" + t} x1={xs(t)} x2={xs(t)} y1={pad} y2={H - pad} stroke="rgba(237,231,223,.05)" />)}
        {ys.ticks(8).map((t) => <line key={"y" + t} y1={ys(t)} y2={ys(t)} x1={pad} x2={W - pad} stroke="rgba(237,231,223,.05)" />)}
        {reports.map((p) => (
          <circle key={p.id} cx={xs(p.x)} cy={ys(p.y)} r={p.gold === "N0" ? 2.4 : 3.2} fill={MODE_HEX[p.gold]} opacity={p.gold === "N0" ? 0.45 : 0.75}
            onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)} />
        ))}
        {pts.filter((p) => p.kind === "anchor").map((p) => (
          <g key={p.id} transform={`translate(${xs(p.x)},${ys(p.y)})`}>
            <rect x={-7} y={-7} width={14} height={14} fill="none" stroke={MODE_HEX[p.id]} strokeWidth={2} transform="rotate(45)" />
            <text x={11} y={4} fill={MODE_HEX[p.id]} fontFamily="var(--display)" fontSize={16}>{p.id}</text>
          </g>
        ))}
        {hist.map((h, i) => (
          <g key={h.text + i} transform={`translate(${xs(h.pca.x)},${ys(h.pca.y)})`} opacity={i === 0 ? 1 : 0.45}>
            {i === 0 && [0, 1].map((k) => <circle key={k} r={6} fill="none" stroke="#ede7df" className="dropring" style={{ animationDelay: `${k * 0.5}s` }} />)}
            <circle r={i === 0 ? 6 : 4} fill={h.failure_mode ? MODE_HEX[h.failure_mode] : h.near_miss ? "#e6d14a" : "#ede7df"} stroke="#0d0c0b" strokeWidth={2} />
            {i === 0 && <text x={10} y={-10} fill="#ede7df" fontFamily="var(--mono)" fontSize={10}>YOU</text>}
          </g>
        ))}
        <style>{`.dropring{animation:drop 1.6s var(--ease-out) infinite}@keyframes drop{from{transform:scale(1);opacity:.9}to{transform:scale(5);opacity:0}}`}</style>
      </svg>
      <div className="row wrap mono" style={{ gap: 12, padding: "0 14px 8px", fontSize: 10, color: "var(--text-2)" }}>
        {["F1", "F2", "F3", "F4", "F5", "N0"].map((m) => <span key={m}><span className="dot" style={{ background: MODE_HEX[m], marginRight: 5 }} />{m} {m === "N0" ? "Ordinary complaint" : MODE_SHORT[m]}</span>)}
      </div>
      {hover && (
        <div className="tip" style={{ position: "absolute", left: Math.min(xs(hover.x) / W * 100, 60) + "%", top: (ys(hover.y) / H) * 100 + "%" }}>
          <div className="quote">{hover.text}</div><div className="tok">{hover.language} · correct answer: {hover.gold === "N0" ? "ordinary complaint" : `${hover.gold} ${MODE_SHORT[hover.gold]}`}</div>
        </div>
      )}
    </div>
  );
}
