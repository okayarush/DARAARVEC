import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT } from "../api";
import { ErrorBox, Loading, Lvl, PageHead, Prov, useAsync } from "../components/ui";
import { Empty, Info, NextStep, Term } from "../components/help";
import { toast } from "../components/toast";
import { LEVEL_WORDS } from "../nav";

export default function Inspection({ ctx }: { ctx: Ctx }) {
  const a = useAsync(() => (ctx.aid ? api.asset(ctx.bid, ctx.aid) : Promise.resolve(null)), [ctx.bid, ctx.aid]);
  if (a.loading && !a.data) return <div className="page"><Loading what="Assembling brief" /></div>;
  if (a.error) return <div className="page"><ErrorBox error={a.error} onRetry={a.reload} /></div>;
  if (!a.data) return (
    <div className="page">
      <PageHead route="inspection" title={<>From citizen words to an <em>inspection</em> order</>} what="A printable checklist for site engineers, built from the citizen reports about one asset." />
      <Empty paper title="No asset selected" body="Choose an asset from the ‘Asset’ menu in the top bar, or pick one in the Command Centre."
        action={<button className="btn solid" onClick={() => ctx.go("command")}>Pick an asset →</button>} />
    </div>
  );
  const d = a.data, b = d.brief, as = d.asset;
  const print = () => { toast("Opening print dialog…", "Choose ‘Save as PDF’ to keep a copy.", "info"); setTimeout(() => window.print(), 300); };
  return (
    <div className="page">
      <PageHead route="inspection"
        title={<>From citizen words to an <em>inspection</em> order</>}
        what={<>A ready-to-print checklist for the engineers who will visit <b>{as.asset_id}</b>. It lists what to check, in priority order, and links every item to the citizen reports that triggered it.</>}
        sub="Checklist text comes from fixed engineering templates — nothing is written by AI. The most-evidenced failure type comes first."
        right={<><button className="btn solid noprint" onClick={print} title="Print this brief or save it as a PDF">Print / save PDF</button><Prov k={d.synthetic ? "SYNTHETIC" : "UPLOADED"} /></>} />
      <article className="brief">
        <header className="brief-head">
          <div>
            <div className="mono up" style={{ fontSize: 10, color: "var(--paper-mute)" }}>Inspection brief · generated {fmtT(new Date().toISOString())} IST · source {d.source}</div>
            <div className="display" style={{ fontSize: 56, marginTop: 6 }}>{as.asset_id.replace(/_/g, " ")}</div>
            <div style={{ color: "var(--paper-mute)" }}>{as.location} · {as.n_reports} reports · {as.n_structural} structural · {as.n_clusters} incidents · {as.scripts.length} scripts</div>
          </div>
          <div style={{ textAlign: "right" }}>
            <Lvl l={as.alert_level} />
            <div className="mono" style={{ fontSize: 11, marginTop: 4 }}>{LEVEL_WORDS[as.alert_level]}</div>
            <div className="mono" style={{ fontSize: 11, marginTop: 8 }}><Term k="pressure">Warning pressure</Term> {f2(as.pressure)} of 1 (peak {f2(as.peak_pressure)})</div>
            <div className="mono" style={{ fontSize: 11 }}>first AMBER {fmtT(as.first_amber)} · first RED {fmtT(as.first_red)}</div>
            <div className="mono" style={{ fontSize: 11 }}><Term k="coverage">Coverage</Term>: {as.coverage.coverage_state}</div>
          </div>
        </header>
        <div className="brief-disc">{b.disclaimer}</div>
        {b.sections.map((s: any) => (
          <section key={s.mode} className="brief-sec" style={{ ["--mc" as any]: MODE_HEX[s.mode] }}>
            <div className="brief-pri"><span className="mono up" style={{ fontSize: 9 }}>Priority</span><span className="display">{s.priority}</span><span className="mono">{s.mode}</span><span className="mono" style={{ fontSize: 9.5, color: "var(--paper-mute)" }}>{MODE_SHORT[s.mode]}</span></div>
            <div>
              <h3 className="display">{s.title}</h3>
              <div className="mono basis"><b>Why this check:</b> {s.basis}</div>
              <div className="mono noprint" style={{ fontSize: 10, color: "var(--paper-mute)", textAlign: "right" }}>☐ = tick on paper during the site visit</div>
              <ol className="items">
                {s.items.map((it: any) => (
                  <li key={it.id}>
                    <span className="mono iid">{it.id}</span>
                    <div><b>{it.action}</b><div className="why">{it.why}</div>
                      <div className="mono ev">based on reports: {it.evidence_tokens.join(", ")}</div></div>
                    <span className="box" aria-hidden title="Tick on paper during the site visit" />
                  </li>
                ))}
              </ol>
              <details className="evid">
                <summary className="mono up">Show the {s.evidence.length} citizen reports behind this (original language)</summary>
                <div className="evrow" style={{ borderBottom: "1px solid var(--line-paper)" }}><span className="mono">Ticket</span><span className="mono">Filed</span><span className="mono">Report</span><span className="mono">Strength<Info k="margin" /></span></div>
                {s.evidence.map((e: any) => (
                  <div key={e.token_id} className="evrow">
                    <span className="mono">{e.token_id}</span><span className="mono">{fmtT(e.timestamp)}</span>
                    <span className="indic">{e.text}</span><span className="mono">{e.margin}</span>
                  </div>
                ))}
              </details>
            </div>
          </section>
        ))}
        {!b.sections.length && <div className="brief-disc">No structural failure type is active for this asset, so no checklist is issued. Remember: <b>few reports does not mean safe</b> — it may mean nobody is reporting ({as.coverage.coverage_state}).</div>}
        <footer className="mono brief-foot">Checklists: {b.source} · {b.generation} · Param 2 Embedding is the sole AI model · signature of inspecting engineer: ____________________</footer>
      </article>
      <div className="noprint">
        <NextStep items={[
          { label: "Escalate to PWD", why: "Send this asset to the Public Works Department from the Batch Triage asset cards.", onClick: () => ctx.go("triage") },
          { label: "Check the audit trail", why: "Rewind exactly when and why the system raised its alert.", onClick: () => ctx.go("blackbox") },
        ]} />
      </div>
      <style>{`
        .brief{background:#f4efe8;border:1px solid var(--line-paper);padding:28px 32px;max-width:1100px;box-shadow:0 30px 60px -40px rgba(0,0,0,.4)}
        .brief-head{display:flex;justify-content:space-between;gap:20px;border-bottom:3px solid var(--paper-ink);padding-bottom:16px}
        .brief-disc{margin:14px 0;padding:10px 14px;border:1px dashed var(--paper-ink);font:12px/1.5 var(--mono)}
        .brief-sec{display:grid;grid-template-columns:90px 1fr;gap:18px;padding:20px 0;border-bottom:1px solid var(--line-paper)}
        .brief-pri{border-left:6px solid var(--mc);padding-left:10px;display:flex;flex-direction:column}
        .brief-pri .display{font-size:44px;line-height:.9}
        .brief-pri .term{font:inherit}
        .brief-sec h3{margin:0;font-size:30px;font-weight:400}
        .basis{font-size:11.5px;color:var(--paper-mute);margin:6px 0 12px}
        .items{list-style:none;padding:0;margin:0;counter-reset:i}
        .items li{display:grid;grid-template-columns:46px 1fr 22px;gap:10px;padding:10px 0;border-top:1px solid var(--line-paper)}
        .items .iid{font-size:11px;color:var(--paper-mute);padding-top:2px}
        .items .why{color:var(--paper-mute);font-size:13px;margin-top:2px}
        .items .ev{font-size:10.5px;color:var(--paper-mute);margin-top:4px}
        .items .box{width:16px;height:16px;border:1.5px solid var(--paper-ink);margin-top:2px}
        .evid{margin-top:10px}.evid summary{font-size:10.5px;cursor:pointer;color:var(--paper-mute)}
        .evrow{display:grid;grid-template-columns:120px 100px 1fr 60px;gap:10px;font-size:12.5px;padding:6px 0;border-bottom:1px dotted var(--line-paper)}
        .evrow .mono{font-size:10.5px;color:var(--paper-mute)}
        .brief-foot{font-size:10.5px;color:var(--paper-mute);margin-top:18px}
        @media print{.brief{box-shadow:none;border:0;padding:0;max-width:none}.evid{display:block}.evid[open] summary~*, .evid summary~*{display:grid}}
      `}</style>
    </div>
  );
}

