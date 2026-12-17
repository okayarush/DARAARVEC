// Thin API client. Every call goes to the FastAPI sidecar; nothing is mocked in the UI.
export type Level = "GREEN" | "AMBER" | "RED";
export const MODES = ["F1", "F2", "F3", "F4", "F5"] as const;
export const MODE_COLOR: Record<string, string> = {
  F1: "var(--f1)", F2: "var(--f2)", F3: "var(--f3)", F4: "var(--f4)", F5: "var(--f5)", N0: "var(--n0)",
};
export const MODE_HEX: Record<string, string> = {
  F1: "#ff4b00", F2: "#e6d14a", F3: "#e08a5a", F4: "#d24d6a", F5: "#8fa7c4", N0: "#787878",
};
export const MODE_SHORT: Record<string, string> = {
  F1: "Cable Corrosion", F2: "Joint Fatigue", F3: "Dead Load", F4: "Overloading", F5: "Foundation Scour", N0: "Routine",
};

type Listener = () => void;
const listeners = new Set<Listener>();
export function onCall(l: Listener) { listeners.add(l); return () => { listeners.delete(l); }; }
function notify() { listeners.forEach((l) => l()); }

async function req<T = any>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try { const j = await r.json(); if (j?.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* not json */ }
    throw new Error(msg);
  }
  return r.json();
}
const post = (path: string, body?: any) =>
  req(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });

export const api = {
  meta: () => req("/api/meta"),
  calls: () => req("/api/calls"),
  presets: () => req("/api/presets"),
  score: async (text: string) => { const r = await post("/api/score", { text }); notify(); return r; },
  replay: () => req("/api/replay"),
  whatif: (p: { tau?: number; lambda?: number; cluster_threshold?: number }) => post("/api/replay/whatif", p),
  sample: () => post("/api/triage/sample"),
  upload: async (f: File) => {
    const fd = new FormData(); fd.append("file", f);
    return req("/api/triage/upload", { method: "POST", body: fd });
  },
  process: async (sid: string) => { const r = await post(`/api/triage/${sid}/process`); notify(); return r; },
  batch: (bid: string) => req(`/api/triage/${bid}`),
  escalate: (bid: string, body: any) => post(`/api/triage/${bid}/escalate`, body),
  asset: (bid: string, aid: string) => req(`/api/asset/${bid}/${encodeURIComponent(aid)}`),
  blackbox: (bid: string, aid: string, at?: string) =>
    req(`/api/blackbox/${bid}/${encodeURIComponent(aid)}${at ? `?at=${encodeURIComponent(at)}` : ""}`),
  evaluation: () => req("/api/eval"),
};

export const fmtT = (iso?: string | null, withDay = true) => {
  if (!iso) return "—";
  const d = new Date(iso);
  const ist = new Date(d.getTime() + (330 + d.getTimezoneOffset()) * 60000);
  const mon = ist.toLocaleString("en-GB", { month: "short" });
  const hh = String(ist.getHours()).padStart(2, "0"), mm = String(ist.getMinutes()).padStart(2, "0");
  return withDay ? `${String(ist.getDate()).padStart(2, "0")} ${mon} ${hh}:${mm}` : `${hh}:${mm}`;
};
export const pct = (x?: number | null, d = 0) => (x == null ? "—" : `${(x * 100).toFixed(d)}%`);
export const f2 = (x?: number | null, d = 2) => (x == null || Number.isNaN(x) ? "—" : x.toFixed(d));
export const scriptShort = (s: string) =>
  ({ "Latin/English": "EN", "Latin/Hinglish": "HI-LATN", Devanagari: "DEVA", Gujarati: "GUJR", Bengali: "BENG",
     Gurmukhi: "GURU", Tamil: "TAML", Telugu: "TELU", Kannada: "KNDA", Malayalam: "MLYM", Arabic: "ARAB", Oriya: "ORYA" } as any)[s] ||
  s.replace("Latin/", "").slice(0, 6).toUpperCase();
export const reduced = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
