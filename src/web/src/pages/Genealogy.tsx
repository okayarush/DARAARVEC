import { useEffect, useMemo, useState } from "react";
import * as d3 from "d3";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, MODES, scriptShort } from "../api";
import { ErrorBox, Loading, Lvl, PageHead, Prov, Scrubber, useAsync } from "../components/ui";
import { clickable, Empty, Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";

export default function Genealogy({ ctx }: { ctx: Ctx }) {
  const a = useAsync(() => (ctx.aid ? api.asset(ctx.bid, ctx.aid) : Promise.resolve(null)), [ctx.bid, ctx.aid]);
  if (a.loading && !a.data) return <div className="page"><Loading what="Tracing how reports connect" /></div>;
  if (a.error) return <div className="page"><ErrorBox error={a.error} onRetry={a.reload} /></div>;
  const n = a.data?.genealogy?.nodes?.filter((x: any) => x.kind === "report").length || 0;
  if (!a.data || !n) return (
    <div className="page">
      <PageHead route="genealogy" title={<>How scattered reports <em>converge</em></>}
        what="See how separate citizen reports about one asset join up into the same developing incident." />
      <Empty paper title={a.data ? "No structural reports for this asset yet" : "No asset selected"}
        body={a.data ? "There is nothing to connect: none of this asset’s reports describe a structural problem. That’s good news. Pick an AMBER or RED asset to see a network." : "Choose an asset from the ‘Asset’ menu in the top bar, or pick one in the Command Centre."}
        action={<button className="btn solid" onClick={() => ctx.go("command")}>Pick an asset in Command Centre →</button>} />
    </div>
  );
  return <GenealogyView d={a.data} ctx={ctx} />;
}

const W = 1180, H = 560, LEFT = 70, RIGHT = 200;

function GenealogyView({ d, ctx }: { d: any; ctx: Ctx }) {
  const g = d.genealogy;
  const reports = g.nodes.filter((n: any) => n.kind === "report");
  const times = reports.map((n: any) => +new Date(n.timestamp));
  const t0 = Math.min(...times), t1 = Math.max(...times);
  const steps = 80;
  const [step, setStep] = useState(steps);
  const [playing, setPlaying] = useState(false);
  const [iso, setIso] = useState<string | null>(null);
  const [hover, setHover] = useState<any>(null);
  const tNow = t0 + ((t1 - t0) * step) / steps;

  const modes = MODES.filter((m) => g.nodes.some((n: any) => n.kind === "mode" && n.mode === m));
  const laneY = (m: string) => 50 + (modes.indexOf(m as any) + 0.5) * ((H - 90) / Math.max(1, modes.length));
  const xs = useMemo(() => d3.scaleTime().domain([t0, t1 || t0 + 1]).range([LEFT, W - RIGHT]), [t0, t1]);

  const layout = useMemo(() => {
    const nodes = g.nodes.map((n: any) => ({ ...n }));
    const byId = new Map(nodes.map((n: any) => [n.id, n]));
    nodes.forEach((n: any) => {
      if (n.kind === "mode") { n.fx = W - RIGHT + 50; n.fy = laneY(n.mode); }
      if (n.kind === "report") { n.tx = xs(+new Date(n.timestamp)); n.ty = laneY(n.mode || n.nearest_mode) + (n.near_miss ? 26 : 0); n.x = n.tx; n.y = n.ty; }
      if (n.kind === "cluster") { n.tx = xs(+new Date(n.first_seen)); n.ty = laneY(n.mode) - 22; n.x = n.tx; n.y = n.ty; }
    });
    const links = g.edges.filter((e: any) => e.kind !== "attributes").map((e: any) => ({ source: e.source, target: e.target, kind: e.kind }));
    const sim = d3.forceSimulation(nodes as any)
      .force("x", d3.forceX((n: any) => n.tx ?? n.fx).strength(0.9))
      .force("y", d3.forceY((n: any) => n.ty ?? n.fy).strength(0.35))
      .force("collide", d3.forceCollide((n: any) => (n.kind === "cluster" ? 9 : 7)))
      .force("link", d3.forceLink(links).id((n: any) => n.id).strength((l: any) => (l.kind === "member" ? 0.5 : 0.04)).distance(18))
      .stop();
    for (let i = 0; i < 260; i++) sim.tick();
    return byId as Map<string, any>;
  }, [g]);

  const visible = (t: string) => +new Date(t) <= tNow + 1;
  const lineage = useMemo(() => {
    if (!iso) return null;
    const keep = new Set<string>([`mode:${iso}`]);
    g.nodes.forEach((n: any) => { if ((n.kind === "report" && (n.mode === iso || (n.near_miss && n.nearest_mode === iso))) || (n.kind === "cluster" && n.mode === iso)) keep.add(n.id); });
    return keep;
  }, [iso, g]);
  const dim = (id: string) => (lineage && !lineage.has(id) ? 0.12 : 1);

  const stats = useMemo(() => {
    const e = g.edges;
    return {
      reports: reports.filter((n: any) => !n.near_miss).length, near: reports.filter((n: any) => n.near_miss).length,
      clusters: g.nodes.filter((n: any) => n.kind === "cluster").length,
      echo: e.filter((x: any) => x.kind === "echo").length, xl: e.filter((x: any) => x.kind === "echo" && x.cross_lingual).length,
      conv: e.filter((x: any) => x.kind === "convergent").length, convxl: e.filter((x: any) => x.kind === "convergent" && x.cross_lingual).length,
      scripts: new Set(reports.map((n: any) => n.script)).size,
    };
  }, [g]);

  const curve = (a: any, b: any, bend = 0.25) => {
    const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2, dx = b.x - a.x, dy = b.y - a.y;
    return `M${a.x},${a.y} Q${mx - dy * bend},${my + dx * bend} ${b.x},${b.y}`;
  };
  const tickStep = Math.max(6, Math.ceil((t1 - t0) / 3.6e6 / 9 / 6) * 6) * 3.6e6;
  const days = d3.range(Math.ceil(t0 / tickStep) * tickStep, t1, tickStep).map((t) => new Date(t));

  return (
    <div className="page">
      <PageHead route="genealogy"
        title={<>How scattered reports <em>converge</em></>}
        what={<>Every dot is one citizen’s report about <b>{d.asset.asset_id}</b>, placed by <b>when</b> it arrived (left → right) and <b>what kind of failure</b> it describes (one row per type). Lines show reports that describe the same thing.</>}
        how={{ steps: [
          <>Each report is matched to one failure type, so it sits in that type’s row.</>,
          <>Reports about the <b>same physical problem</b> — even in different languages — are joined into an <Term k="cluster">incident</Term>.</>,
          <>A grey dashed line is an <Term k="echo">echo</Term>: the same observation retold. Echoes don’t add extra weight.</>,
          <>An orange line is <b>convergence</b>: different people independently reporting the same type of problem within 3 days. That is what makes a warning credible.</>,
          <>Press ▶ below the graph to watch the incident grow report by report.</>,
        ] }}
        right={<><Lvl l={d.asset.alert_level} /><Prov k={d.synthetic ? "SYNTHETIC" : "UPLOADED"} /><Prov k="RETROSPECTIVE_EXPERIMENT" /></>} />
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) 300px", gap: 14 }}>
        <div className="console void" style={{ overflow: "hidden" }}>
          <div className="hd"><b>{d.asset.asset_id}</b> · {d.asset.location}<span style={{ flex: 1 }} /></div>
          <div className="row wrap center" style={{ gap: 6, padding: "8px 14px", borderBottom: "1px solid var(--line)" }} role="group" aria-label="Focus on one failure type">
            <span className="mono up dim" style={{ fontSize: 10 }}>Focus on one type:</span>
            <button className={`btn ${!iso ? "solid" : ""}`} style={{ padding: "4px 8px", fontSize: 10 }} aria-pressed={!iso} onClick={() => setIso(null)}>All</button>
            {modes.map((m) => (
              <button key={m} className="btn" aria-pressed={iso === m} onClick={() => setIso(iso === m ? null : m)} title={`Show only reports about ${MODE_SHORT[m]}`}
                style={{ padding: "4px 8px", fontSize: 10, color: iso === m ? "var(--void)" : MODE_HEX[m], background: iso === m ? MODE_HEX[m] : undefined, borderColor: MODE_HEX[m] }}>{m} · {MODE_SHORT[m]}</button>
            ))}
          </div>
          <div className="legend" style={{ padding: "8px 14px 0" }}>
            <span><i className="dot" style={{ background: "var(--f1)" }} />report (colour = failure type)</span>
            <span><i className="dot" style={{ border: "1px dashed var(--signal)" }} />near-miss</span>
            <span><i style={{ width: 18, height: 2, background: "var(--alert)" }} />independent people agree</span>
            <span><i style={{ width: 18, borderTop: "1.5px dashed var(--text-2)" }} />echo (same thing retold)</span>
            <span><i style={{ width: 18, borderTop: "1.5px dotted var(--signal)" }} />weak link (below threshold)</span>
            <span className="dim">Hover dots and lines for details</span>
          </div>
          <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block" }} className="grid-bg" role="img" aria-label={`Network of ${reports.length} reports over time, grouped by failure type`}>
            <defs>
              <filter id="g-glow"><feGaussianBlur stdDeviation="2.5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
            </defs>
            {days.map((t) => (
              <g key={+t}><line x1={xs(t)} x2={xs(t)} y1={30} y2={H - 30} stroke="rgba(237,231,223,.06)" />
                <text x={xs(t)} y={H - 14} fill="var(--text-3)" fontFamily="var(--mono)" fontSize={10} textAnchor="middle">{fmtT(t.toISOString())}</text></g>
            ))}
            {modes.map((m) => (
              <g key={m}>
                <line x1={LEFT - 20} x2={W - RIGHT + 60} y1={laneY(m)} y2={laneY(m)} stroke={MODE_HEX[m]} strokeOpacity={0.12} strokeDasharray="2 6" />
                <text x={12} y={laneY(m) + 5} fill={MODE_HEX[m]} fontFamily="var(--display)" fontSize={18} opacity={dim(`mode:${m}`)}>{m}</text>
              </g>
            ))}
            {/* now-line */}
            <line x1={xs(tNow)} x2={xs(tNow)} y1={28} y2={H - 28} stroke="var(--alert)" strokeWidth={1} opacity={step < steps ? 0.8 : 0} />
            {g.edges.map((e: any, i: number) => {
              const a = layout.get(e.source), b = layout.get(e.target);
              if (!a || !b || !visible(e.t)) return null;
              const op = Math.min(dim(e.source), dim(e.target));
              if (e.kind === "member") return <path key={i} d={`M${a.x},${a.y}L${b.x},${b.y}`} stroke="rgba(237,231,223,.18)" strokeWidth={0.8} opacity={op} className="edge-in" />;
              if (e.kind === "attributes") return <path key={i} d={curve(a, b, 0.08)} stroke={MODE_HEX[b.mode]} strokeOpacity={0.28} strokeWidth={1.2} fill="none" opacity={op} className="edge-in" pathLength={1} />;
              if (e.kind === "sub_threshold") return <path key={i} d={curve(a, b, 0.05)} stroke="#e6d14a" strokeOpacity={0.25} strokeDasharray="2 5" fill="none" opacity={op} />;
              const conv = e.kind === "convergent";
              return (
                <g key={i} opacity={op} onMouseEnter={(ev) => setHover({ e, x: ev.clientX, y: ev.clientY, a, b })} onMouseLeave={() => setHover(null)} style={{ cursor: "help" }}>
                  <path d={curve(a, b, conv ? 0.35 : 0.18)} stroke="transparent" strokeWidth={10} fill="none" />
                  <path d={curve(a, b, conv ? 0.35 : 0.18)} fill="none" pathLength={1} className="edge-in"
                    stroke={conv ? "var(--alert)" : "rgba(237,231,223,.55)"} strokeWidth={conv ? 1.2 + e.weight * 2 : 1}
                    strokeDasharray={conv ? undefined : "0.02 0.015"} filter={conv ? "url(#g-glow)" : undefined} />
                  {conv && <path d={curve(a, b, 0.35)} fill="none" stroke="#ffd2bd" strokeWidth={1.4} strokeDasharray="0.03 0.97" pathLength={1} className="flow" />}
                </g>
              );
            })}
            {[...layout.values()].map((n: any) => {
              if (n.kind === "mode") {
                const on = iso === n.mode;
                return (
                  <g key={n.id} transform={`translate(${n.x},${n.y})`} style={{ cursor: "pointer" }} opacity={dim(n.id)}
                    {...clickable(() => setIso(on ? null : n.mode), `${on ? "Show all types" : `Focus on ${MODE_SHORT[n.mode]}`}`)}>
                    <title>{on ? "Click to show all types" : `Click to focus on ${MODE_SHORT[n.mode]}`}</title>
                    <rect x={-16} y={-16} width={32} height={32} fill={on ? MODE_HEX[n.mode] : "var(--void)"} stroke={MODE_HEX[n.mode]} strokeWidth={2} transform="rotate(45)" />
                    <text x={30} y={-2} fill={MODE_HEX[n.mode]} fontFamily="var(--display)" fontSize={17}>{n.mode}</text>
                    <text x={30} y={13} fill="var(--text-2)" fontFamily="var(--mono)" fontSize={9.5}>{MODE_SHORT[n.mode].toUpperCase()}</text>
                  </g>
                );
              }
              if (n.kind === "cluster") {
                if (!visible(n.first_seen)) return null;
                return <rect key={n.id} x={n.x - 4} y={n.y - 4} width={8} height={8} fill="none" stroke={MODE_HEX[n.mode]} strokeWidth={1} opacity={dim(n.id) * 0.8} transform={`rotate(45 ${n.x} ${n.y})`} />;
              }
              if (!visible(n.timestamp)) return null;
              const col = n.near_miss ? "#e6d14a" : MODE_HEX[n.mode];
              return (
                <g key={n.id} transform={`translate(${n.x},${n.y})`} opacity={dim(n.id)} className="node-in"
                  onMouseEnter={(ev) => setHover({ n, x: ev.clientX, y: ev.clientY })} onMouseLeave={() => setHover(null)} style={{ cursor: "help" }}>
                  {n.near_miss ? <circle r={4.5} fill="var(--void)" stroke={col} strokeDasharray="2 2" /> : <circle r={5} fill={col} stroke="var(--void)" strokeWidth={1.5} />}
                  <text y={-8} textAnchor="middle" fill="var(--text-3)" fontFamily="var(--mono)" fontSize={7.5}>{scriptShort(n.script)}</text>
                </g>
              );
            })}
            <style>{`.edge-in{stroke-dashoffset:0;animation:edgeDraw 1s var(--ease-out)} @keyframes edgeDraw{from{stroke-dashoffset:1;opacity:0}}
              .node-in{animation:nodeIn .5s var(--ease-expo)} @keyframes nodeIn{from{opacity:0}}
              .flow{animation:flow 2.4s linear infinite} @keyframes flow{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}`}</style>
          </svg>
          <Scrubber max={steps} value={step} onChange={setStep} playing={playing} setPlaying={setPlaying} label={fmtT(new Date(tNow).toISOString())}
            marks={[d.asset.first_amber && { at: ((+new Date(d.asset.first_amber) - t0) / (t1 - t0)) * steps, color: "var(--signal)", title: "first AMBER" },
              d.asset.first_red && { at: ((+new Date(d.asset.first_red) - t0) / (t1 - t0)) * steps, color: "var(--alert)", title: "first RED" }].filter(Boolean) as any} />
          <div className="hintline" style={{ padding: "0 14px 10px" }}>▶ plays the reports in arrival order · drag the slider to any moment · <span style={{ color: "var(--signal)" }}>■</span> first AMBER <span style={{ color: "var(--alert)" }}>■</span> first RED</div>
        </div>
        <div className="col">
          <div className="console">
            <div className="hd"><b>In numbers</b></div>
            <div className="bd col" style={{ gap: 10 }}>
              <Stat k="Structural reports" v={stats.reports} s={`in ${stats.scripts} writing systems`} />
              <Stat k="Separate incidents" v={stats.clusters} s="distinct physical problems" info="cluster" />
              <Stat k="Echoes" v={stats.echo} s={`${stats.xl} retold in another language`} info="echo" />
              <Stat k="Independent agreement" v={stats.conv} s={`${stats.convxl} across languages, within 3 days`} hot
                infoText="Pairs of reports from different incidents that point to the same failure type within 72 hours. This is the strongest sign that a warning is real." />
              <Stat k="Near-misses" v={stats.near} s="almost alarming, not escalated" info="nearmiss" />
            </div>
          </div>
          <div className="console">
            <div className="hd"><b><Term k="lci">Language Convergence</Term></b></div>
            <SectionHint>How many different languages independently describe the same problem. More languages = harder to dismiss as one person’s worry.</SectionHint>
            <div className="bd">
              <div className="col" style={{ gap: 6 }}>
                {MODES.map((m) => { const v = d.asset.lci[m]?.lci || 0; return (
                  <div key={m} style={{ display: "grid", gridTemplateColumns: "92px 1fr 34px", gap: 8, alignItems: "center", fontSize: 12 }} title={MODE_SHORT[m]}>
                    <span style={{ color: MODE_HEX[m] }} className="mono">{m} <span className="dim">{MODE_SHORT[m].split(" ")[0]}</span></span>
                    <div style={{ height: 6, background: "var(--graphite-3)" }}><div style={{ height: "100%", width: `${Math.min(1, v) * 100}%`, background: MODE_HEX[m] }} /></div>
                    <span className="mono tnum" style={{ textAlign: "right" }}>{f2(v)}</span>
                  </div>); })}
              </div>
              <TechDetails label="Full index breakdown">
              <table className="t" style={{ fontSize: 11 }}>
                <thead><tr><th>Mode</th><th>LCI</th><th>V</th><th>D</th><th>A</th><th>T</th></tr></thead>
                <tbody>{MODES.map((m) => { const l = d.asset.lci[m]; return (
                  <tr key={m}><td style={{ color: MODE_HEX[m] }} className="mono">{m}</td><td className="mono" style={{ fontWeight: 700 }}>{f2(l.lci)}</td>
                    <td className="mono dim">{f2(l.V)}</td><td className="mono dim">{f2(l.D)}</td><td className="mono dim">{f2(l.A)}</td><td className="mono dim">{f2(l.T)}</td></tr>); })}</tbody>
              </table>
              <div className="mono dim" style={{ fontSize: 10, marginTop: 8, lineHeight: 1.6 }}>
                LCI = V·(½+½D)·A·T over a 72 h window<br />V volume of independent witnesses (echo-discounted)<br />D diversity of <i>originating</i> language<br />A agreement with the mechanism · T temporal compactness
              </div>
              <div style={{ marginTop: 8 }}>Link rules: echo = same incident, cos ≥ {f2(g.threshold)}. Convergent = different incidents, same asset + mechanism, within 72 h. No edge is ever drawn from a shared asset alone.</div>
              </TechDetails>
            </div>
          </div>
        </div>
      </div>
      {hover && <GTip h={hover} />}
      <NextStep items={[
        { label: "What kind of failure?", why: "See how fast each failure type is building up for this asset.", onClick: () => ctx.go("fingerprint") },
        { label: "Print the inspection brief", why: "Turn these reports into a checklist for site engineers.", onClick: () => ctx.go("inspection") },
      ]} />
    </div>
  );
}

const Stat = ({ k, v, s, hot, info, infoText }: any) => (
  <div style={{ display: "grid", gridTemplateColumns: "1fr auto", alignItems: "baseline", borderBottom: "1px solid var(--line)", paddingBottom: 8 }}>
    <div><div className="mono up dim" style={{ fontSize: 10 }}>{k}{(info || infoText) && <Info k={info} text={infoText} />}</div><div className="mono" style={{ fontSize: 10.5, color: "var(--text-3)" }}>{s}</div></div>
    <div className="display" style={{ fontSize: 34, color: hot ? "var(--alert)" : "var(--text)" }}>{v}</div>
  </div>
);

function GTip({ h }: { h: any }) {
  const left = Math.min(h.x + 14, window.innerWidth - 360);
  if (h.n) {
    const n = h.n;
    return <div className="tip" style={{ left, top: h.y + 14 }}><div className="quote">{n.text}</div>
      <div className="tok" style={{ marginTop: 4 }}>{n.token_id} · {fmtT(n.timestamp)} · {n.script}{n.language ? ` · ${n.language}` : ""}<br />
        {n.near_miss ? `near-miss → leans toward ${MODE_SHORT[n.nearest_mode]}` : `${n.mode} · ${MODE_SHORT[n.mode]}`} · strength {f2(n.margin, 3)}{n.cluster_id ? ` · ${n.cluster_id}` : ""}</div></div>;
  }
  const e = h.e;
  return <div className="tip" style={{ left, top: h.y + 14 }}>
    <div style={{ color: e.kind === "convergent" ? "var(--alert)" : "var(--text)", fontWeight: 700 }}>{e.kind === "convergent" ? "Independent people agree" : e.kind === "echo" ? "Echo — the same thing retold" : e.kind}{e.cross_lingual ? " · across languages" : ""}</div>
    <div>{e.dt_h} h apart · similarity {e.cos}{e.weight != null ? ` · weight ${e.weight}` : ""}</div>
    <div className="dim">{e.admitted_by}</div>
    <div className="quote" style={{ marginTop: 6, fontSize: 12 }}>{h.a.text}</div>
    <div className="quote" style={{ fontSize: 12, color: "var(--text-2)" }}>↔ {h.b.text}</div>
  </div>;
}

