import { useMemo, useState } from "react";
import * as d3 from "d3";
import type { Ctx } from "../App";
import { api, f2, MODE_HEX, MODE_SHORT, pct } from "../api";
import { ErrorBox, Loading, PageHead, Prov, useAsync } from "../components/ui";
import { Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { toast } from "../components/toast";

export default function Evaluation({ ctx }: { ctx: Ctx }) {
  const e = useAsync(() => api.evaluation(), []);
  if (e.loading && !e.data) return <div className="page"><Loading what="Loading evaluation" /></div>;
  if (e.error) return <div className="page"><ErrorBox error={e.error} onRetry={e.reload} /></div>;
  return <EvalView d={e.data} ctx={ctx} />;
}

function EvalView({ d, ctx }: { d: any; ctx: Ctx }) {
  const cz = d.confusion_zone;
  const pts = cz.points.filter((p: any) => p.kind === "report");
  const test = pts.filter((p: any) => p.split === "test");
  const [tau, setTau] = useState(cz.tau);
  const [view, setView] = useState<"strip" | "pca">("strip");
  const [hover, setHover] = useState<any>(null);
  const live = useMemo(() => {
    let tp = 0, fp = 0, fn = 0, tn = 0;
    test.forEach((p: any) => { const g = p.gold_label === "Structural Risk", pr = p.margin > tau; if (g && pr) tp++; else if (pr) fp++; else if (g) fn++; else tn++; });
    return { tp, fp, fn, tn, precision: tp / Math.max(1, tp + fp), recall: tp / Math.max(1, tp + fn) };
  }, [tau, test]);
  const curve = useMemo(() => d3.range(-0.2, 0.71, 0.01).map((t) => {
    let tp = 0, fp = 0, fn = 0;
    test.forEach((p: any) => { const g = p.gold_label === "Structural Risk", pr = p.margin > t; if (g && pr) tp++; else if (pr) fp++; else if (g) fn++; });
    return { t, p: tp / Math.max(1, tp + fp), r: tp / Math.max(1, tp + fn) };
  }), [test]);
  const cal = d.thresholds.find((t: any) => t.calibrated) || d.thresholds[1];
  return (
    <div className="page">
      <PageHead route="eval"
        title={<>Where it <em>fails</em>, in numbers</>}
        what={<>How often DaraarVec gets it right — and every case where it gets it wrong. It was graded on {d.n_test} test reports it had never seen, each with a known correct answer.</>}
        right={<><Prov k="SYNTHETIC" /><Prov k="RETROSPECTIVE_EXPERIMENT" /></>}
        how={{ steps: [
          <>A set of hand-written reports was labelled in advance with the <Term k="gold">correct answer</Term>.</>,
          <>It was split in two. One part (<Term k="calibration">calibration</Term>, {d.n_calib} reports) was used to choose the settings. The other ({d.n_test} reports) was kept hidden.</>,
          <>The system was then graded on the hidden part only, so the scores are honest.</>,
          <>Two scores matter: <Term k="precision">precision</Term> (are the alerts real?) and <Term k="recall">recall</Term> (are real problems caught?). Raising one usually lowers the other.</>,
        ], tech: <>Real Param 2 embeddings on a synthetic hand-labelled validation set (calibration n = {d.n_calib}, held-out test n = {d.n_test}). λ and τ fitted on the calibration split only; every number is the test split unless marked.</> }} />

      <div className="eval-plain">
        <div><span className="big">{Math.round(live.precision * 10)}<small>/10</small></span><span>alerts are <b>real problems</b><Info k="precision" /><br /><span className="dim">{live.fp} false alarm{live.fp === 1 ? "" : "s"} out of {live.tp + live.fp} alerts</span></span></div>
        <div><span className="big hot">{Math.round(live.recall * 10)}<small>/10</small></span><span>real problems are <b>caught</b><Info k="recall" /><br /><span className="dim">{live.fn} missed out of {live.tp + live.fn}</span></span></div>
        <div className="eval-note">At alert line <b>{tau.toFixed(2)}</b>{Math.abs(tau - cz.tau) < 0.001 ? " (the real setting)" : " (experimental — drag back to compare)"}, on {d.n_test} reports it had never seen. Move the slider under the chart to see the trade-off.</div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.4fr) minmax(0, 1fr)", gap: 14 }}>
        <div className="console void">
          <div className="hd"><b>Where right and wrong answers fall</b>
            <span style={{ flex: 1 }} />
            <button className="btn" aria-pressed={view === "pca"} title={view === "strip" ? "Switch to a 2-D meaning map of the same reports" : "Switch back to the before/after comparison"} onClick={() => setView(view === "strip" ? "pca" : "strip")}>{view === "strip" ? "Show as meaning map" : "Show before / after"}</button></div>
          <SectionHint>{view === "strip"
            ? <>Each dot is a test report: <span style={{ color: "var(--f1)" }}>orange = really structural</span>, grey = really routine. <b>Top row:</b> a naive score (similarity to any failure) — the two colours overlap badly. <b>Bottom row:</b> DaraarVec’s <Term k="margin">contrastive margin</Term> — they separate. Dots right of the orange line get flagged; white-ringed dots are mistakes.</>
            : <>The same reports on a 2-D <Term k="pca">meaning map</Term>. Structural and routine overlap here — the separation only appears in the margin score, not in this flattened view.</>}</SectionHint>
          {view === "strip" ? <Strip pts={pts} tau={tau} setHover={setHover} /> : <Pca pts={pts} anchors={cz.points.filter((p: any) => p.kind === "anchor")} tau={tau} setHover={setHover} evr={cz.explained_variance_ratio} />}
          <div className="scrub" style={{ gridTemplateColumns: "auto auto 1fr auto auto auto" }}>
            <span className="mono up" style={{ fontSize: 10 }}>Alert line (<Term k="tau">τ</Term>)</span>
            <span className="mono dim" style={{ fontSize: 9.5 }}>more alerts</span>
            <input type="range" min={-0.2} max={0.7} step={0.01} value={tau} onChange={(e) => setTau(+e.target.value)} aria-label="Alert line (tau): lower flags more reports" />
            <span className="mono dim" style={{ fontSize: 9.5 }}>fewer alerts</span>
            <span className="t">{tau.toFixed(2)} {Math.abs(tau - cz.tau) < 0.001 ? "· real setting" : ""}</span>
            <button className="btn" disabled={Math.abs(tau - cz.tau) < 0.001} onClick={() => { setTau(cz.tau); toast("Alert line reset", `Back to the real setting (${cz.tau}).`, "info"); }}>Reset</button>
          </div>
          {hover && <div className="tip" style={{ position: "fixed", right: 30, bottom: 30 }}><div className="quote">{hover.raw_text}</div>
            <div className="tok">{hover.language} · correct answer: {hover.gold_label} · strength {f2(hover.margin, 3)} → {hover.margin > tau ? "flagged" : "not flagged"} · {hover.split === "test" ? "test report" : "used for tuning"}</div></div>}
        </div>
        <div className="col">
          <div className="console">
            <div className="hd"><b>The trade-off</b><span style={{ flex: 1 }} /><span className="mono dim">test reports · λ {cz.lambda}</span></div>
            <div className="row">
              <div className="kpi"><span className="k">Precision<Info k="precision" /></span><span className="v">{pct(live.precision)}</span><span className="s">{live.fp} false alarms</span></div>
              <div className="kpi"><span className="k">Recall<Info k="recall" /></span><span className="v alert">{pct(live.recall)}</span><span className="s">{live.fn} missed</span></div>
            </div>
            <SectionHint>As the alert line moves right (stricter), precision rises and recall falls. The dashed yellow line is the current setting.</SectionHint>
            <PR curve={curve} tau={tau} />
          </div>
          <TechDetails label="Candidate alert lines compared">
            <div className="hd" style={{ padding: "4px 0" }}><b>PRD candidate thresholds</b> · test split</div>
            <table className="t">
              <thead><tr><th>τ</th><th>Precision</th><th>Recall</th><th>F1</th><th>FP</th><th>FN</th><th>Mode acc.</th></tr></thead>
              <tbody>{d.thresholds.map((t: any) => (
                <tr key={t.tau} style={{ background: t.calibrated ? "rgba(255,75,0,.07)" : undefined }}>
                  <td className="mono">{t.tau}{t.calibrated ? " ★" : ""}</td><td className="mono">{pct(t.precision)}</td><td className="mono">{pct(t.recall)}</td>
                  <td className="mono">{f2(t.f1)}</td><td className="mono">{t.fp}</td><td className="mono">{t.fn}</td><td className="mono">{pct(t.mode_accuracy)}</td></tr>))}</tbody>
            </table>
            <div className="mono dim" style={{ fontSize: 10.5, padding: "8px 0" }}>★ calibrated: {d.calibration.objective} on the calibration split. FP = false alarms, FN = missed, Mode acc. = share of caught reports given the right failure type.</div>
          </TechDetails>
        </div>
      </div>

      <div className="g3" style={{ marginTop: 14 }}>
        <Breakdown title="By language" data={cal.by_language} />
        <Breakdown title="By difficulty tier" data={cal.by_tier} />
        <div className="console">
          <div className="hd"><b>Every mistake, named</b><Info text="Each test report the system got wrong at the real setting, with its original text. Nothing is hidden." /></div>
          <div style={{ maxHeight: 340, overflow: "auto" }}>
            {!cal.false_negatives.length && !cal.false_positives.length && <div className="bd dim">No mistakes on the test set at this setting.</div>}
            {cal.false_negatives.map((x: any) => (
              <div key={x.token_id} style={{ padding: "8px 14px", borderBottom: "1px solid var(--line)" }}>
                <span className="chip" style={{ color: "var(--alert)" }} title="A real structural warning the system did not flag">MISSED · really {x.gold_failure_mode || x.gold} {MODE_SHORT[x.gold_failure_mode || x.gold] || ""}</span>
                <div className="quote" style={{ fontSize: 13, marginTop: 4 }}>{x.raw_text || x.text}</div>
                <div className="tok">{x.language} · {x.tier} · M {f2(x.margin, 3)} · nearest {x.nearest_failure_mode}</div>
              </div>
            ))}
            {cal.false_positives.map((x: any) => (
              <div key={x.token_id} style={{ padding: "8px 14px", borderBottom: "1px solid var(--line)" }}>
                <span className="chip" style={{ color: "var(--signal)" }} title="An ordinary complaint the system wrongly flagged">FALSE ALARM</span>
                <div className="quote" style={{ fontSize: 13, marginTop: 4 }}>{x.raw_text || x.text}</div>
                <div className="tok">{x.language} · {x.tier} · M {f2(x.margin, 3)} · nearest {x.nearest_failure_mode}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="paper" style={{ marginTop: 14 }}>
        <TechDetails paper label="Full evaluation reports (ablation & convergence validation)">
          <div className="g2">
            {["ablation.md", "lci_validation.md"].map((k) => d.reports_md[k] && (
              <div key={k} className="console"><div className="hd"><b>{k}</b> · generated by the evaluation harness</div><div className="bd"><Md src={d.reports_md[k]} /></div></div>
            ))}
          </div>
        </TechDetails>
      </div>
      <NextStep items={[
        { label: "Try to fool it", why: "Type your own tricky report in Signal Lab.", onClick: () => ctx.go("lab") },
        { label: "See the Morbi replay", why: "When would it have raised the alarm before the 2022 collapse?", onClick: () => ctx.go("replay", "replay", "MORBI_JHULTO_PUL") },
      ]} />
    </div>
  );
}

function Strip({ pts, tau, setHover }: any) {
  const W = 760, H = 380, pad = 40;
  const rows = [
    { key: "max_fail_cos", label: "NAIVE SCORE · similarity to any failure type (colours overlap)", y: 110 },
    { key: "margin", label: "DARAARVEC · structural vs ordinary complaint (colours separate)", y: 280 },
  ];
  const ext = (k: string) => d3.extent(pts, (p: any) => p[k]) as unknown as [number, number];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block" }} role="img" aria-label="Test reports scored two ways; hover dots to read them">
      {rows.map((row) => {
        const x = d3.scaleLinear().domain(ext(row.key)).nice().range([pad, W - pad]);
        return (
          <g key={row.key}>
            <text x={pad} y={row.y - 74} fill="var(--text-2)" fontFamily="var(--mono)" fontSize={10.5} letterSpacing={1}>{row.label}</text>
            <line x1={pad} x2={W - pad} y1={row.y + 50} y2={row.y + 50} stroke="rgba(237,231,223,.2)" />
            {x.ticks(8).map((t) => <text key={t} x={x(t)} y={row.y + 64} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={9} textAnchor="middle">{t.toFixed(1)}</text>)}
            {pts.map((p: any) => {
              const g = p.gold_label === "Structural Risk";
              const jit = ((parseInt(p.id.slice(-3), 10) % 37) / 37 - 0.5) * 70;
              const pred = row.key === "margin" ? p.margin > tau : null;
              const wrong = pred !== null && pred !== g;
              return <circle key={p.id} cx={x(p[row.key])} cy={row.y + jit * 0.6 + (g ? -14 : 14)} r={wrong ? 4.2 : 3}
                fill={g ? MODE_HEX.F1 : "#8b867e"} fillOpacity={p.split === "test" ? 0.9 : 0.35} stroke={wrong ? "#ede7df" : "none"} strokeWidth={1.2}
                onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)} style={{ transition: "r .2s" }} />;
            })}
            {row.key === "margin" && <g><line x1={x(tau)} x2={x(tau)} y1={row.y - 60} y2={row.y + 52} stroke="#ff4b00" strokeWidth={2} />
              <text x={x(tau) + 6} y={row.y - 50} fill="#ff4b00" fontFamily="var(--mono)" fontSize={11} fontWeight={700}>alert line {tau.toFixed(2)} → flagged</text></g>}
          </g>
        );
      })}
      <g fontFamily="var(--mono)" fontSize={10} fill="var(--text-2)" transform={`translate(${pad}, ${H - 8})`}>
        <circle cx={0} cy={-4} r={4} fill={MODE_HEX.F1} /><text x={8}>really structural (upper)</text>
        <circle cx={190} cy={-4} r={4} fill="#8b867e" /><text x={198}>really routine (lower)</text>
        <circle cx={360} cy={-4} r={4} fill="none" stroke="#ede7df" /><text x={368}>white ring = mistake · faded = used for tuning</text>
      </g>
    </svg>
  );
}

function Pca({ pts, anchors, tau, setHover, evr }: any) {
  const W = 760, H = 420, pad = 28;
  const all = [...pts, ...anchors];
  const x = d3.scaleLinear().domain(d3.extent(all, (p: any) => p.x) as any).nice().range([pad, W - pad]);
  const y = d3.scaleLinear().domain(d3.extent(all, (p: any) => p.y) as any).nice().range([H - pad, pad]);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block" }} role="img" aria-label="2-D meaning map of test reports">
      {pts.map((p: any) => {
        const g = p.gold_label === "Structural Risk", pr = p.margin > tau;
        return <circle key={p.id} cx={x(p.x)} cy={y(p.y)} r={pr !== g ? 4.4 : 3.2} fill={g ? MODE_HEX.F1 : "#8b867e"} fillOpacity={0.85}
          stroke={pr !== g ? "#ede7df" : "none"} onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)} />;
      })}
      {anchors.map((a: any) => <g key={a.id} transform={`translate(${x(a.x)},${y(a.y)})`}><rect x={-7} y={-7} width={14} height={14} transform="rotate(45)" fill="none" stroke={MODE_HEX[a.id]} strokeWidth={2} />
        <text x={10} y={4} fill={MODE_HEX[a.id]} fontFamily="var(--display)" fontSize={15}>{a.id}</text></g>)}
      <text x={pad} y={H - 6} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={10}>Meaning map (PCA, PC1 = {(evr[0] * 100).toFixed(1)}% of variance) — the colours overlap here; separation happens in the margin, not in 2-D.</text>
    </svg>
  );
}

function PR({ curve, tau }: { curve: any[]; tau: number }) {
  const W = 420, H = 162, p = 30;
  const x = d3.scaleLinear().domain([-0.2, 0.7]).range([p, W - 8]), y = d3.scaleLinear().domain([0, 1]).range([H - p, 8]);
  const line = (k: "p" | "r") => d3.line<any>().x((d) => x(d.t)).y((d) => y(d[k]))(curve)!;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block", padding: "4px 8px" }} role="img" aria-label="Precision and recall as the alert line moves">
      {[0, 0.5, 1].map((v) => <g key={v}><line x1={p} x2={W - 8} y1={y(v)} y2={y(v)} stroke="rgba(237,231,223,.08)" /><text x={2} y={y(v) + 3} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={9}>{v}</text></g>)}
      <path d={line("p")} fill="none" stroke="#ede7df" strokeWidth={1.6} />
      <path d={line("r")} fill="none" stroke="#ff4b00" strokeWidth={1.6} />
      <line x1={x(tau)} x2={x(tau)} y1={8} y2={H - p} stroke="#e6d14a" strokeDasharray="3 3" />
      <text x={p} y={H - 14} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={8.5}>← more alerts            alert line (τ)            fewer alerts →</text>
      <text x={p} y={H - 2} fill="var(--text-2)" fontFamily="var(--mono)" fontSize={9.5}>— precision   <tspan fill="#ff4b00">— recall</tspan>   (score 0–1, test reports)</text>
    </svg>
  );
}

function Breakdown({ title, data }: { title: string; data: Record<string, any> }) {
  const rows = Object.entries(data).sort((a: any, b: any) => b[1].n - a[1].n);
  return (
    <div className="console">
      <div className="hd"><b>{title}</b><span style={{ flex: 1 }} /><span className="mono dim">caught / precision</span></div>
      <div className="bd col" style={{ gap: 7 }}>
        {rows.map(([k, v]: any) => (
          <div key={k} style={{ display: "grid", gridTemplateColumns: "140px 1fr 70px", gap: 10, alignItems: "center", fontSize: 11.5 }}>
            <span className="mono">{k} <span className="dim">n={v.n}</span></span>
            <div style={{ height: 8, background: "var(--graphite-3)", position: "relative" }}>
              {v.n_structural > 0 && <div style={{ position: "absolute", inset: 0, width: `${(v.recall ?? 0) * 100}%`, background: "var(--alert)" }} />}
            </div>
            <span className="mono tnum" style={{ textAlign: "right" }}>{v.n_structural > 0 ? pct(v.recall) : "—"} / {v.tp + v.fp > 0 ? pct(v.precision) : "—"}</span>
          </div>
        ))}
        <div className="mono dim" style={{ fontSize: 10 }}>Bar = share of real problems caught. Few reports per group (n), so read these as anecdotes, not guarantees.</div>
      </div>
    </div>
  );
}

/** Minimal markdown: headings, tables, bullets, paragraphs. Enough for the generated reports. */
function Md({ src }: { src: string }) {
  const lines = src.split("\n").filter((l) => !l.startsWith("<!--"));
  const out: any[] = [];
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith("|")) {
      const tbl: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) { if (!/^\|[-| ]+\|$/.test(lines[i])) tbl.push(lines[i].split("|").slice(1, -1).map((c) => c.trim())); i++; }
      i--;
      out.push(<table key={i} className="t" style={{ fontSize: 11, margin: "8px 0" }}><thead><tr>{tbl[0].map((c, j) => <th key={j}>{c}</th>)}</tr></thead>
        <tbody>{tbl.slice(1).map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k} className={k ? "mono" : ""} dangerouslySetInnerHTML={{ __html: esc(c).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>") }} />)}</tr>)}</tbody></table>);
    } else if (l.startsWith("#")) out.push(<div key={i} className="mono up" style={{ fontSize: 11, margin: "12px 0 4px", color: "var(--text)" }}>{l.replace(/^#+\s*/, "")}</div>);
    else if (l.startsWith("- ")) out.push(<div key={i} style={{ fontSize: 12, color: "var(--text-2)", paddingLeft: 10 }} dangerouslySetInnerHTML={{ __html: "· " + esc(l.slice(2)).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>") }} />);
    else if (l.trim()) out.push(<p key={i} style={{ fontSize: 12, color: "var(--text-2)", margin: "4px 0" }}>{l}</p>);
  }
  return <div>{out}</div>;
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

