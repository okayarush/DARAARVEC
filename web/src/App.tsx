import { useCallback, useEffect, useMemo, useState } from "react";
import { api, onCall } from "./api";
import { Drawer, Lvl, useAsync } from "./components/ui";
import { Info, TechDetails } from "./components/help";
import { Toaster } from "./components/toast";
import Tour, { TOUR_KEY } from "./components/Tour";
import { GLOSSARY } from "./components/glossary";
import { GROUP_DESC, LEVEL_WORDS, NAV } from "./nav";
import { Icon, SuspensionArt } from "./components/art";
import Intro from "./pages/Intro";
import Command from "./pages/Command";
import Triage from "./pages/Triage";
import Lab from "./pages/Lab";
import Genealogy from "./pages/Genealogy";
import Fingerprint from "./pages/Fingerprint";
import NearMiss from "./pages/NearMiss";
import Replay from "./pages/Replay";
import Inspection from "./pages/Inspection";
import BlackBox from "./pages/BlackBox";
import Evaluation from "./pages/Evaluation";
import Implementation from "./pages/Implementation";

export type Ctx = { bid: string; aid: string; setCtx: (bid: string, aid?: string) => void; go: (route: string, bid?: string, aid?: string) => void; batches: any[]; refreshMeta: () => void };

const base = (p: string) => p.split("/").pop() || p;

function parseHash() {
  const [route, q] = (location.hash.replace(/^#\/?/, "") || "intro").split("?");
  const p = new URLSearchParams(q || "");
  return { route: route || "intro", bid: p.get("b") || "replay", aid: p.get("a") || "", tour: p.get("tour") === "1" };
}

export default function App() {
  const [h, setH] = useState(parseHash());
  const [metaTick, setMetaTick] = useState(0);
  const [showCalls, setShowCalls] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [tour, setTour] = useState(false);
  const meta = useAsync(() => api.meta(), [metaTick]);
  const batch = useAsync(() => api.batch(h.bid).catch(() => null), [h.bid]);

  useEffect(() => {
    const f = () => setH(parseHash());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  useEffect(() => onCall(() => setMetaTick((t) => t + 1)), []);
  useEffect(() => { // poll while the model warms up
    if (meta.data?.warm?.status === "loading") { const id = setTimeout(() => setMetaTick((t) => t + 1), 2500); return () => clearTimeout(id); }
  }, [meta.data]);

  useEffect(() => { // “Take the tour” buttons anywhere dispatch dv:tour
    const f = () => { if (parseHash().route !== "command") location.hash = location.hash.replace(/#\/?[^?]*/, "#/command"); setTour(true); };
    window.addEventListener("dv:tour", f);
    return () => window.removeEventListener("dv:tour", f);
  }, []);
  useEffect(() => { // first visit (or ?tour=1) → guided tour on the Command Centre
    if (h.route !== "command") return;
    if (h.tour || !localStorage.getItem(TOUR_KEY)) setTour(true);
  }, [h.route, h.tour]);

  const go = useCallback((route: string, bid?: string, aid?: string) => {
    const b = bid ?? h.bid, a = aid ?? h.aid;
    location.hash = `#/${route}?b=${b}${a ? `&a=${encodeURIComponent(a)}` : ""}`;
  }, [h]);
  const assets: any[] = batch.data?.assets || [];
  const aid = h.aid && assets.some((a) => a.asset_id === h.aid) ? h.aid : assets[0]?.asset_id || "";
  const ctx: Ctx = useMemo(() => ({
    bid: h.bid, aid, batches: meta.data?.batches || [],
    setCtx: (bid, a) => go(h.route, bid, a ?? ""), go, refreshMeta: () => setMetaTick((t) => t + 1),
  }), [h, aid, meta.data, go]);

  if (h.route === "intro") return <Intro
    onEnter={() => { location.hash = "#/command?b=demo&a=MORBI_JHULTO_PUL&tour=1"; }}
    onSkipTour={() => { localStorage.setItem(TOUR_KEY, "skipped"); go("command", "demo", "MORBI_JHULTO_PUL"); }} />;

  const Page = ({ command: Command, triage: Triage, lab: Lab, genealogy: Genealogy, fingerprint: Fingerprint, nearmiss: NearMiss,
    replay: Replay, inspection: Inspection, blackbox: BlackBox, eval: Evaluation, implementation: Implementation } as any)[h.route] || Command;
  const curBatch = ctx.batches.find((b) => b.id === h.bid);
  const warm = meta.data?.warm?.status;
  const sess = meta.data?.session;

  return (
    <div className="shell">
      <header className="topbar">
        <a className="brand" href="#/intro" title="Replay the opening">
          <span className="brand-word">DARAARVEC</span><span className="brand-slash" />
        </a>
        <div className="ctx">
          <label className="tpill">
            <span className="k">Dataset<Info text={<>The batch of citizen reports you’re viewing. <b>Synthetic</b> batches are clearly-labelled demo data; you can add your own in <b>Batch Triage</b>.</>} /></span>
            <select value={h.bid} onChange={(e) => ctx.setCtx(e.target.value)} aria-label="Dataset">
              {ctx.batches.map((b) => <option key={b.id} value={b.id}>{base(b.source)}</option>)}
            </select>
            <span className="chev">{Icon.chevron}</span>
          </label>
          <label className="tpill">
            <span className="k">Asset<Info text={<>The bridge, building or road you’re investigating. Most screens follow this choice. The colour word tells you its current alert level: <b>RED</b> = act now, <b>AMBER</b> = watch, <b>GREEN</b> = no action.</>} /></span>
            <select value={aid} onChange={(e) => ctx.setCtx(h.bid, e.target.value)} aria-label="Asset">
              {assets.map((a) => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} · {a.alert_level} — {LEVEL_WORDS[a.alert_level] || ""}</option>)}
            </select>
            <span className="chev">{Icon.chevron}</span>
          </label>
          {curBatch && (
            <div className="tpill ro" title={curBatch.synthetic ? "Demo data: hand-written fictional citizen reports, labelled as such on every screen" : "Real records uploaded by an officer in this session"}>
              <span className="k">Mode</span><span className="v">{curBatch.synthetic ? "Synthetic (Demo)" : "Uploaded"}</span>
            </div>
          )}
        </div>
        <button className="help-btn" onClick={() => setShowHelp(true)} title="Help: guided tour, module map and glossary of every term" aria-label="Open help">
          <span className="q">?</span><span>Help</span>
        </button>
        <button className="p2pill" onClick={() => setShowCalls(true)} data-tour="p2"
          title="The only AI model used: Param 2 turns text into meaning-numbers. No chatbot or LLM writes anything. Click to see every call it has made."
          aria-label="AI model status and call log">
          <span className={`live ${warm === "loading" ? "loading" : warm === "error" ? "error" : ""}`} />
          <b>BharatGen Param 2</b>
          <span className="sep" />
          <span className="nollm" title="Zero large language models (chatbots): nothing is generated, so nothing can be made up">{Icon.noLLM}0 LLMs</span>
          <span className="sep" />
          <span className="calls"><span key={sess?.model_texts} className="count bump">{sess?.model_texts ?? "…"}</span> calls</span>
        </button>
      </header>
      <nav className="rail" aria-label="Sections">
        <div className="rail-list">
          {NAV.map((it, i) => (
            <div key={it.route} className="rail-group">
              {(i === 0 || NAV[i - 1].group !== it.group) && <h6 title={GROUP_DESC[it.group]}><span>{it.group}</span></h6>}
              <a href={`#/${it.route}?b=${h.bid}${aid ? `&a=${encodeURIComponent(aid)}` : ""}`} className={h.route === it.route ? "on" : ""}
                title={`${it.label} — ${it.sub}`} aria-current={h.route === it.route ? "page" : undefined} data-tour={`nav-${it.route}`}>
                <span className="n">{String(i + 1).padStart(2, "0")}</span>
                <span className="lbl">{it.label}<small>{it.sub}</small></span>
              </a>
            </div>
          ))}
        </div>
        <div className="rail-foot" title={`Settings in use — λ ${meta.data?.calibration?.lambda} · τ ${meta.data?.calibration?.tau} · cluster ${meta.data?.calibration?.cluster_threshold} · θ ${meta.data?.calibration?.theta_velocity} · space ${meta.data?.calibration?.space} · provider ${meta.data?.provider}. Read-only sidecar: augments, never replaces, physical inspection.`}>
          <b>//</b>
          <span>Cross-Lingual<br />Infrastructure<br />Intelligence Platform</span>
        </div>
        <SuspensionArt className="rail-art" />
      </nav>
      <main className="main" key={h.route + h.bid}>
        <Page ctx={ctx} />
      </main>
      {showCalls && <CallLog onClose={() => setShowCalls(false)} meta={meta.data} />}
      {showHelp && <HelpDrawer onClose={() => setShowHelp(false)} route={h.route}
        onTour={() => { setShowHelp(false); if (h.route !== "command") go("command"); setTour(true); }}
        onGo={(r) => { setShowHelp(false); go(r); }} />}
      {tour && h.route === "command" && <Tour ctx={ctx} onClose={() => {
        setTour(false); localStorage.setItem(TOUR_KEY, "done");
        if (h.tour) history.replaceState(null, "", location.hash.replace(/&tour=1/, ""));
      }} />}
      <Toaster />
    </div>
  );
}

function CallLog({ onClose, meta }: { onClose: () => void; meta: any }) {
  const c = useAsync(() => api.calls(), []);
  if (c.error) return <Drawer onClose={onClose} title={<div className="mono up" style={{ fontSize: 11 }}>AI usage ledger</div>}><div className="error-block">⚠ Couldn’t load the call log: {c.error} <button className="btn" onClick={c.reload}>Try again</button></div></Drawer>;
  return (
    <Drawer onClose={onClose} title={<div className="mono up" style={{ fontSize: 11 }}>AI usage ledger · Param 2</div>}>
      <p className="plain-lead" style={{ marginTop: 0 }}>
        Param 2 is the <b>only</b> AI in DaraarVec. It reads each report once and turns its meaning into numbers.
        Everything after that — scoring, grouping, alerts — is ordinary arithmetic you can check. This panel counts every time the model is used.
      </p>
      <TechDetails label="Model & logging details">
        Model <b>{meta?.model_id}</b> via <b>{meta?.provider}</b>. Every cache miss calls the model once per text and appends a line to
        <span className="mono"> logs/param2_calls.jsonl</span>. Cache hits reuse a stored vector (sha256 of model|dim|text). LLM calls: <b>0</b>.
        Model status: <b>{meta?.warm?.status}</b>{meta?.warm?.device ? ` on ${meta.warm.device}` : ""}.
      </TechDetails>
      <div style={{ height: 14 }} />
      {c.data && (
        <>
          <div className="row" style={{ marginBottom: 14 }}>
            <div className="kpi"><span className="k">This session<Info text="Sentences sent to the model since the server started. Repeated sentences are reused from a cache and not counted here." /></span><span className="v">{c.data.session.model_texts}</span><span className="s">{c.data.session.cache_hits} cache hits</span></div>
            <div className="kpi"><span className="k">All time</span><span className="v">{c.data.lifetime_texts}</span><span className="s">{c.data.lifetime_batches} batches</span></div>
          </div>
          <div className="mono up dim" style={{ fontSize: 10, margin: "10px 0 6px" }}>Sentences read, by screen</div>
          {Object.entries(c.data.by_module).sort((a: any, b: any) => b[1] - a[1]).map(([k, v]: any) => (
            <div key={k} className="row mono" style={{ fontSize: 11, justifyContent: "space-between", borderBottom: "1px solid var(--line)", padding: "4px 0" }}>
              <span>{k}</span><span>{v}</span>
            </div>
          ))}
          <TechDetails label={`Latest log lines (${c.data.entries.length})`}>
            {c.data.entries.map((e: any, i: number) => (
              <div key={i} className="mono" style={{ fontSize: 10.5, color: "var(--text-2)", padding: "3px 0", borderBottom: "1px solid var(--line)" }}>
                {e.ts.slice(0, 19).replace("T", " ")} · n={e.n_texts} · {e.caller} · Σ{e.cumulative}{e.provider ? ` · ${e.provider}` : ""}
              </div>
            ))}
          </TechDetails>
        </>
      )}
    </Drawer>
  );
}

function HelpDrawer({ onClose, onTour, onGo, route }: { onClose: () => void; onTour: () => void; onGo: (r: string) => void; route: string }) {
  const [q, setQ] = useState("");
  const terms = Object.entries(GLOSSARY).filter(([, g]) => !q || (g.term + " " + g.plain).toLowerCase().includes(q.toLowerCase()));
  return (
    <Drawer onClose={onClose} title={<div className="mono up" style={{ fontSize: 11 }}>Help · how to use DaraarVec</div>}>
      <div className="help-sec">
        <p className="plain-lead" style={{ marginTop: 0 }}>
          DaraarVec reads citizen complaints in <b>any Indian language</b>, finds the ones that describe the <b>same structural danger</b>,
          and raises an alert when several independent people are worried about the same bridge, building or road.
        </p>
        <button className="btn hot" onClick={onTour}>▶ Take the 1-minute guided tour</button>
      </div>
      <div className="help-sec">
        <h3>Where do I go?</h3>
        {NAV.map((it, i) => (
          <div key={it.route}>
            {(i === 0 || NAV[i - 1].group !== it.group) && <div className="help-grp" title={GROUP_DESC[it.group]}>{it.group}</div>}
            <button className="help-mod" onClick={() => onGo(it.route)} aria-current={route === it.route ? "page" : undefined}>
              <span className="n">{String(i + 1).padStart(2, "0")}</span>
              <span className="l">{it.label}{route === it.route && <span className="dim mono" style={{ fontSize: 10 }}> · you are here</span>}</span>
              <span className="arr">→</span>
              <span className="d">{it.sub}</span>
            </button>
          </div>
        ))}
      </div>
      <div className="help-sec">
        <h3>What the colours mean</h3>
        <div className="lvl-legend">
          <div><Lvl l="GREEN" /><span>No action needed. Few or no structural warnings.</span></div>
          <div><Lvl l="AMBER" /><span>Watch closely. Several independent warnings — review soon.</span></div>
          <div><Lvl l="RED" /><span>Escalate now. Strong, corroborated or fast-rising warnings.</span></div>
        </div>
      </div>
      <div className="help-sec">
        <h3>Glossary · every term in plain English</h3>
        <input className="help-search" placeholder="Search a term, e.g. margin, PCA, pressure…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search glossary" />
        <dl style={{ margin: 0 }}>
          {terms.map(([k, g]) => (
            <div key={k} className="gloss-it">
              <dt>{g.term}</dt>
              <dd>{g.plain}</dd>
              {g.tech && <dd className="tech-l">{g.tech}</dd>}
            </div>
          ))}
          {!terms.length && <div className="dim" style={{ padding: 10 }}>No term matches “{q}”.</div>}
        </dl>
      </div>
    </Drawer>
  );
}
