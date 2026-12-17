import { useEffect, useMemo, useState } from "react";
import type { Ctx } from "../App";
import { api, f2, fmtT, MODE_HEX, MODE_SHORT, MODES } from "../api";
import { ErrorBox, Loading, ModeChip, PageHead, Prov, useAsync } from "../components/ui";
import { Empty, Info, NextStep, SectionHint, TechDetails, Term } from "../components/help";
import { toast } from "../components/toast";
import { LEVEL_WORDS } from "../nav";

const LV_COL: Record<string, string> = { RED: "#ff4b00", AMBER: "#e6d14a", GREEN: "#86a47e" };
const KIND_TXT: Record<string, [string, string]> = {
  BATCH: ["Batch loaded", "A batch of reports was uploaded or loaded."],
  INGEST: ["Report received", "A report arrived and passed the checks."],
  EMBED: ["Read by AI", "Param 2 turned the report’s meaning into numbers."],
  SCORE: ["Scored", "The report was compared with each failure type."],
  DECISION: ["Report classified", "A report was read and classified (structural, near-miss or routine)."],
  STATE: ["Risk updated", "The asset’s warning pressure was recalculated."],
  CLUSTER: ["Joined incident", "A report was grouped with others describing the same problem."],
  ALERT_TRANSITION: ["Alert changed", "The asset’s alert level changed colour."],
  OFFICER_ACTION: ["Officer action", "A person did something, e.g. escalated to PWD."],
};

export default function BlackBox({ ctx }: { ctx: Ctx }) {
  const full = useAsync(() => (ctx.aid ? api.blackbox(ctx.bid, ctx.aid) : Promise.resolve(null)), [ctx.bid, ctx.aid]);
  if (full.loading && !full.data) return <div className="page"><Loading what="Reading the audit log" /></div>;
  if (full.error) return <div className="page"><ErrorBox error={full.error} onRetry={full.reload} /></div>;
  if (!full.data || !full.data.tape?.length) return (
    <div className="page">
      <PageHead route="blackbox" title={<>Rewind <em>any</em> decision</>} what="An audit log of every decision the system made about one asset — rewind to any moment." />
      <Empty paper title={full.data ? "Nothing recorded for this asset yet" : "No asset selected"}
        body={full.data ? "The log fills up as reports about this asset are analysed. Try an asset with reports, or analyse a batch in Batch Triage." : "Choose an asset from the ‘Asset’ menu in the top bar, or pick one in the Command Centre."}
        action={<button className="btn solid" onClick={() => ctx.go("command")}>Pick an asset →</button>} />
    </div>
  );
  return <BBView full={full.data} ctx={ctx} />;
}

function BBView({ full, ctx }: { full: any; ctx: Ctx }) {
  const tape: any[] = full.tape;
  const times = useMemo(() => [...new Set(tape.filter((e) => e.t).map((e) => e.t))].sort((a, b) => +new Date(a) - +new Date(b)), [tape]);
  const transitions = tape.filter((e) => e.kind === "ALERT_TRANSITION");
  const [k, setK] = useState(times.length - 1);
  const at = times[Math.max(0, k)];
  const [rec, setRec] = useState<any>(full.reconstruction);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!at) return;
    let live = true;
    setLoading(true);
    const id = setTimeout(() => api.blackbox(ctx.bid, ctx.aid, at)
      .then((r) => { if (live) { setRec(r.reconstruction); setErr(null); } }, (e) => live && setErr(String(e.message || e)))
      .finally(() => live && setLoading(false)), 90);
    return () => { live = false; clearTimeout(id); };
  }, [at, retry]);
  const t0 = +new Date(times[0]), t1 = +new Date(times[times.length - 1]);
  const X = (t: string) => 2 + ((+new Date(t) - t0) / Math.max(1, t1 - t0)) * 96;
  const states = tape.filter((e) => e.kind === "STATE");
  const st = rec?.state;
  const lastTr = rec?.transitions?.[rec.transitions.length - 1];
  const reportsById = useMemo(() => Object.fromEntries((rec?.reports || []).map((r: any) => [r.token_id, r])), [rec]);
  const evs = tape.filter((e) => e.t && +new Date(e.t) <= +new Date(at)).slice(-60).reverse();

  return (
    <div className="page">
      <PageHead route="blackbox"
        title={<>Rewind <em>any</em> decision</>}
        what={<>Like an aircraft’s flight recorder: every decision DaraarVec made about <b>{ctx.aid}</b> is written to a log that can’t be edited. Drag the timeline to see <b>exactly what the system knew at that moment</b> — and why it chose the alert level it did.</>}
        right={<><a className="btn" title="Download the full, unedited event log (one JSON record per line) for independent audit" onClick={() => toast("Download started", "Full event log (.jsonl)", "info")}
          href={`/api/blackbox/${ctx.bid}/${encodeURIComponent(ctx.aid)}/events.jsonl`}>Download full log ↓</a><Prov k="RETROSPECTIVE_EXPERIMENT" /></>}
        how={{ steps: [
          <>Every step is logged as it happens: a report arriving, being classified, joining an incident, the risk changing, an officer acting.</>,
          <>The log is <b>append-only</b>: entries are only ever added, never changed or deleted.</>,
          <>When you drag the timeline, the system’s state is rebuilt from the log alone — nothing it learned later can leak in.</>,
          <>“Why this level?” shows which reports contributed most to the alert, so any decision can be explained and challenged.</>,
        ] }} />

      <div className="console void" style={{ padding: 0 }}>
        <div className="hd"><b>Timeline</b> · {ctx.aid} · {tape.length} logged events</div>
        <SectionHint>The white line is the warning pressure. Ticks along the bottom are reports (taller and coloured = structural). Dashed verticals are alert changes. <b>Drag the slider</b> or click a jump button.</SectionHint>
        <div className="bb-trans">
          <span className="mono up dim" style={{ fontSize: 10, alignSelf: "center" }}>Jump to an alert change:</span>
          {transitions.map((t, i) => (
            <button key={i} className="btn" style={{ padding: "4px 8px", borderColor: LV_COL[t.to_level], color: LV_COL[t.to_level] }}
              title={`Jump to the moment the asset turned ${t.to_level} (${LEVEL_WORDS[t.to_level]})`} onClick={() => setK(times.indexOf(t.t))}>became {t.to_level} · {fmtT(t.t)}</button>
          ))}
        </div>
        <div style={{ position: "relative", height: 170, margin: "8px 14px 0" }}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
            {[0.35, 0.65].map((v) => <line key={v} x1={0} x2={100} y1={92 - v * 70} y2={92 - v * 70} stroke={v > 0.5 ? "#ff4b00" : "#e6d14a"} strokeOpacity={0.35} strokeDasharray="0.6 0.8" strokeWidth={0.25} vectorEffect="non-scaling-stroke" />)}
            <polyline fill="none" stroke="#ede7df" strokeOpacity={0.7} strokeWidth={1.2} vectorEffect="non-scaling-stroke"
              points={states.map((s) => `${X(s.t)},${92 - s.pressure * 70}`).join(" ")} />
            <polygon fill="rgba(255,75,0,.10)" points={`${X(states[0]?.t || times[0])},92 ${states.filter((s) => +new Date(s.t) <= +new Date(at)).map((s) => `${X(s.t)},${92 - s.pressure * 70}`).join(" ")} ${X(at)},92`} />
          </svg>
          {tape.filter((e) => e.kind === "DECISION").map((e, i) => (
            <div key={i} title={`${e.token_id} · ${e.classification}${e.failure_mode ? ` · ${MODE_SHORT[e.failure_mode]}` : ""}`} style={{
              position: "absolute", left: `${X(e.t)}%`, bottom: 0, width: 2, height: e.failure_mode ? 22 : e.near_miss ? 14 : 8,
              background: e.failure_mode ? MODE_HEX[e.failure_mode] : e.near_miss ? "#e6d14a" : "#4a4743", opacity: +new Date(e.t) <= +new Date(at) ? 1 : 0.25 }} />
          ))}
          {transitions.map((e, i) => (
            <div key={i} style={{ position: "absolute", left: `${X(e.t)}%`, top: 0, bottom: 0, borderLeft: `1px dashed ${LV_COL[e.to_level]}` }}>
              <span className="mono" style={{ position: "absolute", top: 0, left: 4, fontSize: 9.5, color: LV_COL[e.to_level], whiteSpace: "nowrap" }}>{e.to_level}</span>
            </div>
          ))}
          {tape.filter((e) => e.kind === "OFFICER_ACTION").map((e, i) => (
            <div key={i} title={`Officer action: ${e.action}`} style={{ position: "absolute", left: `calc(${X(e.t)}% - 5px)`, top: 30, width: 10, height: 10, background: "#ede7df", transform: "rotate(45deg)" }} />
          ))}
          <div style={{ position: "absolute", left: `${X(at)}%`, top: -4, bottom: -4, width: 2, background: "#ff4b00", boxShadow: "0 0 12px #ff4b00", transition: "left .25s var(--ease-out)" }} />
        </div>
        <div className="scrub">
          <button className="play" onClick={() => setK(Math.max(0, k - 1))} aria-label="Step back one event" title="Step back one event">◀</button>
          <input type="range" min={0} max={times.length - 1} value={k} onChange={(e) => setK(+e.target.value)} aria-label="Rewind: drag to any moment" title="Drag to any moment" />
          <div className="t">{fmtT(at)} IST {loading ? <span className="sig">rebuilding…</span> : ""}</div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.25fr) minmax(0, 1fr)", gap: 14, marginTop: 14 }}>
        <div className="console">
          <div className="hd"><b>What the system knew then</b><Info text="Rebuilt purely from the log entries up to this moment." /><span style={{ flex: 1 }} /><span>{rec?.n_reports} reports known · {rec?.n_events} events</span></div>
          {err && <div style={{ padding: 14 }}><ErrorBox error={err} hint="Couldn’t rebuild the state for this moment." onRetry={() => setRetry((r) => r + 1)} /></div>}
          {st ? (
            <div className="bd">
              <div className="row center" style={{ gap: 16 }}>
                <div className="display" style={{ fontSize: 60, color: LV_COL[st.asset_alert_level], lineHeight: .9 }}>{st.asset_alert_level}</div>
                <div style={{ fontSize: 13, lineHeight: 1.6 }}>
                  <div className="mono dim" style={{ fontSize: 10 }}>{LEVEL_WORDS[st.asset_alert_level]}</div>
                  <Term k="pressure">Warning pressure</Term> <b>{f2(st.pressure, 3)}</b> · {st.velocity > 0.0005 ? "rising" : st.velocity < -0.0005 ? "falling" : "steady"}<br />
                  {st.n_structural_in_window} structural report{st.n_structural_in_window === 1 ? "" : "s"} in the last 24 h · types: {st.active_modes.map((m: string) => MODE_SHORT[m] || m).join(", ") || "none"}
                </div>
              </div>
              <div className="row" style={{ gap: 8, marginTop: 14 }}>
                {MODES.map((m) => (
                  <div key={m} style={{ flex: 1 }}>
                    <div className="mono" style={{ fontSize: 10, color: MODE_HEX[m] }} title={MODE_SHORT[m]}>{m} {f2(st.mode_pressure[m])}</div>
                    <div style={{ height: 40, background: "var(--graphite-3)", position: "relative" }}><div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: `${st.mode_pressure[m] * 100}%`, background: MODE_HEX[m], transition: "height .4s var(--ease-expo)" }} /></div>
                  </div>
                ))}
              </div>
              <div className="mono up dim" style={{ fontSize: 10, margin: "18px 0 6px" }}>Why {st.asset_alert_level}?</div>
              <p className="plain-lead" style={{ margin: "0 0 8px", fontSize: 13.5 }}>
                The alert level comes from the combined weight of recent structural reports. Below are the reports that contributed most at this moment — a bigger share means more influence. Older reports and repeated retellings count for less.
              </p>
              {lastTr && (
                <div className="chain-step"><span className="mono" style={{ color: LV_COL[lastTr.to_level] }}>Last change: {lastTr.from_level} → {lastTr.to_level} · {fmtT(lastTr.t)}</span><div>{lastTr.reason}</div></div>
              )}
              <TechDetails label="The formula">
                <span className="f">PRESSURE = 1 − Π(1 − β·sⱼ·2^(−Δt/24h))^(1/√kⱼ)   β = 0.30 · echo discount 1/√k</span>
                velocity {f2(st.velocity, 4)}/h (effective {f2(st.velocity_effective, 4)}) · pressure {f2(st.pressure, 3)}
              </TechDetails>
              <div className="mono up dim" style={{ fontSize: 10, margin: "12px 0 4px" }}>Share of the warning, by report</div>
              {st.contributions.slice(0, 8).map((c: any) => {
                const r = reportsById[c.token_id];
                return (
                  <div key={c.token_id} style={{ display: "grid", gridTemplateColumns: "56px 1fr", gap: 10, padding: "7px 0", borderBottom: "1px solid var(--line)" }}>
                    <div><div className="mono" style={{ fontSize: 13, fontWeight: 700 }}>{(c.share * 100).toFixed(0)}%</div>
                      <div style={{ height: 3, background: MODE_HEX[c.mode] || "#888", width: `${c.share * 100}%`, minWidth: 2 }} /></div>
                    <div>
                      <div className="quote" style={{ fontSize: 13 }}>{r?.text || c.token_id}</div>
                      <div className="tok">{c.token_id} · <span title={MODE_SHORT[c.mode]}><ModeChip m={c.mode} /></span> · {c.cluster_id || "single report"}{c.echo_k > 1 ? ` (retold ×${c.echo_k} → counts less)` : ""} · {c.age_h} h old{r?.rule ? ` · ${r.rule}` : ""}</div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : !err && <div className="bd dim">Nothing had happened yet at this moment — drag the slider to the right.</div>}
        </div>
        <div className="console void">
          <div className="hd"><b>Event log</b> · newest first, up to {fmtT(at)}</div>
          <div className="legend" style={{ padding: "8px 12px", borderBottom: "1px solid var(--line)" }}>
            {Object.entries(KIND_TXT).map(([k, [l, t]]) => <span key={k} title={t}><b className="mono" style={{ fontSize: 9.5, color: k === "ALERT_TRANSITION" ? "var(--alert)" : "var(--text)" }}>{k}</b> = {l}</span>)}
          </div>
          <div style={{ maxHeight: 640, overflow: "auto", fontFamily: "var(--mono)", fontSize: 11 }}>
            {evs.map((e) => (
              <div key={e.seq} className="evline" style={{ borderLeft: `2px solid ${e.kind === "ALERT_TRANSITION" ? LV_COL[e.to_level] : e.kind === "OFFICER_ACTION" ? "#ede7df" : "transparent"}` }}>
                <span className="dim">#{e.seq}</span> <span style={{ color: "var(--text-2)" }}>{fmtT(e.t, false)}</span> <b style={{ color: e.kind === "ALERT_TRANSITION" ? LV_COL[e.to_level] : "var(--text)" }} title={KIND_TXT[e.kind]?.[1]}>{e.kind}</b>{" "}
                <span className="dim">{e.token_id || ""}</span>{" "}
                {e.kind === "DECISION" && <span>{e.classification}{e.failure_mode ? ` ${e.failure_mode}` : ""}{e.near_miss ? " · near-miss" : ""}</span>}
                {e.kind === "STATE" && <span>P {f2(e.pressure, 3)} · {e.asset_alert_level}</span>}
                {e.kind === "CLUSTER" && <span>{e.cluster_id}</span>}
                {e.kind === "ALERT_TRANSITION" && <span>{e.from_level}→{e.to_level} · {e.reason}</span>}
                {e.kind === "OFFICER_ACTION" && <span>{e.action}</span>}
              </div>
            ))}
            {!evs.length && <div className="bd dim" style={{ fontFamily: "var(--body)" }}>No events up to this moment. Drag the slider to the right.</div>}
          </div>
        </div>
      </div>
      <NextStep items={[
        { label: "Print the inspection brief", why: "The checklist engineers receive for this asset.", onClick: () => ctx.go("inspection") },
        { label: "Escalate or log an action", why: "Officer actions in Batch Triage are recorded here permanently.", onClick: () => ctx.go("triage") },
      ]} />
      <style>{`.chain-step{border-left:2px solid var(--alert);padding:6px 10px;margin:6px 0;background:rgba(255,75,0,.05);font-size:13px}
        .chain-step .mono{font-size:10.5px;display:block;margin-bottom:2px}
        .evline{padding:5px 12px;border-bottom:1px solid var(--line);animation:fade .3s}`}</style>
    </div>
  );
}
