import { useEffect, useMemo, useRef, useState } from "react";
import * as d3 from "d3";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_SHORT, MODES, reduced } from "../api";
import { Counter, ErrorBox, Loading, useAsync } from "../components/ui";
import { clickable, Empty, Info, NextStep, Term } from "../components/help";
import { LEVEL_WORDS } from "../nav";
import { HeroArt, Icon, SuspensionArt, Thumb } from "../components/art";
import osm from "../assets/morbi_osm.json";
import "./command.css";

/* ---------------------------------------------------------------- asset metadata (deterministic, from ids) */
type Kind = "bridge" | "building" | "road" | "other";
const kindOf = (id: string, loc = ""): Kind => {
  const s = `${id} ${loc}`.toUpperCase();
  if (/PUL|BRIDGE|SETU/.test(s)) return "bridge";
  if (/ROAD|MARG|\bRD\b|STREET/.test(s)) return "road";
  if (/BLDG|BUILDING|OFFICE|PALIKA|HOSPITAL|SCHOOL|HALL/.test(s)) return "building";
  return "other";
};
const KIND_LABEL: Record<Kind, string> = { bridge: "Bridge", building: "Civic", road: "Road", other: "Asset" };
const NAMES: Record<string, string> = {
  MORBI_JHULTO_PUL: "Morbi Jhulto Pul", MORBI_NAGAR_PALIKA_BLDG: "Nagar Palika Building", MORBI_MANI_MANDIR_ROAD: "Mani Mandir Road",
};
const nameOf = (id: string) => NAMES[id] || id.replace(/^MORBI_/, "").replace(/BLDG/g, "BUILDING").toLowerCase()
  .split("_").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
const localityOf = (loc: string) => { const p = loc.split(",").map((s) => s.trim()); return (p.length > 1 ? p.slice(1) : p).join(", "); };

/* Map positions in metres east/south of the Jhulto Pul (OSM way 604295549).
   The bridge is placed from OSM; the other two sample assets are approximate (no OSM feature to anchor them). */
const POS: Record<string, { xy: [number, number]; exact: boolean }> = {
  MORBI_JHULTO_PUL: { xy: [0, 0], exact: true },
  MORBI_MANI_MANDIR_ROAD: { xy: [-360, 250], exact: false },
  MORBI_NAGAR_PALIKA_BLDG: { xy: [-1180, 40], exact: false },
};
function posOf(id: string): { xy: [number, number]; exact: boolean } {
  if (POS[id]) return POS[id];
  let h = 2166136261;
  for (const c of id) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return { xy: [-1800 + ((h >>> 0) % 3600), -700 + ((h >>> 12) % 1400)], exact: false };
}
const LVL_ORDER: Record<string, number> = { RED: 0, AMBER: 1, GREEN: 2 };

export default function Command({ ctx }: { ctx: Ctx }) {
  const b = useAsync(() => api.batch(ctx.bid), [ctx.bid]);
  if (b.loading && !b.data) return <div className="page"><Loading what="Assembling intelligence" /></div>;
  if (b.error) return <div className="page"><ErrorBox error={b.error} onRetry={b.reload} /></div>;
  if (!b.data?.assets?.length) return (
    <div className="page">
      <Empty paper title="No assets in this dataset yet"
        body="A dataset becomes useful once citizen reports have been analysed. Load the sample batch in Batch Triage, or switch to the Morbi demo dataset from the top bar."
        action={<>
          <button className="btn solid" onClick={() => ctx.go("triage")}>Load reports in Batch Triage →</button>
          <button className="btn" onClick={() => ctx.go("command", "demo", "MORBI_JHULTO_PUL")}>Open the Morbi demo</button>
        </>} />
    </div>
  );
  return <CommandView d={b.data} ctx={ctx} />;
}

function CommandView({ d, ctx }: { d: any; ctx: Ctx }) {
  const [hover, setHover] = useState<string | null>(null);
  const assets: any[] = useMemo(() => [...d.assets].sort((a, b) =>
    (LVL_ORDER[a.alert_level] - LVL_ORDER[b.alert_level]) || b.pressure - a.pressure), [d]);
  const rows: any[] = d.rows.filter((r: any) => r.classification);
  const structural = rows.filter((r) => r.failure_mode);
  const scripts = new Set(rows.map((r) => r.script));
  const escalated = assets.filter((a) => a.alert_level !== "GREEN").length;
  const sel = assets.find((a) => a.asset_id === ctx.aid) || assets[0];
  const pick = (id: string) => ctx.setCtx(ctx.bid, id);

  return (
    <div className="cc">
      {/* ------------------------------------------------ header */}
      <header className="cc-head" data-tour="head">
        <div className="cc-label"><span>Overview /</span><b>01</b>Command centre<i>·</i><span className="cc-where">your starting point</span></div>
        <h1 className="cc-title">Municipal<br />Infrastructure<br /><em>Intelligence</em></h1>
        <div className="cc-tag">
          <p>Citizens report problems in many languages. DaraarVec connects matching warnings and flags the structures that need an engineer.</p>
          <div className="cc-tag-acts">
            <button className="cc-tour" onClick={() => window.dispatchEvent(new Event("dv:tour"))} title="A 1-minute interactive walkthrough of how DaraarVec works">
              <span className="q">▶</span>New here? Take the tour</button>
            <a href="#/intro" className="cc-arrow" title="Replay the opening animation" aria-label="Replay the opening animation">{Icon.arrow}</a>
          </div>
        </div>
        <div className="cc-hero"><HeroArt /></div>
      </header>

      {/* ------------------------------------------------ KPI strip */}
      <section className="cc-kpis" aria-label="Key figures" data-tour="kpis">
        <Kpi icon={Icon.layers} label="Active Assets" sub="places watched" value={assets.length}
          help={<>Bridges, buildings and roads that have at least one citizen report. <b>{escalated}</b> of them are currently AMBER or RED. Click to open the inspection brief.</>} onClick={() => ctx.go("inspection")} />
        <Kpi icon={Icon.pulse} label="Structural Reports" sub="physical danger" value={structural.length}
          help={<>Reports that sound clearly more like a structural problem (cracks, sway, rust) than an ordinary complaint. <span className="dim">Technical: contrastive margin &gt; τ {d.params.tau}.</span> Click to see them in Batch Triage.</>} onClick={() => ctx.go("triage")} />
        <Kpi icon={Icon.globe} label="Multilingual Signals" sub={`${scripts.size} scripts`} value={rows.length}
          help={<>Every report the system has read, in any language or script ({scripts.size} writing systems here). <span className="dim">{d.embed.model_texts} new AI calls for this batch.</span> Click to try one yourself in Signal Lab.</>} onClick={() => ctx.go("lab")} />
        <Kpi icon={Icon.nodes} label="Incident Clusters" sub="matching groups" value={d.clusters.length}
          help={<>Reports describing the same physical problem, grouped together even across languages — so ten people describing one crack count as one incident. <span className="dim">Technical: same failure type, cos ≥ {d.params.cluster_threshold}.</span></>} onClick={() => ctx.go("genealogy")} />
        <Kpi icon={Icon.warn} label="Near-Miss Queue" sub="worth a glance" value={d.counts.near_miss} hot
          help={<>Reports that came close to the alert line but didn’t cross it. They are kept for a quick human glance — never thrown away. <span className="dim">Technical: within 0.12 below τ.</span></>} onClick={() => ctx.go("nearmiss")} />
        <Kpi icon={Icon.tray} label="Triage Queue" sub="routine" value={d.counts.routine}
          help={<>Routine grievances (potholes, lights, litter) sent to the normal 21-day queue.{d.ingest ? ` ${d.ingest.counts.quarantined} broken rows were set aside (quarantined), not deleted.` : ""}</>} onClick={() => ctx.go("triage")} />
      </section>

      {/* ------------------------------------------------ map + incidents */}
      <section className="cc-mid">
        <MorbiMap data-tour="map" assets={assets} sel={sel?.asset_id} hover={hover} setHover={setHover} onPick={pick} />
        <div className="cc-card cc-inc" data-tour="incidents">
          <div className="cc-card-hd"><h2><i className="slash" />Active Incidents<Info text={<>Assets with citizen reports, most urgent first. <b>Click once</b> to select (the map and charts below follow). <b>Click again</b> — or press <i>Investigate</i> — to see how its reports connect.</>} /></h2>
            <button className="cc-link" onClick={() => ctx.go("triage")} title="Open the full sorted queue in Batch Triage">View All {Icon.arrow}</button></div>
          <div className="cc-inc-list">
            {assets.map((a) => (
              <button key={a.asset_id} className={`cc-inc-row ${a.asset_id === sel?.asset_id ? "on" : ""}`}
                onMouseEnter={() => setHover(a.asset_id)} onMouseLeave={() => setHover(null)}
                onClick={() => (a.asset_id === sel?.asset_id ? ctx.go("genealogy", ctx.bid, a.asset_id) : pick(a.asset_id))}
                title={`${a.alert_level} — ${LEVEL_WORDS[a.alert_level]}. ${a.n_structural} of ${a.n_reports} reports describe structural problems. Warning pressure ${f2(a.pressure)} (peak ${f2(a.peak_pressure)}).${a.first_red ? ` First went RED ${fmtT(a.first_red)}.` : ""} ${a.asset_id === sel?.asset_id ? "Click to investigate." : "Click to select."}`}>
                <Thumb kind={kindOf(a.asset_id, a.location)} />
                <span className="cc-inc-txt"><b>{nameOf(a.asset_id)}</b><span>{KIND_LABEL[kindOf(a.asset_id, a.location)]} · {localityOf(a.location)}</span></span>
                <span className={`cc-pill ${a.alert_level}`}>{a.alert_level}</span>
                {a.asset_id === sel?.asset_id ? <span className="cc-open">Open <span className="arr">→</span></span> : <span className="cc-chev">{Icon.chevron}</span>}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* ------------------------------------------------ analytics */}
      <section className="cc-low">
        <FingerprintCard a={sel} onOpen={() => ctx.go("fingerprint", ctx.bid, sel?.asset_id)} />
        <DriftCard data-tour="drift" bid={ctx.bid} a={sel} onOpen={() => ctx.go("fingerprint", ctx.bid, sel?.asset_id)} />
        <button className="cc-replay" title="What would DaraarVec have shown in the 96 hours before the 2022 Morbi bridge collapse? (Demo data — not a claim it could have been prevented.)" onClick={() => ctx.go("replay", "replay", "MORBI_JHULTO_PUL")}>
          <span className="cc-replay-stripe" />
          <SuspensionArt dark className="cc-replay-art" />
          <span className="cc-replay-txt"><b>Morbi<br />Forensic Replay</b><span>Watch the 2022 bridge collapse<br />replayed hour by hour.</span></span>
          <span className="cc-play">{Icon.play}</span>
        </button>
      </section>

      <NextStep items={[
        { label: `Investigate ${sel ? nameOf(sel.asset_id) : "the top asset"}`, why: "See what kind of failure its reports point to, and how fast it’s growing.", onClick: () => ctx.go("fingerprint", ctx.bid, sel?.asset_id) },
        { label: "Bring in your own reports", why: "Upload a grievance export (or the sample) and let DaraarVec sort it.", onClick: () => ctx.go("triage") },
        { label: "Try a single sentence", why: "Type a complaint in any language and see how it is understood.", onClick: () => ctx.go("lab") },
      ]} />
    </div>
  );
}

function Kpi({ icon, label, sub, value, hot, help, onClick }: { icon: React.ReactNode; label: string; sub: string; value: number; hot?: boolean; help: React.ReactNode; onClick: () => void }) {
  return (
    <div className={`cc-kpi ${hot ? "hot" : ""}`}>
      <button className="cc-kpi-btn" onClick={onClick} aria-label={`${label}: ${value} — ${sub}. Open details.`}>
        <span className="cc-kpi-ico">{icon}</span>
        <span className="cc-kpi-txt"><span>{label}</span><b><Counter value={value} /></b><small>{sub}</small></span>
      </button>
      <span className="cc-kpi-i"><Info text={help} label={`What does “${label}” mean?`} /></span>
    </div>
  );
}

/* ---------------------------------------------------------------- map */
type Layer = "all" | Kind | "water";
const LAYERS: [Layer, string][] = [["all", "All Assets"], ["bridge", "Bridges"], ["road", "Roads"], ["building", "Buildings"], ["water", "Water"]];
const toPath = (lines: number[][], close = false) => lines.map((p) => {
  let s = `M${p[0]} ${p[1]}`;
  for (let i = 2; i < p.length; i += 2) s += `L${p[i]} ${p[i + 1]}`;
  return close ? s + "Z" : s;
}).join("");

function MorbiMap({ assets, sel, hover, setHover, onPick, "data-tour": dt }: any) {
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 880, h: 272 });
  const [view, setView] = useState({ cx: -520, cy: 90, w: 4600 });
  const [layer, setLayer] = useState<Set<Layer>>(new Set(["all"]));
  const drag = useRef<{ x: number; y: number; cx: number; cy: number } | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  const paths = useMemo(() => {
    const L = (osm as any).layers;
    return { res: toPath(L.res), minor: toPath(L.minor), major: toPath(L.major), rail: toPath(L.rail), river: toPath(L.river), canal: toPath(L.canal), water: toPath(L.water, true) };
  }, []);
  const vh = view.w * size.h / size.w, k = size.w / view.w;
  const px = ([x, y]: [number, number]) => [(x - (view.cx - view.w / 2)) * k, (y - (view.cy - vh / 2)) * k];
  const zoom = (f: number) => setView((v) => ({ ...v, w: Math.min(16000, Math.max(900, v.w / f)) }));
  const toggle = (l: Layer) => setLayer((s) => {
    const n = new Set(s);
    if (l === "all") return new Set<Layer>(["all", ...[...s].filter((x) => x === "water")]);
    if (l === "water") { n.has("water") ? n.delete("water") : n.add("water"); return n; }
    n.delete("all");
    n.has(l) ? n.delete(l) : n.add(l);
    if (![...n].some((x) => x !== "water")) n.add("all");
    return n;
  });
  const visible = (a: any) => layer.has("all") || layer.has(kindOf(a.asset_id, a.location));
  // scale bar: a round distance close to 65 px
  const nice = [100, 200, 250, 500, 1000, 2000, 2500, 5000].find((m) => m * k >= 55) || 5000;
  const fmtD = (m: number) => (m >= 1000 ? `${m / 1000}km` : `${m}m`);
  const approx = assets.some((a: any) => !posOf(a.asset_id).exact);
  const water = layer.has("water");

  return (
    <div className="cc-map" ref={box} data-tour={dt}
      onPointerDown={(e) => { if ((e.target as HTMLElement).closest("button")) return; drag.current = { x: e.clientX, y: e.clientY, cx: view.cx, cy: view.cy }; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); }}
      onPointerMove={(e) => { const g = drag.current; if (g) setView((v) => ({ ...v, cx: g.cx - (e.clientX - g.x) / k, cy: g.cy - (e.clientY - g.y) / k })); }}
      onPointerUp={() => (drag.current = null)}
      onWheel={(e) => { if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15); } }}>
      <svg className="cc-map-base" viewBox={`${view.cx - view.w / 2} ${view.cy - vh / 2} ${view.w} ${vh}`} preserveAspectRatio="none" aria-hidden>
        <path d={paths.river} className={`m-river ${water ? "hl" : ""}`} />
        <path d={paths.water} className={`m-water ${water ? "hl" : ""}`} />
        <path d={paths.canal} className={`m-canal ${water ? "hl" : ""}`} />
        <path d={paths.res} className="m-res" />
        <path d={paths.minor} className="m-minor" />
        <path d={paths.major} className="m-major" />
        <path d={paths.rail} className="m-rail" />
      </svg>
      <div className="cc-map-shade" />
      <svg className="cc-map-over" width={size.w} height={size.h}>
        <defs>
          <radialGradient id="cc-glow"><stop offset="0" stopColor="#ff5a1a" stopOpacity=".75" /><stop offset=".45" stopColor="#ff4b00" stopOpacity=".28" /><stop offset="1" stopColor="#ff4b00" stopOpacity="0" /></radialGradient>
          <radialGradient id="cc-wglow"><stop offset="0" stopColor="#fff" stopOpacity=".35" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></radialGradient>
        </defs>
        {water && (() => { const [x, y] = px([-80, -900]); return <text x={x} y={y} className="m-label" transform={`rotate(-72 ${x} ${y})`}>MACHCHHU</text>; })()}
        {assets.filter(visible).map((a: any) => {
          const [x, y] = px(posOf(a.asset_id).xy);
          const red = a.alert_level === "RED", amber = a.alert_level === "AMBER";
          const on = a.asset_id === sel, hv = a.asset_id === hover;
          const period = Math.max(0.9, 4.2 - (a.peak_pressure || 0) * 3.4);
          return (
            <g key={a.asset_id} transform={`translate(${x},${y})`} className="m-asset" {...clickable(() => onPick(a.asset_id), `${nameOf(a.asset_id)}, ${a.alert_level}: select this asset`)}
              onMouseEnter={() => setHover(a.asset_id)} onMouseLeave={() => setHover(null)}>
              {red ? <circle r={62} fill="url(#cc-glow)" /> : <circle r={22} fill="url(#cc-wglow)" />}
              {!reduced() && (red || amber) && [0, 1].map((i) => (
                <circle key={i} r={10} className="m-ping" style={{ stroke: red ? "#ff6a2a" : "#e6d14a", animationDuration: `${period}s`, animationDelay: `${i * period / 2}s` }} />
              ))}
              {red ? <>
                <circle r={13} fill="#ff5a1a" stroke="#ffb08a" strokeWidth={1.5} />
                <circle r={5.5} fill="#c43600" />
              </> : <>
                <circle r={9.5} fill="none" stroke={amber ? "#e6d14a" : "#f2eee9"} strokeWidth={2} />
                <circle r={4} fill={amber ? "#e6d14a" : "#f2eee9"} />
              </>}
              {on && <g className="m-reticle">{[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sy], i) => (
                <path key={i} d={`M${sx * 22} ${sy * 13} V${sy * 22} H${sx * 13}`} />))}</g>}
              {(on || hv) && (() => {
                const tw = Math.max(140, a.asset_id.length * 8.2 + 24);
                const flip = x + 36 + tw > size.w - 140;   // keep clear of the layer panel
                return (
                <g transform={`translate(${flip ? -36 - tw : 36},-28)`} className="m-tag">
                  <rect width={tw} height={52} rx={3} />
                  <text x={11} y={20} className="m-tag-id">{a.asset_id}</text>
                  <g transform="translate(11,28)">
                    <rect width={tagText(a).length * 7.4 + 12} height={17} rx={2} className={`m-tag-b ${a.alert_level}`} />
                    <text x={6} y={12.5} className="m-tag-bt">{tagText(a)}</text>
                  </g>
                </g>);
              })()}
            </g>
          );
        })}
      </svg>

      <div className="cc-map-title"><span className="pin">{Icon.pin}</span><div><b>Morbi</b><span>Where the warnings are</span></div></div>
      <div className="cc-map-hint"><span>Drag to pan · Ctrl+scroll or +/− to zoom · click a pin to select</span>
        <span className="cc-map-key"><i className="r" />act now <i className="a" />watch <i className="g" />no action</span></div>

      <div className="cc-map-layers" role="group" aria-label="Map layers">
        {LAYERS.map(([l, label]) => (
          <button key={l} className={layer.has(l) ? "on" : ""} aria-pressed={layer.has(l)} onClick={() => toggle(l)}
            title={l === "all" ? "Show every asset" : l === "water" ? "Highlight the Machchhu river and canals" : `Show only ${label.toLowerCase()}`}>
            <i />{label}
          </button>
        ))}
      </div>

      <div className="cc-map-scale" aria-label={`scale bar ${fmtD(2 * nice)}`}>
        <div className="lbls"><span>0</span><span style={{ left: nice * k }}>{fmtD(nice)}</span><span style={{ left: 2 * nice * k }}>{fmtD(2 * nice)}</span></div>
        <div className="bar" style={{ width: 2 * nice * k }}><i style={{ left: nice * k }} /></div>
      </div>
      <div className="cc-map-zoom">
        <button onClick={() => zoom(1.4)} aria-label="Zoom in" title="Zoom in">+</button>
        <button onClick={() => zoom(1 / 1.4)} aria-label="Zoom out" title="Zoom out">−</button>
      </div>
      <div className="cc-map-attr">{(osm as any).attribution}{approx ? " · sample asset positions approximate" : ""}</div>
    </div>
  );
}
const tagText = (a: any) => {
  const s = a.coverage?.coverage_state || a.alert_level;
  return (s === "ELEVATED" ? "ELEVATED RISK" : `${s} · ${LEVEL_WORDS[a.alert_level] || ""}`).replace(/—/g, "-").toUpperCase();
};

/* ---------------------------------------------------------------- fingerprint */
function useTween(target: number[], ms = 700) {
  const [v, setV] = useState(target);
  const cur = useRef(target);
  const key = target.join(",");
  useEffect(() => {
    if (reduced()) { cur.current = target; setV(target); return; }
    const from = cur.current, t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - p, 3);
      const nv = target.map((x, i) => (from[i] ?? 0) + (x - (from[i] ?? 0)) * e);
      cur.current = nv; setV(nv);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [key]);
  return v;
}

function FingerprintCard({ a, onOpen }: { a: any; onOpen: () => void }) {
  const fp: any[] = a?.fingerprint || [];
  const target = MODES.map((m) => fp.find((f) => f.mode === m)?.pressure || 0);
  const v = useTween(target);
  const R = 62, C = 74;
  const pt = (i: number, r: number) => [C + r * Math.sin((i * 2 * Math.PI) / 5), C - r * Math.cos((i * 2 * Math.PI) / 5)];
  const poly = (r: (i: number) => number) => MODES.map((_, i) => pt(i, r(i)).join(",")).join(" ");
  return (
    <div className="cc-card cc-fp">
      <div className="cc-card-hd"><h2><i className="slash" /><Term k="fingerprint">Failure Fingerprint</Term></h2>
        <button className="cc-link mono" onClick={onOpen} title={`Open the full fingerprint for ${a?.asset_id}`}>{a?.asset_id} →</button></div>
      <div className="cc-fp-body">
        <svg viewBox="0 0 148 148" className="cc-radar" role="img" aria-label="Per-mechanism collapse pressure radar">
          {[0.25, 0.5, 0.75, 1].map((s) => <polygon key={s} points={poly(() => R * s)} className="grid" />)}
          {MODES.map((_, i) => { const [x, y] = pt(i, R); return <line key={i} x1={C} y1={C} x2={x} y2={y} className="grid" />; })}
          <polygon points={poly((i) => R * Math.max(0.02, v[i]))} className="shape" />
          {MODES.map((_, i) => { const [x, y] = pt(i, R); return <circle key={i} cx={x} cy={y} r={2.2} className="dot" />; })}
        </svg>
        <div className="cc-fp-tbl">
          {MODES.map((m, i) => (
            <div key={m} className="cc-fp-row" title={`${MODE_SHORT[m]}: ${fp[i]?.n_reports ?? 0} reports, ${fp[i]?.n_independent ?? 0} from independent people · evidence ${fp[i]?.evidence ?? "none"} · bar = warning pressure (0–1)`}>
              <b title={`${m} = ${MODE_SHORT[m]}`}>{m}</b><span>{m === "F3" ? "Excess Dead Load" : MODE_SHORT[m]}</span>
              <span className="bar"><i style={{ width: `${Math.min(100, v[i] * 100)}%` }} /></span>
              <span className="val">{v[i].toFixed(2)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- drift */
function DriftCard({ bid, a, onOpen, "data-tour": dt }: { bid: string; a: any; onOpen: () => void; "data-tour"?: string }) {
  const q = useAsync(() => (a ? api.asset(bid, a.asset_id) : Promise.resolve(null)), [bid, a?.asset_id]);
  const [hx, setHx] = useState<number | null>(null);
  const W = 440, H = 150, L = 14, Rr = 426, T = 18, B = 128;
  const series = useMemo(() => {
    const h: any[] = q.data?.hourly || [];
    if (!h.length) return null;
    const end = h[h.length - 1].hours;
    const pts = h.filter((p) => p.hours >= end - 96 && p.hours >= h[0].hours + 6).map((p) => ({ rel: p.hours - end, P: p.pressure, t: p.t }));
    // peak velocity: 6-h difference quotient on the hourly pressure series
    let best = { i: -1, v: 0 };
    pts.forEach((p, i) => {
      const j = pts.findIndex((o) => o.rel >= p.rel - 6);
      if (j >= 0 && j < i && p.rel - pts[j].rel >= 5.5) { const v = (p.P - pts[j].P) / (p.rel - pts[j].rel); if (v > best.v) best = { i, v }; }
    });
    return { pts, best };
  }, [q.data]);
  const X = (rel: number) => L + ((rel + 96) / 96) * (Rr - L);
  const Y = (P: number) => B - P * (B - T);
  const line = series ? d3.line<any>().x((p) => X(p.rel)).y((p) => Y(p.P)).curve(d3.curveMonotoneX)(series.pts) || "" : "";
  const area = series ? d3.area<any>().x((p) => X(p.rel)).y0(B).y1((p) => Y(p.P)).curve(d3.curveMonotoneX)(series.pts) || "" : "";
  const pk = series && series.best.i >= 0 ? series.pts[series.best.i] : null;
  const hp = series && hx != null ? series.pts.reduce((m, p) => (Math.abs(X(p.rel) - hx) < Math.abs(X(m.rel) - hx) ? p : m), series.pts[0]) : null;
  return (
    <div className="cc-card cc-drift" data-tour={dt}>
      <div className="cc-card-hd"><h2><i className="slash" /><Term k="drift">Collapse Drift Velocity</Term></h2>
        <button className="cc-link" onClick={onOpen} title="Open the full drift ribbon" aria-label="Open the full drift ribbon in Failure Fingerprint">{Icon.arrow}</button></div>
      <div className="cc-drift-cap">Line = warning pressure, last 96 h · badge = fastest rise</div>
      {q.loading && !q.data ? <div className="skeleton" style={{ height: 150, margin: "0 18px" }} /> : q.error ? <div className="cc-empty">Couldn’t load the timeline. <button className="cc-link" onClick={q.reload}>Try again ↻</button></div> : !series ? <div className="cc-empty">No timeline yet — this asset has no structural reports. That’s good news.</div> : (
        <svg viewBox={`0 0 ${W} ${H}`} className="cc-drift-svg" role="img" aria-label="Collapse pressure over the last 96 hours"
          onMouseMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); setHx(((e.clientX - r.left) / r.width) * W); }}
          onMouseLeave={() => setHx(null)}>
          <defs>
            <linearGradient id="cc-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#f35b1d" stopOpacity=".55" /><stop offset="1" stopColor="#f35b1d" stopOpacity=".04" /></linearGradient>
            <radialGradient id="cc-pk"><stop offset="0" stopColor="#f35b1d" stopOpacity=".5" /><stop offset="1" stopColor="#f35b1d" stopOpacity="0" /></radialGradient>
          </defs>
          {[-96, -72, -48, -24, 0].map((r) => (
            <g key={r}><line x1={X(r)} x2={X(r)} y1={T - 6} y2={B} className="vgrid" />
              <text x={X(r)} y={H - 4} className="xl" textAnchor={r === -96 ? "start" : r === 0 ? "end" : "middle"}>{r === 0 ? "T−0" : `T${r === -96 ? "−96h" : `−${-r}h`}`}</text></g>
          ))}
          <line x1={L} x2={Rr} y1={B} y2={B} className="base" />
          <path d={area} fill="url(#cc-area)" className="cc-area" />
          <path d={line} className="cc-line" pathLength={1} />
          {pk && (() => {
            const x = X(pk.rel), y = Y(pk.P), bx = Math.min(Rr - 88, Math.max(L, x - 44));
            return (
              <g>
                <circle cx={x} cy={y} r={14} fill="url(#cc-pk)" /><circle cx={x} cy={y} r={4.5} fill="#f35b1d" stroke="#fff" strokeWidth={1.5} />
                <line x1={x} x2={x} y1={y} y2={B} className="vgrid" />
                <g transform={`translate(${bx},${Math.max(0, y - 52)})`}>
                  <rect width={88} height={38} rx={5} fill="#f35b1d" />
                  <path d={`M${x - bx - 6} 38 L${x - bx} 45 L${x - bx + 6} 38 Z`} fill="#f35b1d" />
                  <text x={44} y={17} className="cb1" textAnchor="middle">+{series!.best.v.toFixed(3)}/h</text>
                  <text x={44} y={31} className="cb2" textAnchor="middle">Fastest rise</text>
                </g>
              </g>
            );
          })()}
          {hp && <g className="hover"><line x1={X(hp.rel)} x2={X(hp.rel)} y1={T} y2={B} /><circle cx={X(hp.rel)} cy={Y(hp.P)} r={3} />
            <text x={Math.min(Rr - 2, X(hp.rel) + 6)} y={T + 4} textAnchor={X(hp.rel) > Rr - 110 ? "end" : "start"}>{fmtT(hp.t)} · pressure {hp.P.toFixed(2)}</text></g>}
        </svg>
      )}
    </div>
  );
}
