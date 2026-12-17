import { useEffect, useMemo, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api } from "../api";
import { ErrorBox, Lvl, PageHead, useAsync } from "../components/ui";
import { Info, NextStep, SectionHint, TechDetails } from "../components/help";
import { toast } from "../components/toast";
import { CPGRAMS, STATES, VERIFY_TXT, type StateRec, type Verify } from "../data/states";
import "./implementation.css";

type Emblem = { file: string; src: string; page: string; license: string; artist: string; restrictions: string };
const strip = (h: string) => h.replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();

/* ================================================================== page */
export default function Implementation({ ctx }: { ctx: Ctx }) {
  const [code, setCode] = useState("MH");
  const st = STATES.find((s) => s.code === code)!;
  const emblems = useAsync<Record<string, Emblem>>(() => fetch("/emblems/sources.json").then((r) => (r.ok ? r.json() : {})).catch(() => ({})), []);
  const runRef = useRef<HTMLDivElement>(null);
  const counts = useMemo(() => STATES.reduce((m, s) => ({ ...m, [s.verify]: (m[s.verify] || 0) + 1 }), {} as Record<Verify, number>), []);

  return (
    <div className="page impl">
      <PageHead route="implementation"
        title={<>Plug into the portals India <em>already</em> runs</>}
        what={<>How DaraarVec would plug into the grievance portals Indian states <b>already run</b>. Citizens keep filing complaints exactly as they do today. DaraarVec reads a copy, finds the structural warnings, and hands the evidence to the right officer.</>}
        sub="This is a deployment proposal. Portal names and addresses come from public sources (linked on each state). No government has endorsed DaraarVec or granted it access."
        how={{ steps: [
          <>Pick a state on the map to see its <b>existing</b> grievance portal, the department that runs it, and what is publicly known about its interfaces.</>,
          <>Read the <b>three ways</b> DaraarVec could connect — and which of them need government permission first.</>,
          <>Run the <b>five-step pilot</b> at the bottom: it really ingests, analyses and clusters a portal-style export using this app’s live engine.</>,
        ] }} />

      <section className="impl-manifesto" aria-label="Central message">
        <div className="mf-a">DaraarVec doesn’t replace government infrastructure.</div>
        <div className="mf-b">It makes existing infrastructure <span>intelligent.</span></div>
        <div className="mf-row">
          <div><b>0</b><span>changes to the citizen-facing portal</span></div>
          <div><b>0</b><span>records written back to government systems</span></div>
          <div><b>{counts.official + counts.secondary}</b><span>state / UT portals identified in this research</span></div>
          <div><b>1</b><span>national fallback — CPGRAMS</span></div>
        </div>
      </section>

      {/* ---------------------------------------------------------- 1. explorer */}
      <h2 className="impl-h"><span>01</span>State-by-state deployment explorer</h2>
      <SectionHint paper>Each square is a state or union territory, placed roughly where it sits on the map. The colour says how well its grievance portal is verified. Click one — Maharashtra is open as the flagship.</SectionHint>
      <div className="impl-explorer">
        <TileMap sel={code} onSel={setCode} counts={counts} />
        <Dossier s={st} em={emblems.data?.[st.code]} onRun={() => runRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })} />
      </div>

      {/* ---------------------------------------------------------- 2. flagship */}
      <h2 className="impl-h"><span>02</span>Flagship · Maharashtra × Aaple Sarkar</h2>
      <Flagship />

      {/* ---------------------------------------------------------- 3. routes */}
      <h2 className="impl-h"><span>03</span>Three ways to connect</h2>
      <SectionHint paper>Every route is <b>read-only</b>. They differ in who moves the data and what permission is needed. <span className="tagx ex">Exists today</span> marks publicly verified facts; <span className="tagx pr">Proposed</span> marks what DaraarVec would add.</SectionHint>
      <Routes s={st} />

      {/* ---------------------------------------------------------- 4. workflow */}
      <div ref={runRef} />
      <h2 className="impl-h"><span>04</span>Run a pilot deployment</h2>
      <SectionHint paper>Five steps, executed for real by this app’s engine. The only route that works without government action is a <b>file export</b>, so the pilot uses a portal-style CSV — the 80-row demo export, or your own file.</SectionHint>
      <Workflow ctx={ctx} s={st} />

      <p className="impl-disclaimer">
        State emblems are shown only to identify each government’s own portal. They come from Wikimedia Commons, credited on each card. DaraarVec is an independent prototype. It is not affiliated with, endorsed by or connected to any state government, DARPG or NIC. No portal has granted it access.
      </p>

      <NextStep items={[
        { label: "See it work on one bridge", why: "The Morbi replay shows what an officer would have seen, hour by hour.", onClick: () => ctx.go("replay", "replay", "MORBI_JHULTO_PUL") },
        { label: "Check how often it’s right", why: "Precision and recall on held-out data, before any state relies on it.", onClick: () => ctx.go("eval") },
      ]} />
    </div>
  );
}

/* ================================================================== tile map */
const VCLASS: Record<Verify, string> = { official: "v-off", secondary: "v-sec", unverified: "v-unv", cpgrams: "v-cp" };

function TileMap({ sel, onSel, counts }: { sel: string; onSel: (c: string) => void; counts: Record<Verify, number> }) {
  const [hover, setHover] = useState<StateRec | null>(null);
  const [only, setOnly] = useState<Verify | null>(null);
  const cols = 11, rows = 8;
  const move = (e: React.KeyboardEvent, s: StateRec) => {
    const d: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const v = d[e.key]; if (!v) return;
    e.preventDefault();
    const c = (t: StateRec) => t.x + (t.w || 1) / 2;
    const cand = STATES.filter((t) => t !== s && (v[0] ? t.y === s.y && Math.sign(c(t) - c(s)) === v[0] : Math.sign(t.y - s.y) === v[1]));
    const dist = (t: StateRec) => Math.abs(c(t) - c(s)) + Math.abs(t.y - s.y) * 3;
    const best = cand.sort((a, b) => dist(a) - dist(b))[0];
    if (best) { onSel(best.code); (document.querySelector(`[data-st="${best.code}"]`) as HTMLElement | null)?.focus(); }
  };
  const show = hover || STATES.find((s) => s.code === sel)!;
  return (
    <div className="tmap">
      <div className="tmap-filters" role="group" aria-label="Highlight by verification">
        {(Object.keys(VERIFY_TXT) as Verify[]).map((v) => (
          <button key={v} className={`tf ${VCLASS[v]} ${only === v ? "on" : ""}`} aria-pressed={only === v} title={VERIFY_TXT[v].plain}
            onClick={() => setOnly(only === v ? null : v)}><i />{VERIFY_TXT[v].k} <b>{counts[v] || 0}</b></button>
        ))}
      </div>
      <div className="tmap-grid" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)`, gridTemplateRows: `repeat(${rows}, 1fr)` }} role="listbox" aria-label="States and union territories of India">
        {STATES.map((s) => (
          <button key={s.code} data-st={s.code} role="option" aria-selected={sel === s.code}
            className={`tile ${VCLASS[s.verify]} ${sel === s.code ? "sel" : ""} ${only && only !== s.verify ? "dim" : ""} ${s.ut ? "ut" : ""}`}
            style={{ gridColumn: `${s.x + 1} / span ${s.w || 1}`, gridRow: s.y + 1 }}
            title={`${s.name} — ${s.portal || "CPGRAMS (national)"} · ${VERIFY_TXT[s.verify].k}`}
            onMouseEnter={() => setHover(s)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(s)} onBlur={() => setHover(null)}
            onKeyDown={(e) => move(e, s)} onClick={() => onSel(s.code)}>
            <b>{s.code}</b>{(s.w || 1) > 1 && <small>{s.name}</small>}
          </button>
        ))}
      </div>
      <div className="tmap-foot" aria-live="polite">
        <b>{show.name}</b>{show.ut && <span className="dim"> · union territory</span>}<br />
        <span>{show.portal || "No state portal confirmed — CPGRAMS route"}</span>
      </div>
      <div className="tmap-hint">Click a square, or use the <span className="kbd">←</span><span className="kbd">→</span><span className="kbd">↑</span><span className="kbd">↓</span> keys. Schematic layout, not to scale — no boundaries are shown.</div>
    </div>
  );
}

/* ================================================================== dossier */
function Seal({ s, em }: { s: StateRec; em?: Emblem }) {
  const [bad, setBad] = useState(false);
  useEffect(() => setBad(false), [em?.src]);
  if (em && !bad) return (
    <figure className="seal">
      <img src={em.src} alt={`Emblem of ${s.name}`} onError={() => setBad(true)} />
      <figcaption>
        <a href={em.page} target="_blank" rel="noopener noreferrer" title={`${em.file} — ${strip(em.artist) || "Wikimedia Commons"}`}>Wikimedia Commons ↗</a>
        {em.license && <> · {strip(em.license)}</>}
        {em.restrictions && <> · <span title="This image carries usage restrictions on Wikimedia Commons (e.g. insignia rules)">restricted insignia</span></>}
      </figcaption>
    </figure>
  );
  return <div className="seal seal-type" aria-label={`${s.name} (no emblem file available)`}><b>{s.code}</b><span>{s.ut ? "Union territory" : "State"}</span></div>;
}

function Dossier({ s, em, onRun }: { s: StateRec; em?: Emblem; onRun: () => void }) {
  const cp = s.verify === "cpgrams";
  return (
    <article className="dossier" key={s.code} aria-live="polite">
      <header className="ds-head">
        <Seal s={s} em={em} />
        <div className="ds-title">
          <div className="mono up ds-k">{s.ut ? "Union territory" : "State"} · {s.code}{s.code === "MH" && <span className="flag">Flagship</span>}</div>
          <h3>{s.name}</h3>
          <span className={`vchip ${VCLASS[s.verify]}`} title={VERIFY_TXT[s.verify].plain}><i />{VERIFY_TXT[s.verify].k}</span>
        </div>
      </header>

      <dl className="ds-grid">
        <dt>Existing grievance portal</dt>
        <dd><b>{s.portal || CPGRAMS.name}</b>{cp && <span className="dim"> (national)</span>}</dd>
        <dt>Official website</dt>
        <dd>{(s.url || cp) ? <a className="ext" href={s.url || CPGRAMS.url} target="_blank" rel="noopener noreferrer">{(s.url || CPGRAMS.url).replace(/^https?:\/\//, "")} ↗</a> : <span className="dim">Not confirmed — see note</span>}</dd>
        <dt>Responsible department</dt>
        <dd>{s.dept || (cp ? CPGRAMS.dept : "—")}</dd>
        <dt>Known interfaces <Info text="Only facts found in public sources. If nothing is listed, no public integration interface was found — DaraarVec does not assume one exists." /></dt>
        <dd>
          {(s.facts?.length || cp) ? (
            <ul className="facts">{[...(s.facts || []), ...(cp ? CPGRAMS.facts : [])].map((f) => <li key={f}><span className="tagx ex">Exists</span>{f}</li>)}</ul>
          ) : <span className="dim">No public API or data-sharing interface documented.</span>}
        </dd>
        <dt>Proposed DaraarVec set-up</dt>
        <dd>
          <ol className="prop">
            <li><span className="tagx pr">Proposed</span><b>Start:</b> the nodal officer exports grievances from {s.portal ? <i>{s.portal.split(" — ")[0].split(" · ")[0]}</i> : "CPGRAMS"} as a CSV. DaraarVec reads it read-only. This needs no change to the portal.</li>
            <li><span className="tagx pr">Proposed</span><b>Then:</b> a read-only sidecar on a scheduled export from the {s.dept ? "department’s" : "portal’s"} servers. This needs a data-sharing agreement.</li>
            <li><span className="tagx pr">Proposed</span><b>Only if authorised:</b> live API pull{(s.facts || []).some((f) => /CPGRAMS/.test(f)) || cp ? ", possibly via the CPGRAMS integration that already exists" : ""}. Not available today.</li>
          </ol>
        </dd>
      </dl>
      {s.note && <p className="ds-note">⚑ {s.note}</p>}
      <div className="ds-foot">
        <span className="mono ds-src">Sources: {(s.evidence || CPGRAMS.evidence).map((e, i) => <a key={e.href} href={e.href} target="_blank" rel="noopener noreferrer">{i ? " · " : ""}{e.label} ↗</a>)}</span>
        <button className="btn hot" onClick={onRun} title="Jump to the five-step pilot below">Pilot for {s.name} <span className="arr">↓</span></button>
      </div>
    </article>
  );
}

/* ================================================================== flagship */
const FLOW = [
  { k: "Aaple Sarkar", s: "Citizen files a complaint — unchanged", who: "gov", d: "Citizens keep using the Aaple Sarkar grievance portal, app and offices exactly as today. No new form, no new app, no new language rules." },
  { k: "Grievance ingestion", s: "Read-only copy of new complaints", who: "edge", d: "A CSV export, or later a scheduled feed. Every row is checked: bad dates repaired, duplicates flagged, nothing silently dropped." },
  { k: "Param 2 embedding", s: "Meaning, in any Indian language", who: "dv", d: "BharatGen Param 2 turns each complaint into meaning-numbers. Marathi, Hindi, Hinglish or English that say the same thing land close together. No chatbot writes anything." },
  { k: "Structural risk intelligence", s: "Warnings joined into incidents", who: "dv", d: "Complaints are compared with known failure types (cable corrosion, joint fatigue…). Matching reports from different people and languages join into one incident, and warning pressure builds." },
  { k: "PWD / nodal officer", s: "Evidence-backed alert", who: "gov", d: "The officer receives a ranked list with the original citizen words, the reasoning and a printable inspection brief. Humans decide. DaraarVec never closes or edits a grievance." },
];

function Flagship() {
  const [i, setI] = useState(2);
  return (
    <section className="flag-wrap">
      <div className="flag-intro">
        <p className="plain-lead flag-lead">Maharashtra’s <b>Aaple Sarkar</b> grievance portal has been live since 2015 and already routes complaints to departments. What it can’t do is notice that five complaints in three languages about one bridge describe the <b>same developing failure</b>. That is the gap DaraarVec fills.</p>
        <p className="dim" style={{ fontSize: 13 }}>Hover or click a stage to see what happens there.</p>
      </div>
      <div className="flow" role="list">
        <div className="flow-zone gov">Government systems · unchanged</div>
        <div className="flow-zone dv">DaraarVec · read-only</div>
        {FLOW.map((f, n) => (
          <button key={f.k} role="listitem" className={`fnode ${f.who} ${i === n ? "on" : ""}`} onMouseEnter={() => setI(n)} onFocus={() => setI(n)} onClick={() => setI(n)} aria-pressed={i === n}>
            <span className="fn">{String(n + 1).padStart(2, "0")}</span>
            <b>{f.k}</b>
            <small>{f.s}</small>
            {n < FLOW.length - 1 && <span className="fwire" aria-hidden><i /></span>}
          </button>
        ))}
        <div className="flow-back" aria-hidden><span>✕ nothing is written back to Aaple Sarkar</span></div>
      </div>
      <div className="flow-detail" aria-live="polite"><span className="fn">{String(i + 1).padStart(2, "0")}</span><div><b>{FLOW[i].k}</b><p>{FLOW[i].d}</p></div></div>
      <TechDetails paper label="What an Aaple Sarkar export would need to contain">
        <p style={{ marginTop: 0 }}>DaraarVec needs six columns. Aaple Sarkar’s real export format is not public, so the mapping below is a <b>proposal</b> that the nodal officer would confirm.</p>
        <table className="t">
          <thead><tr><th>DaraarVec column</th><th>Meaning</th><th>Likely portal field (to confirm)</th></tr></thead>
          <tbody>
            <tr><td className="mono">token_id</td><td>Unique grievance number</td><td>Grievance / token number</td></tr>
            <tr><td className="mono">timestamp</td><td>When it was filed</td><td>Date of registration</td></tr>
            <tr><td className="mono">asset_id</td><td>Which bridge, road or building</td><td>Derived from location + subject (mapping table)</td></tr>
            <tr><td className="mono">ward_or_location</td><td>Where</td><td>Taluka / ward / address</td></tr>
            <tr><td className="mono">raw_text</td><td>The citizen’s own words, any language</td><td>Grievance description</td></tr>
            <tr><td className="mono">declared_department</td><td>Where the portal routed it</td><td>Department / office</td></tr>
          </tbody>
        </table>
        <p className="dim" style={{ marginBottom: 0 }}>Names and phone numbers are not needed and should be left out of the export.</p>
      </TechDetails>
    </section>
  );
}

/* ================================================================== routes */
const ROUTES = [
  { id: "api", n: "A", t: "Authorised API integration", plain: "DaraarVec pulls new complaints automatically through an interface the portal owner opens for it.",
    need: "A formal agreement and credentials from the state (and possibly DARPG). Not available today.",
    pros: "Near real-time; no manual work.", status: "Needs permission", diag: ["Portal", "API gateway", "DaraarVec"] },
  { id: "csv", n: "B", t: "Secure CSV / batch export", plain: "A nodal officer exports recent grievances as a file and uploads it to DaraarVec on a schedule.",
    need: "The officer’s existing export rights. No change to the portal.", pros: "Works today — try it below.", status: "Works today", diag: ["Portal", "CSV export", "DaraarVec"] },
  { id: "sidecar", n: "C", t: "Read-only intelligence sidecar", plain: "DaraarVec runs next to the portal on government infrastructure and reads a copy of its data. It never writes back.",
    need: "Hosting inside the state data centre and a data-sharing order.", pros: "Data never leaves government servers.", status: "Needs agreement", diag: ["Portal DB", "Read copy", "DaraarVec"] },
];

function Routes({ s }: { s: StateRec }) {
  const knownCp = (s.facts || []).some((f) => /CPGRAMS/.test(f)) || s.verify === "cpgrams";
  return (
    <div className="routes">
      {ROUTES.map((r) => (
        <article key={r.id} className={`route r-${r.id}`}>
          <header><span className="rn">{r.n}</span><b>{r.t}</b><span className={`rstat ${r.id === "csv" ? "ok" : ""}`}>{r.status}</span></header>
          <svg viewBox="0 0 300 70" className="rdiag" role="img" aria-label={`${r.diag.join(" to ")}`}>
            {r.diag.map((d, i) => (
              <g key={d} transform={`translate(${i * 105},14)`}>
                <rect width="90" height="38" className={i === 2 ? "dvb" : i === 0 ? "gvb" : "mdb"} />
                <text x="45" y="24" textAnchor="middle">{d}</text>
                {i < 2 && <path d="M92 19h11" className={`wire ${r.id === "api" ? "dash" : ""}`} markerEnd="url(#ah)" />}
              </g>
            ))}
            <defs><marker id="ah" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0 0L6 3L0 6z" fill="currentColor" /></marker></defs>
          </svg>
          <p>{r.plain}</p>
          <dl>
            <dt><span className="tagx pr">Proposed</span> Needs</dt><dd>{r.need}</dd>
            <dt>Benefit</dt><dd>{r.pros}</dd>
            {r.id === "api" && <><dt><span className="tagx ex">Exists</span> For {s.name}</dt><dd>{knownCp ? "The state portal is linked with CPGRAMS (see sources). That is a government-to-government link, not access for DaraarVec." : "No public API found for this portal."}</dd></>}
          </dl>
        </article>
      ))}
    </div>
  );
}

/* ================================================================== workflow */
const STEPS = ["Connect portal", "Ingest complaints", "Read with Param 2", "Cluster warnings", "Deliver alerts"];

function Workflow({ ctx, s }: { ctx: Ctx; s: StateRec }) {
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [prev, setPrev] = useState<any>(null);
  const [res, setRes] = useState<any>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  useEffect(() => { setStep(0); setPrev(null); setRes(null); setErr(null); }, [s.code]);

  const ingest = async () => {
    setBusy(true); setErr(null);
    try { const p = await (file ? api.upload(file) : api.sample()); setPrev(p); setStep(2); toast("Export ingested", `${p.counts.total} rows read, ${p.counts.ok + p.counts.repaired} usable.`, "info"); }
    catch (e: any) { setErr(e.message); toast("Couldn’t read the export", e.message, "err"); } finally { setBusy(false); }
  };
  const analyse = async () => {
    setBusy(true); setErr(null);
    try { const r = await api.process(prev.staged_id); setRes(r); setStep(3); ctx.refreshMeta(); toast("Param 2 read every complaint", `${r.embed.model_texts} new model calls · ${r.embed.cache_hits} from cache.`, "ok"); }
    catch (e: any) { setErr(e.message); toast("Analysis failed", e.message, "err"); } finally { setBusy(false); }
  };

  const scripts = res ? new Set(res.assets.flatMap((a: any) => a.scripts)).size : 0;
  const hot = res ? res.assets.filter((a: any) => a.alert_level !== "GREEN").sort((a: any, b: any) => b.pressure - a.pressure) : [];
  const portal = s.portal ? s.portal.split(" — ")[0].split(" · ")[0] : "CPGRAMS";

  return (
    <section className="wf console void">
      <ol className="wf-steps" aria-label="Pilot progress">
        {STEPS.map((t, i) => (
          <li key={t} className={i < step ? "done" : i === step ? "cur" : ""} aria-current={i === step ? "step" : undefined}>
            <button disabled={i > step || busy} onClick={() => setStep(i)} title={i > step ? "Finish the earlier steps first" : `Go to step ${i + 1}`}><span>{i + 1}</span>{t}</button>
          </li>
        ))}
      </ol>

      <div className="wf-body">
        {step === 0 && (
          <div className="wf-pane">
            <h4>1 · Connect {s.name}’s existing portal</h4>
            <p>Portal: <b>{portal}</b>{s.url && <> · <a className="ext" href={s.url} target="_blank" rel="noopener noreferrer">{s.url.replace(/^https?:\/\//, "")} ↗</a></>}</p>
            <div className="wf-routes" role="radiogroup" aria-label="Connection route">
              {ROUTES.map((r) => (
                <label key={r.id} className={`wf-route ${r.id !== "csv" ? "locked" : ""}`} title={r.id !== "csv" ? r.need : "Available now"}>
                  <input type="radio" name="route" checked={r.id === "csv"} disabled={r.id !== "csv"} readOnly />
                  <b>{r.n} · {r.t}</b><small>{r.id === "csv" ? "Available — no government action needed" : "Locked — " + r.need}</small>
                </label>
              ))}
            </div>
            <button className="btn hot" onClick={() => setStep(1)}>Use CSV export <span className="arr">→</span></button>
          </div>
        )}

        {step === 1 && (
          <div className="wf-pane">
            <h4>2 · Ingest citizen complaints</h4>
            <p>Use the <b>80-row demo export</b>: fictional complaints in several Indian languages, laid out as a portal export would be. Or upload a real CSV with the six columns shown under the flagship section.</p>
            <div className="row wrap" style={{ gap: 10 }}>
              <button className={`btn ${!file ? "hot" : ""}`} onClick={() => setFile(null)} aria-pressed={!file}>Demo export · 80 rows</button>
              <button className={`btn ${file ? "hot" : ""}`} onClick={() => fileRef.current?.click()} aria-pressed={!!file}>{file ? `File: ${file.name}` : "Choose my own CSV…"}</button>
              <input ref={fileRef} type="file" accept=".csv,text/csv" hidden onChange={(e) => setFile(e.target.files?.[0] || null)} />
            </div>
            <p className="dim" style={{ fontSize: 12 }}>The demo export is synthetic and labelled so on every screen. It is not real {portal} data.</p>
            <button className={`btn hot ${busy ? "busy" : ""}`} disabled={busy} onClick={ingest}>{busy ? "Reading & checking…" : <>Ingest {file ? "file" : "demo export"} <span className="arr">→</span></>}</button>
          </div>
        )}

        {step === 2 && prev && (
          <div className="wf-pane">
            <h4>3 · Read every complaint with Param 2</h4>
            <div className="wf-kpis">
              <K k="Rows read" v={prev.counts.total} />
              <K k="Ready" v={prev.counts.ok} />
              <K k="Auto-fixed" v={prev.counts.repaired} />
              <K k="Duplicates" v={prev.counts.duplicate} />
              <K k="Set aside" v={prev.counts.quarantined} s="kept, not dropped" />
            </div>
            <p>Columns found: {prev.columns_found.map((c: string) => <code key={c}>{c}</code>)}{prev.columns_missing.length > 0 && <> · <span style={{ color: "var(--alert)" }}>missing: {prev.columns_missing.join(", ")}</span></>}</p>
            <button className={`btn hot ${busy ? "busy" : ""}`} disabled={busy} onClick={analyse}>{busy ? "Param 2 is reading…" : <>Analyse {prev.counts.ok + prev.counts.repaired} complaints <span className="arr">→</span></>}</button>
          </div>
        )}

        {step === 3 && res && (
          <div className="wf-pane">
            <h4>4 · Identify and cluster structural warnings</h4>
            <div className="wf-kpis">
              <K k="Complaints read" v={res.counts.scored} />
              <K k="Writing systems" v={scripts} />
              <K k="Structural warnings" v={res.counts.structural} hot />
              <K k="Near-misses" v={res.counts.near_miss} s="for a human glance" />
              <K k="Incidents" v={res.clusters.length} s="groups of matching reports" />
              <K k="Routine" v={res.counts.routine} s="left in normal queue" />
            </div>
            <div className="wf-bar" aria-label="Share of structural warnings">
              <i style={{ flex: res.counts.structural }} className="s" /><i style={{ flex: res.counts.near_miss }} className="n" /><i style={{ flex: Math.max(0, res.counts.routine - res.counts.near_miss) }} className="r" />
            </div>
            <button className="btn hot" onClick={() => setStep(4)}>Deliver to officers <span className="arr">→</span></button>
          </div>
        )}

        {step === 4 && res && (
          <div className="wf-pane">
            <h4>5 · Deliver evidence-backed alerts</h4>
            <p>{hot.length ? <>These assets would go to the <b>PWD executive engineer / nodal officer</b>, ranked by warning pressure. Each comes with the citizens’ original words and an inspection brief.</> : "No asset crossed the alert line in this export — nothing would be escalated."}</p>
            <div className="wf-alerts">
              {hot.map((a: any) => (
                <div key={a.asset_id} className="wf-alert">
                  <Lvl l={a.alert_level} />
                  <div><b>{a.asset_id}</b><small>{a.location} · {a.n_structural} structural reports · {a.scripts.length} scripts</small></div>
                  <button className="btn" onClick={() => ctx.go("inspection", res.batch_id, a.asset_id)} title="Open the printable checklist for engineers">Inspection brief</button>
                  <button className="btn hot" onClick={() => ctx.go("triage", res.batch_id, a.asset_id)} title="Open this batch in Triage, where you can escalate to PWD">Review & escalate →</button>
                </div>
              ))}
            </div>
            <p className="dim" style={{ fontSize: 12 }}>Batch <code>{res.batch_id}</code> is saved in this app. Nothing was sent to {portal} or to any officer. Escalating is a separate, deliberate click in Triage.</p>
            <button className="btn" onClick={() => { setStep(1); setPrev(null); setRes(null); }}>Run again</button>
          </div>
        )}
        {err && <ErrorBox error={err} onRetry={() => setErr(null)} hint="The pilot runs on this app’s backend (port 8000)." />}
      </div>
    </section>
  );
}

function K({ k, v, s, hot }: { k: string; v: number; s?: string; hot?: boolean }) {
  return <div className="kpi"><span className="k">{k}</span><span className="v" style={hot ? { color: "var(--alert)" } : undefined}>{v}</span>{s && <span className="s">{s}</span>}</div>;
}
