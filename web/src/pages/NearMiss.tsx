import { useMemo, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, MODES } from "../api";
import { ErrorBox, Loading, ModeChip, PageHead, Prov, Script, useAsync } from "../components/ui";
import { clickable, Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { toast } from "../components/toast";

const S = 560, C = S / 2, RMAX = 236, MHI = 0.75, MLO = -0.35;
const rOf = (m: number) => ((MHI - Math.max(MLO, Math.min(MHI, m))) / (MHI - MLO)) * RMAX; // high margin → centre
const mOf = (r: number) => MHI - (r / RMAX) * (MHI - MLO);
function jitter(id: string) { let h = 7; for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0; return (h % 1000) / 1000; }

export default function NearMiss({ ctx }: { ctx: Ctx }) {
  const b = useAsync(() => api.batch(ctx.bid), [ctx.bid]);
  if (b.loading && !b.data) return <div className="page"><Loading what="Sweeping threshold band" /></div>;
  if (b.error) return <div className="page"><ErrorBox error={b.error} onRetry={b.reload} /></div>;
  return <NMView d={b.data} ctx={ctx} />;
}

function NMView({ d, ctx }: { d: any; ctx: Ctx }) {
  const tau0 = d.params.tau;
  const [tau, setTau] = useState(tau0);
  const [hover, setHover] = useState<any>(null);
  const [sel, setSel] = useState<any>(d.near_misses[0] || null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef(false);
  const rows = d.rows.filter((r: any) => r.classification);
  const hasGold = rows.some((r: any) => r.label_gold_failure_mode);
  const diff = useMemo(() => {
    const gained = rows.filter((r: any) => r.margin_score > tau && !(r.margin_score > tau0));
    const lost = rows.filter((r: any) => !(r.margin_score > tau) && r.margin_score > tau0);
    const g = (x: any[]) => x.filter((r) => r.label_gold_failure_mode && r.label_gold_failure_mode !== "N0").length;
    return { gained, lost, gainedTrue: g(gained), lostTrue: g(lost) };
  }, [tau, rows]);
  const onMove = (e: React.PointerEvent) => {
    if (!drag.current || !svg.current) return;
    const r = svg.current.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * S - C, y = ((e.clientY - r.top) / r.height) * S - C;
    setTau(Math.round(mOf(Math.min(RMAX, Math.hypot(x, y))) * 100) / 100);
  };
  const sector = (m: string) => MODES.indexOf(m as any);
  const pos = (r: any) => {
    const k = sector(r.nearest_failure_mode), a = -Math.PI / 2 + (k + 0.12 + jitter(r.token_id) * 0.76) * (2 * Math.PI / 5);
    const rr = rOf(r.margin_score);
    return [C + Math.cos(a) * rr, C + Math.sin(a) * rr];
  };
  return (
    <div className="page">
      <PageHead route="nearmiss"
        title={<>What almost <em>crossed</em> the line</>}
        what={<>Reports that came <b>close</b> to being flagged as structural, but didn’t. They aren’t thrown away: each waits here with a plain reason why it wasn’t flagged, and what would change that. <b>{d.near_misses.length}</b> are waiting for review.</>}
        how={{ steps: [
          <>Every report gets a strength score: how much more it sounds like a structural problem than an ordinary complaint (the <Term k="margin">contrastive margin</Term>).</>,
          <>Reports above the <Term k="tau">alert line</Term> are flagged. Those just below it are <Term k="nearmiss">near-misses</Term>.</>,
          <>On the radar, the <b>direction</b> of a dot is the failure type it leans toward; the <b>closer to the centre</b>, the stronger it is.</>,
          <>Drag the orange ring (or use the slider) to see what would change if the alert line moved. This is only an experiment — the real setting doesn’t change.</>,
        ], tech: <>Near-miss band: τ − 0.12 &lt; M ≤ τ, same nearest mode. Calibrated τ = {tau0} (max recall s.t. precision ≥ 0.80 on the calibration split). Radius maps M ∈ [{MLO}, {MHI}] linearly, high M at the centre.</> }}
        right={<><Prov k={d.synthetic ? "SYNTHETIC" : "UPLOADED"} /><Prov k="RETROSPECTIVE_EXPERIMENT" /></>} />
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)", gap: 14 }}>
        <div className="console void ticks">
          <div className="hd"><b>Radar</b><span style={{ flex: 1 }} />direction = failure type · nearer centre = more alarming</div>
          <SectionHint>Dots <b>inside the orange ring</b> would be flagged. <b>Drag the ring</b> (or use the slider on the right) to move the alert line. Click a dot to read its report.</SectionHint>
          <svg ref={svg} viewBox={`0 0 ${S} ${S}`} style={{ width: "100%", display: "block", touchAction: "none" }} role="img" aria-label="Radar of reports by failure type and strength, with a draggable alert-line ring"
            onPointerMove={onMove} onPointerUp={() => (drag.current = false)} onPointerLeave={() => (drag.current = false)}>
            {MODES.map((m, k) => {
              const a0 = -Math.PI / 2 + k * (2 * Math.PI / 5), a1 = a0 + 2 * Math.PI / 5, am = (a0 + a1) / 2;
              return (
                <g key={m}>
                  <line x1={C} y1={C} x2={C + Math.cos(a0) * (RMAX + 10)} y2={C + Math.sin(a0) * (RMAX + 10)} stroke="rgba(237,231,223,.1)" />
                  <text x={C + Math.cos(am) * (RMAX + 22)} y={C + Math.sin(am) * (RMAX + 22) + 5} textAnchor="middle" fill={MODE_HEX[m]} fontFamily="var(--display)" fontSize={18}>{m}</text>
                </g>
              );
            })}
            {[0.6, 0.4, 0.2, 0, -0.2].map((m) => (
              <g key={m}><circle cx={C} cy={C} r={rOf(m)} fill="none" stroke="rgba(237,231,223,.07)" />
                <text x={C + 4} y={C - rOf(m) - 3} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={9}>{m.toFixed(1)}</text></g>
            ))}
            {/* near-miss band at the calibrated τ */}
            <circle cx={C} cy={C} r={(rOf(tau0 - 0.12) + rOf(tau0)) / 2} fill="none" stroke="#e6d14a" strokeOpacity={0.09} strokeWidth={rOf(tau0 - 0.12) - rOf(tau0)} />
            <circle cx={C} cy={C} r={rOf(tau0)} fill="none" stroke="var(--text-2)" strokeDasharray="2 4" />
            <circle cx={C} cy={C} r={rOf(tau)} fill="rgba(255,75,0,.05)" stroke="#ff4b00" strokeWidth={2} />
            <circle cx={C} cy={C} r={rOf(tau)} fill="none" stroke="transparent" strokeWidth={18} style={{ cursor: "grab" }}
              onPointerDown={(e) => { drag.current = true; (e.target as Element).setPointerCapture?.(e.pointerId); }}><title>Drag to move the alert line</title></circle>
            <text x={C + rOf(tau) * 0.71 + 6} y={C - rOf(tau) * 0.71 - 6} fill="#ff4b00" fontFamily="var(--mono)" fontSize={11} fontWeight={700}>alert line {tau.toFixed(2)} ⇲ drag</text>
            {rows.map((r: any) => {
              const [x, y] = pos(r);
              const inside = r.margin_score > tau;
              const gold = r.label_gold_failure_mode;
              const col = inside ? MODE_HEX[r.nearest_failure_mode] : r.near_miss ? "#e6d14a" : "#5a5650";
              return (
                <g key={r.token_id} transform={`translate(${x},${y})`} style={{ cursor: "pointer", transition: "opacity .3s" }}
                  onMouseEnter={() => setHover(r)} onMouseLeave={() => setHover(null)} {...clickable(() => setSel(r), `Report ${r.token_id}, leans toward ${MODE_SHORT[r.nearest_failure_mode]}`)} tabIndex={r.near_miss ? 0 : -1}>
                  {gold && gold !== "N0" && !inside && <circle r={7} fill="none" stroke="#ff4b00" strokeOpacity={0.6} />}
                  <circle r={inside ? 3.6 : 3} fill={col} stroke={sel?.token_id === r.token_id ? "#ede7df" : "none"} strokeWidth={1.5} />
                </g>
              );
            })}
          </svg>
          <div className="legend" style={{ padding: "0 14px 12px" }}>
            <span><i className="dot" style={{ background: "var(--f1)" }} />inside ring: would be flagged</span>
            <span><i className="dot" style={{ background: "#e6d14a" }} />near-miss (yellow band)</span>
            <span><i className="dot" style={{ background: "#5a5650" }} />routine</span>
            {hasGold && <span><i className="dot" style={{ border: "1.5px solid #ff4b00" }} />orange halo: really structural, but missed</span>}
            {MODES.map((m) => <span key={m} style={{ color: MODE_HEX[m] }}>{m} {MODE_SHORT[m]}</span>)}
          </div>
        </div>
        <div className="col">
          <div className="console">
            <div className="hd"><b>What if the alert line moved?</b><span style={{ flex: 1 }} /><button className="btn" disabled={tau === tau0} title="Put the alert line back to the setting the system really uses" onClick={() => { setTau(tau0); toast("Alert line reset", `Back to the calibrated setting (${tau0}).`, "info"); }}>Reset to {tau0}</button></div>
            <label className="row center" style={{ gap: 12, padding: "12px 14px 0" }}>
              <span className="mono up" style={{ fontSize: 10, whiteSpace: "nowrap" }}>Alert line (<Term k="tau">τ</Term>)</span>
              <span className="mono dim" style={{ fontSize: 10 }}>more alerts</span>
              <input type="range" min={-0.2} max={0.6} step={0.01} value={tau} onChange={(e) => setTau(+e.target.value)} aria-label="Alert line (tau): lower means more reports flagged" />
              <span className="mono dim" style={{ fontSize: 10 }}>fewer alerts</span>
              <b className="mono" style={{ color: "var(--alert)", minWidth: 40 }}>{tau.toFixed(2)}</b>
            </label>
            <p className="plain-lead" style={{ margin: "10px 14px 0", fontSize: 13.5 }}>
              {tau === tau0 ? <>This is the real setting. Move the ring or slider to explore.</>
                : <>At <b>{tau.toFixed(2)}</b>, {diff.gained.length ? <><b>{diff.gained.length}</b> more report{diff.gained.length === 1 ? "" : "s"} would be flagged</> : "no extra reports would be flagged"}
                  {diff.lost.length ? <> and <b>{diff.lost.length}</b> would stop being flagged</> : ""}.
                  {hasGold && (diff.gained.length || diff.lost.length) ? <> Of those, {diff.gainedTrue} new and {diff.lostTrue} dropped are truly structural.</> : ""}</>}
            </p>
            <div className="row">
              <div className="kpi"><span className="k">Newly flagged</span><span className="v alert">{diff.gained.length}</span><span className="s">{hasGold ? `${diff.gainedTrue} truly structural` : "no answer key"}</span></div>
              <div className="kpi"><span className="k">No longer flagged</span><span className="v">{diff.lost.length}</span><span className="s">{hasGold ? `${diff.lostTrue} truly structural` : "no answer key"}</span></div>
              <div className="kpi"><span className="k">Waiting for review</span><span className="v sig">{d.near_misses.length}</span><span className="s">at the real setting</span></div>
            </div>
            <div className="caveat" style={{ margin: 12 }}>This is only an experiment — the system keeps using {tau0}, chosen on separate test data to catch as many real problems as possible while keeping at least 8 in 10 alerts genuine.{" "}
              <button className="btn" style={{ padding: "2px 8px", fontSize: 10, marginLeft: 4 }} onClick={() => ctx.go("eval")}>See Precision &amp; Recall →</button></div>
          </div>
          <div className="console" style={{ flex: 1 }}>
            <div className="hd"><b>Review queue</b> · {d.near_misses.length} borderline reports<Info text="Reports that fell just short of the alert line (within 0.12 below it). Click one to see why it wasn’t flagged and what would change that." /></div>
            <div style={{ maxHeight: 520, overflow: "auto" }}>
              {d.near_misses.map((r: any) => (
                <div key={r.token_id} {...clickable(() => setSel(r), `Show why ${r.token_id} wasn’t flagged`)} aria-expanded={sel?.token_id === r.token_id} style={{ padding: "12px 14px", borderBottom: "1px solid var(--line)", cursor: "pointer", background: sel?.token_id === r.token_id ? "rgba(230,209,74,.06)" : undefined }}>
                  <div className="row center" style={{ gap: 8 }}>
                    <ModeChip m={r.nearest_failure_mode} /><Script s={r.script} /><span className="tok">{r.token_id} · {fmtT(r.timestamp)}</span>
                    <span style={{ flex: 1 }} /><span className="mono sig" style={{ fontSize: 11 }} title="How far below the alert line this report fell">short by {f2(r.near_miss_explain.gap, 3)}</span>
                  </div>
                  <div className="quote" style={{ marginTop: 6 }}>{r.raw_text}</div>
                  {sel?.token_id === r.token_id && (
                    <div className="mono" style={{ fontSize: 11, marginTop: 8, color: "var(--text-2)", lineHeight: 1.6 }}>
                      <div style={{ color: "var(--text)", fontFamily: "var(--body)", fontSize: 13 }}>Leans toward <b>{MODE_SHORT[r.nearest_failure_mode]}</b>, but not strongly enough to flag on its own.</div>
                      <div className="mono up dim" style={{ fontSize: 9.5, marginTop: 6 }}>Why not flagged</div>
                      {r.near_miss_explain.why_not}
                      <div className="mono up dim" style={{ fontSize: 9.5, marginTop: 6 }}>What would change it</div>
                      {r.near_miss_explain.would_change.map((s: string, i: number) => <div key={i} style={{ color: "var(--text)" }}>→ {s}</div>)}
                      <div>second-closest type: {r.near_miss_explain.runner_up} ({MODE_SHORT[r.near_miss_explain.runner_up]})</div>
                      {r.label_gold_failure_mode && <div className="sig">correct answer (demo answer key): {r.label_gold_failure_mode === "N0" ? "ordinary complaint" : `${r.label_gold_failure_mode} ${MODE_SHORT[r.label_gold_failure_mode]}`}</div>}
                    </div>
                  )}
                </div>
              ))}
              {!d.near_misses.length && <div className="bd dim">No borderline reports in this batch — every report was clearly structural or clearly routine. Nothing to review.</div>}
              {d.near_misses.length > 0 && !sel && <div className="bd dim">Click a report to see why it wasn’t flagged.</div>}
            </div>
          </div>
        </div>
      </div>
      {hover && (
        <div className="tip" style={{ right: 30, bottom: 30 }}>
          <div className="quote">{hover.raw_text}</div>
          <div className="tok">{hover.token_id} · strength {f2(hover.margin_score, 3)} (alert line {tau.toFixed(2)}) · leans toward {MODE_SHORT[hover.nearest_failure_mode]}{hover.label_gold_failure_mode ? ` · answer key: ${hover.label_gold_failure_mode}` : ""}</div>
        </div>
      )}
      <NextStep items={[
        { label: "Open the full queue", why: "See near-misses alongside structural and routine reports in Batch Triage.", onClick: () => ctx.go("triage") },
        { label: "How the alert line was chosen", why: "Precision, recall and the trade-off behind τ.", onClick: () => ctx.go("eval") },
      ]} />
    </div>
  );
}
