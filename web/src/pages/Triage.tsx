import { useEffect, useMemo, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, MODES, reduced } from "../api";
import { Drawer, ErrorBox, Loading, Lvl, ModeChip, PageHead, Prov, Script, useAsync } from "../components/ui";
import { clickable, Empty, Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { toast } from "../components/toast";
import { LEVEL_WORDS } from "../nav";
import "./triage.css";

type Stage = "results" | "upload" | "preview" | "sorting";

export default function Triage({ ctx }: { ctx: Ctx }) {
  const [stage, setStage] = useState<Stage>("results");
  const [preview, setPreview] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [fresh, setFresh] = useState<any>(null);
  const cur = useAsync(() => api.batch(ctx.bid), [ctx.bid]);

  const stagePreview = async (p: Promise<any>) => {
    setErr(null); setBusy(true);
    try { const r = await p; setPreview(r); setStage("preview"); toast("File checked", `${r.counts.total} rows read — review them, then press Analyse.`, "info"); }
    catch (e: any) { setErr(e.message); toast("Couldn’t read that file", e.message, "err"); } finally { setBusy(false); }
  };
  const process = async () => {
    setErr(null); setBusy(true); setStage("sorting"); setFresh(null);
    try {
      const r = await api.process(preview.staged_id);
      setFresh(r);
      ctx.refreshMeta();
      toast("Analysis complete", `${r.counts?.structural ?? r.rows?.filter((x: any) => x.failure_mode).length ?? ""} structural reports found. Sorting them into lanes…`, "ok");
    } catch (e: any) { setErr(e.message); setStage("preview"); toast("Analysis failed", e.message, "err"); } finally { setBusy(false); }
  };

  const data = fresh || cur.data;
  return (
    <div className="page">
      <PageHead route="triage"
        title={<>Triage the <em>queue</em></>}
        what={<>Bring a batch of citizen complaints into DaraarVec. It checks every row, reads its meaning in any language, and sorts the urgent structural warnings from ordinary complaints.</>}
        sub="Nothing is silently dropped, and nothing is ever written back to the grievance portal — DaraarVec only reads."
        how={{ steps: [
          <><b>Upload</b> the CSV export from your grievance portal — or load the 80-row sample to try it.</>,
          <><b>Check</b>: broken rows (no text, bad dates, duplicates) are flagged and set aside, never deleted.</>,
          <><b>Analyse</b>: <Term k="param2">Param 2</Term> reads each report’s meaning; it is compared with five structural failure types and with ordinary complaints.</>,
          <><b>Sort</b>: reports land in Structural, <Term k="nearmiss">Near-miss</Term> or Routine lanes; matching reports are grouped into incidents.</>,
          <><b>Act</b>: escalate an asset to the Public Works Department, print its inspection brief, or export the queue.</>,
        ], tech: <>Pipeline: validate → embed (Param 2, 1024-d, lens space) → contrastive margin M = best failure-phrase match − λ·closest routine type + α·labelled-examples vote → classify (M &gt; τ) → mode-gated clustering → causal collapse-pressure replay per asset.</> }}
        right={<>
          {stage === "results" && <button className="btn solid" title="Start a new batch: upload a CSV or load the sample" onClick={() => { setStage("upload"); setPreview(null); }}>New upload <span className="arr">↑</span></button>}
          {stage !== "results" && stage !== "sorting" && <button className="btn" onClick={() => setStage("results")}>Back to current queue</button>}
        </>} />
      <div className="steps-bar" aria-label="Progress">
        {[["upload", "Upload"], ["preview", "Check"], ["sorting", "Analyse"], ["results", "Sorted queue"]].map(([k, l], i) => {
          const order = ["upload", "preview", "sorting", "results"], at = order.indexOf(stage);
          return <span key={k} className={stage === k ? "on" : i < at ? "done" : ""} aria-current={stage === k ? "step" : undefined}><b>{i + 1}</b>{l}</span>;
        })}
      </div>
      {err && <ErrorBox error={err} />}
      {stage === "upload" && <Upload busy={busy} onFile={(f) => stagePreview(api.upload(f))} onSample={() => stagePreview(api.sample())} />}
      {stage === "preview" && preview && <Preview p={preview} busy={busy} onProcess={process} onCancel={() => setStage("upload")} />}
      {stage === "sorting" && (
        <Sorter preview={preview} result={fresh} onDone={() => { setStage("results"); if (fresh) ctx.setCtx(fresh.batch_id); }} />
      )}
      {stage === "results" && (cur.loading && !data ? <Loading what="Loading queue" /> : cur.error && !data ? <ErrorBox error={cur.error} onRetry={cur.reload} /> :
        data && <Queue d={data} ctx={ctx} />)}
    </div>
  );
}

/* ------------------------------------------------------------------ 1. upload */
function Upload({ onFile, onSample, busy }: { onFile: (f: File) => void; onSample: () => void; busy: boolean }) {
  const [over, setOver] = useState(false);
  const inp = useRef<HTMLInputElement>(null);
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr", gap: 14 }}>
      <label className={`drop ${over ? "over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) onFile(f); }}>
        <input ref={inp} type="file" accept=".csv,text/csv" hidden onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
        <div className="display" style={{ fontSize: 46 }}>{busy ? "Checking rows…" : "Drop CSV export"}</div>
        <div className="mono up dim" style={{ fontSize: 11, marginTop: 10 }}>or click to choose a file · up to 10 MB</div>
        <div className="dim" style={{ fontSize: 13, marginTop: 10, maxWidth: "42ch", textAlign: "center" }}>The complaints export from your grievance portal. Any language, any script — reports are never translated.</div>
        <div className="drop-crosshair" />
      </label>
      <div className="console">
        <div className="hd"><b>No file handy?</b></div>
        <div className="bd">
          <p className="plain-lead" style={{ marginTop: 0 }}>Load a sample export of <b>80 fictional complaints</b> about Morbi’s bridge, roads and civic buildings, written in several Indian languages.</p>
          <button className="btn hot" disabled={busy} onClick={onSample}>{busy ? "Loading…" : <>Load sample export · 80 rows <span className="arr">→</span></>}</button>
          <div className="mono dim" style={{ fontSize: 10, marginTop: 6 }}>aaple_sarkar_morbi_export.csv — SYNTHETIC, hand-authored</div>
          <TechDetails label="What columns the file needs">
          {[["token_id", "AA-YYYY-NNNNN · missing → ROW-n"], ["timestamp", "ISO-8601 · naive → IST (+05:30), logged"], ["asset_id", "missing → UNASSIGNED (never cross-clustered)"],
            ["ward_or_location", "optional"], ["raw_text", "required · original script, never translated"], ["declared_department", "optional"]].map(([c, n]) => (
            <div key={c} style={{ display: "grid", gridTemplateColumns: "150px 1fr", gap: 10, padding: "6px 0", borderBottom: "1px solid var(--line)", fontSize: 12 }}>
              <span className="mono" style={{ color: c === "raw_text" ? "var(--alert)" : "var(--text)" }}>{c}</span><span className="muted">{n}</span>
            </div>
          ))}
          <div className="caveat" style={{ marginTop: 12 }}>Rows that cannot be scored are <b>quarantined</b>, listed, and exportable. Exact duplicates are kept and marked. Embedding failures leave rows <b>PENDING_EMBED</b>, never deleted. Encodings UTF-8/UTF-16; separators , ; tab |. Schema per PRD §7.1.</div>
          </TechDetails>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 2. preview */
const ST_COL: Record<string, string> = { ok: "var(--ok)", repaired: "var(--signal)", duplicate: "var(--f5)", quarantined: "var(--alert)" };
const ST_TXT: Record<string, [string, string]> = {
  ok: ["Ready", "Complete and valid — will be analysed."],
  repaired: ["Auto-fixed", "A small problem was fixed automatically (e.g. a missing timezone). Will be analysed; the fix is logged."],
  duplicate: ["Duplicate", "An exact copy of another row. Kept and marked, so it can’t inflate the risk."],
  quarantined: ["Set aside", "Can’t be analysed (e.g. no text). Kept, listed and exportable — never deleted."],
};
function Preview({ p, onProcess, onCancel, busy }: any) {
  const c = p.counts, scorable = c.ok + c.repaired;
  const [filter, setFilter] = useState<string>("all");
  const rows = p.rows.filter((r: any) => filter === "all" || r.status === filter);
  return (
    <div className="col">
      <div className="console">
        <div className="hd"><b>Step 2 · Check the rows</b> · {p.filename}<span style={{ flex: 1 }} />
          {p.columns_missing.length > 0 && <span className="sig">missing columns: {p.columns_missing.join(", ")}</span>}</div>
        <SectionHint>Each block is a group of rows. <b>Click a block</b> to show only those rows below; click it again to show all.</SectionHint>
        <div className="statusbar">
          {(["ok", "repaired", "duplicate", "quarantined"] as const).map((k) => c[k] > 0 && (
            <button key={k} className={filter === k ? "on" : ""} onClick={() => setFilter(filter === k ? "all" : k)} aria-pressed={filter === k}
              title={`${ST_TXT[k][1]} Click to ${filter === k ? "show all rows" : "show only these rows"}.`}
              style={{ flexGrow: c[k], borderTop: `3px solid ${ST_COL[k]}` }}>
              <span className="display" style={{ fontSize: 30 }}>{c[k]}</span><span className="mono up" style={{ fontSize: 10 }}>{ST_TXT[k][0]}</span>
            </button>
          ))}
        </div>
        <div className="row center" style={{ padding: 14, borderTop: "1px solid var(--line)" }}>
          <span className="muted" style={{ flex: 1 }}><b style={{ color: "var(--text)" }}>{scorable}</b> of {c.total} rows will be read by the AI and sorted.
            {c.quarantined + c.duplicate > 0 && <> {c.quarantined + c.duplicate} stay visible with their reason.</>}
            <br /><span className="dim" style={{ fontSize: 12 }}>Next: each report is compared with five structural failure types and with ordinary complaints. Usually takes a few seconds (instant for reports seen before).</span></span>
          <button className="btn" onClick={onCancel} title="Go back and choose a different file">Cancel</button>
          <button className={`btn hot ${busy ? "busy" : ""}`} disabled={busy || !scorable} onClick={onProcess}>{busy ? "Analysing" : <>Analyse {scorable} reports with Param 2 <span className="arr">→</span></>}</button>
        </div>
      </div>
      <div className="console" style={{ maxHeight: 460, overflow: "auto" }}>
        <table className="t">
          <thead><tr><th>Row</th><th>Status</th><th>Ticket ID</th><th>Filed at</th><th>Asset</th><th>Text</th><th>Issues</th></tr></thead>
          <tbody>
            {rows.slice(0, 400).map((r: any) => (
              <tr key={r.row_no}>
                <td className="mono dim">{r.row_no}</td>
                <td><span className="chip" style={{ color: ST_COL[r.status] }} title={ST_TXT[r.status]?.[1]}>{ST_TXT[r.status]?.[0] || r.status}</span></td>
                <td className="mono" style={{ fontSize: 11 }}>{r.token_id || "—"}</td>
                <td className="mono" style={{ fontSize: 11 }}>{r.timestamp ? fmtT(r.timestamp) : "—"}</td>
                <td className="mono" style={{ fontSize: 11 }}>{r.asset_id || "—"}</td>
                <td className="quote" style={{ fontSize: 13, maxWidth: 420 }}>{r.raw_text || <span className="dim">(empty)</span>}</td>
                <td style={{ fontSize: 11, color: "var(--text-2)" }}>{r.issues.join(" · ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <div className="bd dim">No rows in this group.</div>}
        {rows.length > 400 && <div className="bd dim mono">Showing the first 400 of {rows.length} rows.</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 3. the sort: routine falls away, structure rises and fuses */
function Sorter({ preview, result, onDone }: { preview: any; result: any; onDone: () => void }) {
  const [phase, setPhase] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(1100);
  useEffect(() => { if (box.current) setW(box.current.clientWidth); }, []);
  useEffect(() => {
    if (!result) return;
    if (reduced()) { onDone(); return; }
    const a = setTimeout(() => setPhase(1), 250), b = setTimeout(() => setPhase(2), 2300), c = setTimeout(onDone, 4600);
    return () => { clearTimeout(a); clearTimeout(b); clearTimeout(c); };
  }, [result]);
  const items = useMemo(() => {
    const src = (result?.rows || preview.rows.filter((r: any) => r.status === "ok" || r.status === "repaired")).slice(0, 240);
    const clusters: string[] = [];
    src.forEach((r: any) => r.cluster_id && !clusters.includes(r.cluster_id) && clusters.push(r.cluster_id));
    let nm = 0, rt = 0;
    const perCluster: Record<string, number> = {};
    return src.map((r: any, i: number) => {
      const lane = !r.classification ? "pending" : r.failure_mode ? "struct" : r.near_miss ? "near" : "routine";
      let tx = 0, ty = 0;
      if (lane === "struct") {
        const ci = clusters.indexOf(r.cluster_id), k = (perCluster[r.cluster_id] = (perCluster[r.cluster_id] || 0) + 1) - 1;
        tx = 0.42 + (ci % 6) * 0.095; ty = 40 + Math.floor(ci / 6) * 120 + k * 9;
      } else if (lane === "near") { tx = 0.42 + (nm % 6) * 0.095; ty = 300 + Math.floor(nm++ / 6) * 9; }
      else { tx = 0.02 + (rt % 4) * 0.085; ty = 330 + Math.floor(rt++ / 4) * 5.5; }
      return { r, i, lane, tx, ty, col: r.failure_mode ? MODE_HEX[r.failure_mode] : lane === "near" ? "#e6d14a" : "#555" };
    });
  }, [result, preview]);
  return (
    <div className="console void sorter" ref={box}>
      <div className="hd"><b>{result ? (phase < 2 ? "Separating structural warnings from routine complaints" : "Matching reports grouped into incidents") : "Param 2 is reading every report…"}</b>
        <span style={{ flex: 1 }} />{result ? `${result.embed.model_texts} new AI calls · ${result.embed.cache_hits} reused` : "this takes a few seconds"}
        {result && <button className="btn" style={{ marginLeft: 12 }} onClick={onDone} title="Skip the animation and go straight to the sorted queue">Skip animation →</button>}</div>
      <div className="lanes mono up">
        <span style={{ left: "2%", top: 300 }}>Routine · normal 21-day queue</span>
        <span style={{ left: "42%", top: 12 }}>Structural warnings · grouped by incident</span>
        <span style={{ left: "42%", top: 276, color: "var(--signal)" }}>Near-miss · a human should glance</span>
      </div>
      {items.map(({ r, i, lane, tx, ty, col }) => (
        <div key={r.token_id || i} className={`bar ${lane}`} style={{
          background: phase >= 1 ? col : "var(--graphite-3)",
          transform: phase === 0 || !result ? `translate(${W * 0.02}px, ${14 + (i % 60) * 7}px) scaleX(${1})`
            : `translate(${tx * W}px, ${ty}px) scaleX(${lane === "routine" ? 0.32 : 0.36})`,
          transitionDelay: `${(i % 60) * 12}ms`, opacity: phase === 2 && lane === "routine" ? 0.35 : 1,
        }} />
      ))}
      {!result && <div className="scanline" />}
    </div>
  );
}

/* ------------------------------------------------------------------ 4. queue */
const TABS = [["struct", "Structural queue"], ["near", "Near-miss review"], ["routine", "Routine"], ["unscored", "Not scored"], ["all", "All rows"]] as const;
const TAB_TXT: Record<string, string> = {
  struct: "Likely physical danger — review these first. Click any row to see exactly why it was flagged.",
  near: "Borderline reports that came close to the alert line. A human should glance at them.",
  routine: "Ordinary complaints (litter, lights, queues). They keep their normal 21-day handling.",
  unscored: "Rows that couldn’t be analysed — set aside with a reason, never deleted.",
  all: "Every row in this batch.",
};
const EMPTY_LANE: Record<string, string> = {
  struct: "No structural warnings in this batch — good news. Check the Near-miss lane for borderline reports.",
  near: "No borderline reports. Everything was clearly structural or clearly routine.",
  routine: "No routine complaints in this batch.",
  unscored: "Every row could be analysed. Nothing was set aside.",
  all: "This batch has no rows.",
};
function Queue({ d, ctx }: { d: any; ctx: Ctx }) {
  const [tab, setTab] = useState<string>("struct");
  const [open, setOpen] = useState<any>(null);
  const [esc, setEsc] = useState<Record<string, string>>({});
  const [escOpen, setEscOpen] = useState<string | null>(null);
  const [escNote, setEscNote] = useState("");
  const [escErr, setEscErr] = useState<string | null>(null);
  const unscored = [...(d.ingest?.unscored || []), ...d.rows.filter((r: any) => r.pending_embed)];
  const lists: Record<string, any[]> = {
    struct: d.rows.filter((r: any) => r.failure_mode), near: d.near_misses,
    routine: d.rows.filter((r: any) => r.classification === "Routine / Safe" && !r.near_miss), unscored, all: d.rows,
  };
  const list = lists[tab];
  const [escBusy, setEscBusy] = useState(false);
  const escalate = async (aid: string) => {
    setEscErr(null); setEscBusy(true);
    try {
      await api.escalate(d.batch_id, { asset_id: aid, note: escNote.trim() });
      setEsc({ ...esc, [aid]: new Date().toLocaleTimeString() }); setEscOpen(null); setEscNote("");
      toast(`${aid} escalated to PWD`, "Recorded permanently in the Black Box audit log.", "ok");
    } catch (e: any) { setEscErr(e.message); toast("Escalation failed", e.message, "err"); } finally { setEscBusy(false); }
  };
  return (
    <div className="col">
      <div className="row center wrap" style={{ gap: 10 }}>
        <span className="mono up" style={{ fontSize: 11 }}>Batch <b>{d.batch_id}</b> · {d.source}</span>
        <Prov k={d.synthetic ? "SYNTHETIC" : "UPLOADED"} />
        <span style={{ flex: 1 }} />
        <span className="mono up dim" style={{ fontSize: 10 }}>Download as spreadsheet:</span>
        <a className="btn" title="Download only the structural warnings, as a CSV spreadsheet" onClick={() => toast("Download started", "Structural reports CSV", "info")} href={`/api/triage/${d.batch_id}/export.csv?which=structural`}>Structural ↓</a>
        <a className="btn" title="Download every row with its classification, as a CSV spreadsheet" onClick={() => toast("Download started", "All rows CSV", "info")} href={`/api/triage/${d.batch_id}/export.csv?which=all`}>All rows ↓</a>
        <a className="btn" title="Download the rows that were set aside, with reasons" onClick={() => toast("Download started", "Set-aside rows CSV", "info")} href={`/api/triage/${d.batch_id}/export.csv?which=quarantine`}>Set aside ↓</a>
      </div>
      <div className="paper"><SectionHint paper><b>Assets in this batch</b> — one card per bridge, building or road. The colour tag is its alert level; use the buttons to escalate it or investigate further.</SectionHint></div>
      <div className="assetstrip">
        {d.assets.map((a: any) => (
          <div key={a.asset_id} className={`acard ${a.alert_level}`}>
            <div className="row center" style={{ justifyContent: "space-between" }}><span className="row center" style={{ gap: 6 }}><Lvl l={a.alert_level} /><span className="mono dim" style={{ fontSize: 10 }}>{LEVEL_WORDS[a.alert_level]}</span></span>
              <span className="mono dim" style={{ fontSize: 10 }} title="Warning pressure (0–1): AMBER from 0.35, RED from 0.65">pressure {f2(a.pressure)} · peak {f2(a.peak_pressure)}<Info k="pressure" /></span></div>
            <div className="mono" style={{ fontSize: 13, marginTop: 8, fontWeight: 600 }}>{a.asset_id}</div>
            <div className="dim" style={{ fontSize: 11 }}>{a.location}</div>
            <div className="row wrap" style={{ gap: 4, marginTop: 8 }}>{a.fingerprint.filter((f: any) => f.n_reports).map((f: any) => <ModeChip key={f.mode} m={f.mode} />)}</div>
            <div style={{ fontSize: 12, color: "var(--text-2)", marginTop: 8 }}>{a.n_structural} structural reports · {a.n_clusters} incident{a.n_clusters === 1 ? "" : "s"} · {a.scripts.length} writing system{a.scripts.length === 1 ? "" : "s"}{a.n_verbatim_duplicates ? ` · ${a.n_verbatim_duplicates} exact re-posts` : ""}</div>
            <div className="mono" style={{ fontSize: 10.5, color: "var(--text-3)" }}><Term k="coverage">Coverage</Term>: {a.coverage.coverage_state}{a.first_red ? ` · first RED ${fmtT(a.first_red)}` : ""}</div>
            {escOpen === a.asset_id ? (
              <form className="escform" onSubmit={(e) => { e.preventDefault(); escalate(a.asset_id); }}>
                <div style={{ fontSize: 12.5 }}>Escalating sends this asset to the <b>Public Works Department</b> (PWD) for inspection and records it permanently in the audit log.</div>
                <label className="mono up dim" style={{ fontSize: 10 }}>Note for the audit log (optional)</label>
                <input autoFocus value={escNote} onChange={(e) => setEscNote(e.target.value)} maxLength={500}
                  placeholder="e.g. forwarded to the Executive Engineer, PWD Morbi division" onKeyDown={(e) => e.key === "Escape" && setEscOpen(null)} />
                {escErr && <div className="mono" style={{ color: "var(--alert)", fontSize: 10.5 }}>{escErr}</div>}
                <div className="row" style={{ gap: 6 }}>
                  <button className={`btn hot ${escBusy ? "busy" : ""}`} type="submit" disabled={escBusy}>{escBusy ? "Sending" : "Confirm escalation"}</button>
                  <button className="btn" type="button" onClick={() => setEscOpen(null)}>Cancel</button>
                </div>
              </form>
            ) : null}
            <div className="row wrap" style={{ gap: 6, marginTop: 10 }}>
              {esc[a.asset_id] ? <span className="chip" style={{ color: "var(--ok)" }} title="Recorded in the Black Box audit log">✓ Escalated {esc[a.asset_id]} · logged</span> :
                <button className="btn hot" disabled={(a.alert_level === "GREEN" && !a.n_structural) || escOpen === a.asset_id}
                  title={(a.alert_level === "GREEN" && !a.n_structural) ? "Nothing to escalate: no structural warnings for this asset" : "Send this asset to the Public Works Department for inspection"}
                  onClick={() => { setEscOpen(a.asset_id); setEscNote(""); setEscErr(null); }}>Escalate to PWD</button>}
              <button className="btn" title="Open the printable checklist for site engineers" onClick={() => ctx.go("inspection", d.batch_id, a.asset_id)}>Inspection brief</button>
              <button className="btn" title="See how this asset’s reports connect into incidents (Incident Genealogy)" onClick={() => ctx.go("genealogy", d.batch_id, a.asset_id)}>Report network</button>
              <button className="btn" title="Rewind every decision made about this asset (Black Box)" onClick={() => ctx.go("blackbox", d.batch_id, a.asset_id)}>Audit log</button>
            </div>
          </div>
        ))}
      </div>
      <div className="console">
        <div className="tabs">
          {TABS.map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} aria-pressed={tab === k} title={TAB_TXT[k]} onClick={() => setTab(k)}>{l}<span>{lists[k].length}</span></button>)}
        </div>
        <SectionHint>{TAB_TXT[tab]}</SectionHint>
        <div style={{ maxHeight: 560, overflow: "auto" }}>
          <table className="t">
            <thead><tr><th>Asset alert<Info k="alert" /></th><th>Ticket</th><th>Received</th><th>Failure type<Info k="modes" /></th><th className="mono">Strength<Info k="margin" /></th><th>Incident<Info k="cluster" /></th><th>Report (original text)</th><th>Script<Info k="script" /></th></tr></thead>
            <tbody>
              {list.map((r: any, i: number) => (
                <tr key={(r.token_id || "") + i} className="click" {...(r.classification ? clickable(() => setOpen(r), `Why was ${r.token_id} classified this way?`) : {})} title={r.classification ? "Click to see why this report was classified this way" : undefined}>
                  <td>{r.classification ? <Lvl l={r.asset_alert_level} /> : <span className="chip" style={{ color: "var(--alert)" }}>{r.pending_embed ? "waiting for AI" : ST_TXT[r.status]?.[0] || r.status}</span>}</td>
                  <td className="mono" style={{ fontSize: 11 }}>{r.token_id}{r.verbatim_duplicate_of && <div className="dim" style={{ fontSize: 10 }}>re-post of {r.verbatim_duplicate_of}</div>}</td>
                  <td className="mono" style={{ fontSize: 11, whiteSpace: "nowrap" }}>{fmtT(r.timestamp)}</td>
                  <td>{r.failure_mode ? <span title={MODE_SHORT[r.failure_mode]}><ModeChip m={r.failure_mode} /></span> : r.near_miss ? <span className="chip" style={{ color: "var(--signal)" }} title={`Almost matched ${MODE_SHORT[r.nearest_failure_mode]}`}>near {r.nearest_failure_mode}</span> : <span className="dim mono" style={{ fontSize: 11 }}>{r.classification ? "routine" : "—"}</span>}</td>
                  <td className="mono" style={{ color: r.failure_mode ? "var(--text)" : "var(--text-3)" }}>{r.margin_score != null ? f2(r.margin_score, 3) : "—"}</td>
                  <td className="mono" style={{ fontSize: 10.5 }}>{r.cluster_id ? r.cluster_id.replace(/^.*_CLUSTER_/, "#") : "—"}</td>
                  <td className="quote" style={{ fontSize: 13 }}>{r.raw_text}{r.issues?.length ? <div className="dim mono" style={{ fontSize: 10 }}>{r.issues.join(" · ")}</div> : null}</td>
                  <td>{r.script && <Script s={r.script} />}</td>
                </tr>
              ))}
              {!list.length && <tr><td colSpan={8} className="dim" style={{ padding: 24 }}>{EMPTY_LANE[tab]}</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {open && <Evidence r={open} d={d} onClose={() => setOpen(null)} />}
      <div className="paper">
        <NextStep items={[
          { label: "Investigate the top asset", why: "What kind of failure is building up, and how fast.", onClick: () => ctx.go("fingerprint", d.batch_id, d.assets[0]?.asset_id) },
          { label: "Review near-misses", why: "Borderline reports that almost triggered an alert.", onClick: () => ctx.go("nearmiss", d.batch_id) },
          { label: "Back to Command Centre", why: "See every asset on the map.", onClick: () => ctx.go("command", d.batch_id) },
        ]} />
      </div>
    </div>
  );
}

export function Evidence({ r, d, onClose }: { r: any; d: any; onClose: () => void }) {
  const mates = r.cluster_id ? d.rows.filter((x: any) => x.cluster_id === r.cluster_id && x.token_id !== r.token_id) : [];
  const lam = d.params.lam, tau = d.params.tau;
  const max = Math.max(...Object.values(r.fail_cos as Record<string, number>), r.n0_cos);
  return (
    <Drawer onClose={onClose} title={<div><div className="mono up dim" style={{ fontSize: 10 }}>Why this report was classified · {r.token_id}</div><div className="row center" style={{ gap: 8, marginTop: 4 }}><Lvl l={r.asset_alert_level} /><ModeChip m={r.failure_mode || r.nearest_failure_mode} full /></div></div>}>
      <div className="quote" style={{ fontSize: 18, lineHeight: 1.45 }}>“{r.raw_text}”</div>
      <div className="mono dim" style={{ fontSize: 11, margin: "8px 0 16px" }}>{fmtT(r.timestamp)} IST · {r.asset_id} · {r.ward_or_location} · filed as {r.declared_department} · script {r.script}</div>
      <div className="mono up dim" style={{ fontSize: 10, marginBottom: 6 }}>In plain words</div>
      <p className="plain-lead" style={{ margin: "0 0 10px" }}>
        {r.classification === "Structural Risk"
          ? <>This report sounds much more like <b>{MODE_SHORT[r.failure_mode]}</b> than an ordinary complaint, so it was flagged as a <b>structural warning</b>.</>
          : r.near_miss
            ? <>This report leans toward <b>{MODE_SHORT[r.nearest_failure_mode]}</b>, but not quite enough — it sits just below the alert line, so it went to <b>near-miss review</b>.</>
            : <>This report is closer to an <b>ordinary complaint</b> than to any structural problem, so it stays in the routine queue.</>}
        {mates.length > 0 && <> {mates.length} other report{mates.length === 1 ? "" : "s"} describe the same incident.</>}
        {" "}When it arrived, the asset was <b>{r.asset_alert_level}</b> ({LEVEL_WORDS[r.asset_alert_level]}).
      </p>
      <div className="mono up dim" style={{ fontSize: 10, margin: "14px 0 8px" }}>How well it matches each failure type<Info text="Longer bar = the report’s meaning is closer to that type. N0 = ordinary complaint." /></div>
      {[...MODES, "N0"].map((m) => {
        const v = m === "N0" ? r.n0_cos : r.fail_cos[m];
        return (
          <div key={m} style={{ display: "grid", gridTemplateColumns: "44px 1fr 56px", gap: 8, alignItems: "center", marginBottom: 4 }}>
            <span className="mono" style={{ color: MODE_HEX[m], fontSize: 11 }} title={m === "N0" ? "Ordinary complaint" : MODE_SHORT[m]}>{m}</span>
            <div style={{ height: 6, background: "var(--graphite-3)" }}><div style={{ height: "100%", width: `${Math.max(0, v / max) * 100}%`, background: MODE_HEX[m] }} /></div>
            <span className="mono tnum" style={{ fontSize: 11, textAlign: "right" }}>{v.toFixed(3)}</span>
          </div>
        );
      })}
      <TechDetails label="The arithmetic behind this decision">
      <div className="mono up dim" style={{ fontSize: 10, margin: "8px 0 8px" }}>Bars above = <Term k="cosine">cosine similarity</Term> to each <Term k="anchor">engineering anchor</Term> (Param 2, lens space). Then the <Term k="margin">contrastive margin</Term>:</div>
      <div className="mono" style={{ fontSize: 12.5, background: "var(--void)", padding: 12, lineHeight: 1.7 }}>
        M = phrase match − λ·routine{r.knn_vote != null ? " + α·vote" : ""}<br />
        &nbsp;&nbsp;= {(r.max_fail_cos ?? r.fail_cos[r.nearest_failure_mode]).toFixed(3)} − {lam}×{r.n0_cos.toFixed(3)}{r.knn_vote != null ? ` + ${r.alpha}×${r.knn_vote.toFixed(3)}` : ""} = <b style={{ color: "var(--alert)" }}>{r.margin_score.toFixed(3)}</b><br />
        decision: M {r.margin_score > tau ? ">" : "≤"} τ {tau} → <b>{r.classification}</b>
      </div>
      {r.near_miss_explain && (
        <div className="caveat" style={{ marginTop: 10 }}><b>Why it wasn’t flagged:</b> {r.near_miss_explain.why_not}<br />{r.near_miss_explain.would_change.map((s: string, i: number) => <div key={i}>→ {s}</div>)}</div>
      )}
      <div className="mono up dim" style={{ fontSize: 10, margin: "16px 0 8px" }}>Asset state when this report arrived (causal — only earlier reports counted)</div>
      <div className="mono" style={{ fontSize: 12, lineHeight: 1.7 }}>
        Collapse Pressure {f2(r.structural_stress_s_t, 3)} · own stress {f2(r.report_stress, 3)} · velocity {f2(r.drift_velocity, 4)}/h<br />
        active modes in 24 h: {(r.active_failure_modes || []).join(", ") || "—"} · incident at arrival: {r.cluster_at_arrival || "—"}
      </div>
      </TechDetails>
      {mates.length > 0 && <>
        <div className="mono up dim" style={{ fontSize: 10, margin: "16px 0 8px" }}>Other people describing the same incident ({mates.length})</div>
        {mates.map((m: any) => (
          <div key={m.token_id} style={{ padding: "8px 0", borderBottom: "1px solid var(--line)" }}>
            <div className="quote" style={{ fontSize: 13.5 }}>{m.raw_text}</div>
            <div className="tok">{m.token_id} · {fmtT(m.timestamp)} · {m.script} · M {f2(m.margin_score, 3)}</div>
          </div>
        ))}
      </>}
      <div className="caveat" style={{ marginTop: 18 }}>Every number here is plain arithmetic on the AI’s reading of this one sentence. No text on this panel was written by AI.</div>
    </Drawer>
  );
}
