import { KeyboardEvent, ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { GLOSSARY, Gloss } from "./glossary";

/* ------------------------------------------------------------------ popover (shared by Term and Info) */
let closeOthers: (() => void) | null = null;

function usePop() {
  const [open, setOpen] = useState<false | "hover" | "pin">(false);
  const ref = useRef<HTMLButtonElement>(null);
  const timer = useRef<number>(0);
  useEffect(() => {
    if (open !== "pin") return;
    const off = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node) && !(e.target as HTMLElement).closest?.(".pop")) setOpen(false); };
    const k = (e: globalThis.KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", off); document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", off); document.removeEventListener("keydown", k); };
  }, [open]);
  const show = (mode: "hover" | "pin") => {
    clearTimeout(timer.current);
    setOpen((o) => (o === "pin" ? o : mode));
  };
  const props = {
    ref,
    onMouseEnter: () => { timer.current = window.setTimeout(() => show("hover"), 120); },
    onMouseLeave: () => { clearTimeout(timer.current); setOpen((o) => (o === "hover" ? false : o)); },
    onFocus: () => show("hover"),
    onBlur: () => setOpen((o) => (o === "hover" ? false : o)),
    onClick: (e: React.MouseEvent) => {
      e.stopPropagation(); e.preventDefault();
      if (open === "pin") { setOpen(false); return; }
      if (closeOthers) closeOthers();
      closeOthers = () => setOpen(false);
      setOpen("pin");
    },
  };
  return { open, setOpen, props, ref };
}

function Pop({ anchor, id, g, text, pinned }: { anchor: HTMLElement | null; id: string; g?: Gloss; text?: ReactNode; pinned: boolean }) {
  const [pos, setPos] = useState<{ left: number; top: number; up: boolean } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!anchor) return;
    const r = anchor.getBoundingClientRect();
    const h = box.current?.offsetHeight || 140, w = 340;
    const up = r.bottom + h + 12 > window.innerHeight && r.top > h + 12;
    setPos({ left: Math.max(8, Math.min(r.left - 12, window.innerWidth - w - 8)), top: up ? r.top - h - 8 : r.bottom + 8, up });
  }, [anchor, g, text]);
  return createPortal(
    <div ref={box} id={id} role="tooltip" className={`pop ${pinned ? "pinned" : ""}`} style={pos ? { left: pos.left, top: pos.top } : { visibility: "hidden", left: 0, top: 0 }}>
      {g ? (
        <>
          <div className="pop-t">{g.term}</div>
          <div className="pop-p">{g.plain}</div>
          {g.why && <div className="pop-why"><b>Why it matters</b> {g.why}</div>}
          {g.example && <div className="pop-ex"><b>Example</b> {g.example}</div>}
          {g.tech && <div className="pop-tech"><b>Technical</b> {g.tech}</div>}
        </>
      ) : <div className="pop-p">{text}</div>}
      {!pinned && <div className="pop-hint">Click to pin</div>}
    </div>,
    document.body,
  );
}

/** Inline glossary term: dotted underline + ⓘ. Hover/focus shows meaning; click pins it. */
export function Term({ k, children }: { k: string; children?: ReactNode }) {
  const g = GLOSSARY[k];
  const id = useId();
  const { open, props, ref } = usePop();
  if (!g) return <>{children}</>;
  return (
    <>
      <button type="button" className="term" aria-describedby={open ? id : undefined} aria-label={`${typeof children === "string" ? children : g.term} — what does this mean?`} {...props}>
        {children ?? g.term}<span className="term-i" aria-hidden>i</span>
      </button>
      {open && <Pop anchor={ref.current} id={id} g={g} pinned={open === "pin"} />}
    </>
  );
}

/** Icon-only ⓘ for tight places (KPI labels, table headers, console headers). */
export function Info({ k, text, label }: { k?: string; text?: ReactNode; label?: string }) {
  const g = k ? GLOSSARY[k] : undefined;
  const id = useId();
  const { open, props, ref } = usePop();
  return (
    <>
      <button type="button" className="info" aria-label={label || (g ? `What is “${g.term}”?` : "More information")} aria-describedby={open ? id : undefined} {...props}>i</button>
      {open && <Pop anchor={ref.current} id={id} g={g} text={text} pinned={open === "pin"} />}
    </>
  );
}

/** One plain sentence under a section heading. */
export const SectionHint = ({ children, paper }: { children: ReactNode; paper?: boolean }) => (
  <div className={`shint ${paper ? "paper" : ""}`}>{children}</div>
);

/** “How does this work?” expandable explainer: numbered plain steps, optional technical drawer. */
export function HowItWorks({ steps, tech, title = "How does this work?", paper }: { steps: ReactNode[]; tech?: ReactNode; title?: string; paper?: boolean }) {
  return (
    <details className={`how ${paper ? "paper" : ""}`}>
      <summary><span className="how-q">?</span>{title}<span className="how-chev" aria-hidden>+</span></summary>
      <ol className="how-steps">
        {steps.map((s, i) => <li key={i}><b>{String(i + 1).padStart(2, "0")}</b><span>{s}</span></li>)}
      </ol>
      {tech && <TechDetails>{tech}</TechDetails>}
    </details>
  );
}

/** Collapsed-by-default technical depth: formulas, thresholds, cosines, diagnostics. */
export function TechDetails({ children, label = "Technical details", open, paper }: { children: ReactNode; label?: string; open?: boolean; paper?: boolean }) {
  return (
    <details className={`tech ${paper ? "paper" : ""}`} open={open}>
      <summary><span className="tech-tag">{"</>"}</span>{label}<span className="tech-hint">for engineers</span></summary>
      <div className="tech-bd">{children}</div>
    </details>
  );
}

/** Empty state: why it’s empty + what to do next. */
export function Empty({ title, body, action, paper }: { title: ReactNode; body?: ReactNode; action?: ReactNode; paper?: boolean }) {
  return (
    <div className={`empty ${paper ? "paper" : ""}`}>
      <div className="empty-mark" aria-hidden>∅</div>
      <div className="empty-t">{title}</div>
      {body && <div className="empty-b">{body}</div>}
      {action && <div className="empty-a">{action}</div>}
    </div>
  );
}

/** Closing “what next” strip that links the workflow forward. */
export function NextStep({ items }: { items: { label: ReactNode; why: ReactNode; onClick: () => void }[] }) {
  return (
    <nav className="next" aria-label="Suggested next steps">
      <div className="next-k">What next?</div>
      <div className="next-items">
        {items.map((it, i) => (
          <button key={i} type="button" className="next-it" onClick={it.onClick}>
            <span className="next-l">{it.label} <span className="arr">→</span></span>
            <span className="next-w">{it.why}</span>
          </button>
        ))}
      </div>
    </nav>
  );
}

/** Keyboard + screen-reader affordance for clickable non-button elements (rows, SVG marks). */
export function clickable(onActivate: () => void, label?: string) {
  return {
    role: "button" as const,
    tabIndex: 0,
    "aria-label": label,
    onClick: onActivate,
    onKeyDown: (e: KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onActivate(); } },
  };
}

/** A visible keycap, e.g. <Kbd>⌘</Kbd><Kbd>Enter</Kbd>. */
export const Kbd = ({ children }: { children: ReactNode }) => <kbd className="kbd">{children}</kbd>;
