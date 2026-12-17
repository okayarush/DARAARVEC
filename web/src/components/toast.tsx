import { ReactNode, useEffect, useState } from "react";

export type ToastKind = "ok" | "info" | "err";
type T = { id: number; kind: ToastKind; title: ReactNode; body?: ReactNode };
const subs = new Set<(t: T[]) => void>();
let items: T[] = [];
let seq = 0;
const emit = () => subs.forEach((f) => f(items));

/** Fire-and-forget feedback after an action. Usable from anywhere (no provider needed). */
export function toast(title: ReactNode, body?: ReactNode, kind: ToastKind = "ok") {
  const id = ++seq;
  items = [...items.slice(-3), { id, kind, title, body }];
  emit();
  setTimeout(() => { items = items.filter((t) => t.id !== id); emit(); }, kind === "err" ? 7000 : 4200);
}

export function Toaster() {
  const [list, setList] = useState<T[]>(items);
  useEffect(() => { subs.add(setList); return () => { subs.delete(setList); }; }, []);
  return (
    <div className="toasts" role="status" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          <span className="toast-ico" aria-hidden>{t.kind === "ok" ? "✓" : t.kind === "err" ? "!" : "i"}</span>
          <div>
            <div className="toast-t">{t.title}</div>
            {t.body && <div className="toast-b">{t.body}</div>}
          </div>
          <button className="toast-x" aria-label="Dismiss" onClick={() => { items = items.filter((x) => x.id !== t.id); emit(); }}>✕</button>
        </div>
      ))}
    </div>
  );
}
