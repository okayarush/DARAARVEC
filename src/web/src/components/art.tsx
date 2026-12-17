/* Monochrome, grain-textured SVG illustrations and line icons for the Command Centre (no photographs). */
import { useId } from "react";

function Grain({ id, amount = 0.55, freq = 0.9 }: { id: string; amount?: number; freq?: number }) {
  return (
    <filter id={id} x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency={freq} numOctaves={2} seed={7} result="n" />
      <feColorMatrix in="n" type="saturate" values="0" result="g" />
      <feComponentTransfer in="g" result="g2"><feFuncA type="linear" slope={amount} /></feComponentTransfer>
      <feBlend in="SourceGraphic" in2="g2" mode="multiply" result="b" />
      <feComposite in="b" in2="SourceGraphic" operator="in" />
    </filter>
  );
}

/** Perspective steel truss bridge, used in the header collage. */
export function HeroArt() {
  const u = useId().replace(/:/g, "");
  const W = 480, H = 172;
  // perspective: near end at the right, vanishing toward the left
  const N = 13, xs: number[] = [];
  for (let i = 0; i <= N; i++) xs.push(W + 10 - (W - 150) * (1 - Math.pow(0.86, i)) / (1 - Math.pow(0.86, N)));
  const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
  const t = (x: number) => (W + 10 - x) / (W - 140);
  const top = (x: number) => lerp(18, 96, t(x)), bot = (x: number) => lerp(70, 110, t(x)), deck = (x: number) => lerp(82, 113, t(x));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMaxYMid slice" className="hero-art" role="img" aria-label="Illustration: steel truss bridge">
      <defs>
        <Grain id={`g${u}`} amount={0.8} freq={1.1} />
        <linearGradient id={`sky${u}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#e6e2dd" /><stop offset="1" stopColor="#b9b4ae" /></linearGradient>
        <linearGradient id={`con${u}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#c9c4be" /><stop offset="1" stopColor="#9d9891" /></linearGradient>
        <clipPath id={`c${u}`}><polygon points={`118,${H} 205,0 ${W},0 ${W},${H}`} /></clipPath>
      </defs>
      {/* concrete slab, left */}
      <polygon points={`22,${H} 104,38 236,38 170,${H}`} fill={`url(#con${u})`} filter={`url(#g${u})`} />
      <g clipPath={`url(#c${u})`} filter={`url(#g${u})`}>
        <rect width={W} height={H} fill={`url(#sky${u})`} />
        {/* cranes */}
        <g stroke="#6d6964" strokeWidth={1} fill="none" opacity={0.7}>
          <path d="M228 112 V40 M218 44 H262 M228 40 L262 44 M240 112 V58 M236 60 H268" />
        </g>
        {/* water / ground */}
        <rect y={128} width={W} height={H - 128} fill="#8d8882" />
        <path d={`M0 132 H${W}`} stroke="#a7a29b" strokeWidth={2} />
        {/* piers */}
        {xs.filter((_, i) => i % 3 === 1).map((x, i) => {
          const w = lerp(16, 4, t(x));
          return <rect key={i} x={x - w / 2} y={bot(x)} width={w} height={H - bot(x)} fill="#4a4743" />;
        })}
        {/* deck slab */}
        <polygon points={`${W + 10},${deck(W + 10) - 4} ${xs[N]},${deck(xs[N]) - 1} ${xs[N]},${deck(xs[N]) + 2} ${W + 10},${deck(W + 10) + 12}`} fill="#2f2d2a" />
        {/* truss */}
        <g stroke="#2a2826" fill="none" strokeLinecap="square">
          <path d={`M${xs[0]} ${top(xs[0])} L${xs[N]} ${top(xs[N])}`} strokeWidth={4} />
          <path d={`M${xs[0]} ${bot(xs[0])} L${xs[N]} ${bot(xs[N])}`} strokeWidth={4} />
          {xs.map((x, i) => <path key={i} d={`M${x} ${top(x)} V${bot(x)}`} strokeWidth={lerp(3.2, 1, t(x))} />)}
          {xs.slice(0, -1).map((x, i) => {
            const x2 = xs[i + 1];
            return <path key={i} d={i % 2 ? `M${x} ${top(x)} L${x2} ${bot(x2)}` : `M${x} ${bot(x)} L${x2} ${top(x2)}`} strokeWidth={lerp(2.6, 0.8, t(x))} />;
          })}
        </g>
      </g>
      {/* orange bands, multiplied over the structure */}
      <g style={{ mixBlendMode: "multiply" }}>
        <polygon points={`282,${H} 372,0 438,0 348,${H}`} fill="#f35b1d" />
        <polygon points={`236,${H} 326,0 336,0 246,${H}`} fill="#f35b1d" opacity={0.85} />
      </g>
    </svg>
  );
}

/** The Jhulto Pul as a symbol: arched towers, sagging main cables, hangers, timber deck. */
export function SuspensionArt({ dark = false, className }: { dark?: boolean; className?: string }) {
  const u = useId().replace(/:/g, "");
  const W = 360, H = 230;
  const ink = dark ? "#d9d4cd" : "#2c2a27", mid = dark ? "#8e8983" : "#6d6964";
  // near tower (right) and far tower (left)
  const T1 = { x: 300, top: 40, base: 150, w: 26 }, T2 = { x: 118, top: 92, base: 140, w: 11 };
  const cable = (dy: number) => `M${T2.x} ${T2.top + 6 + dy} Q ${(T1.x + T2.x) / 2} ${150 + dy} ${T1.x} ${T1.top + 10 + dy}`;
  const q = (tt: number, dy: number) => { // point on the quadratic cable
    const p0 = [T2.x, T2.top + 6 + dy], p1 = [(T1.x + T2.x) / 2, 150 + dy], p2 = [T1.x, T1.top + 10 + dy];
    return [0, 1].map((k) => (1 - tt) ** 2 * p0[k] + 2 * (1 - tt) * tt * p1[k] + tt * tt * p2[k]);
  };
  const deckY = (x: number) => 140 + (x - T2.x) / (T1.x - T2.x) * 12;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={className} role="img" aria-label="Illustration: suspension footbridge">
      <defs><Grain id={`g${u}`} amount={dark ? 0.5 : 0.7} freq={1.2} /></defs>
      <g filter={`url(#g${u})`}>
        {dark && <rect width={W} height={H} fill="transparent" />}
        {/* banks */}
        <path d={`M0 ${H} L0 172 Q 60 160 120 150 L ${W} 168 L ${W} ${H} Z`} fill={dark ? "#2a2826" : "#bcb6af"} opacity={0.9} />
        {/* towers: arched gateways */}
        {[T2, T1].map((T, i) => (
          <g key={i} fill={ink}>
            <rect x={T.x - T.w / 2} y={T.top} width={T.w * 0.3} height={T.base - T.top} />
            <rect x={T.x + T.w / 2 - T.w * 0.3} y={T.top} width={T.w * 0.3} height={T.base - T.top} />
            <path d={`M${T.x - T.w / 2} ${T.top} h${T.w} v${T.w * 0.5} a${T.w * 0.36} ${T.w * 0.5} 0 0 0 -${T.w * 0.72} 0 h-${T.w * 0.04} z`} transform={`translate(${-T.w * 0.12} 0) scale(1)`} />
            <rect x={T.x - T.w * 0.62} y={T.top - T.w * 0.18} width={T.w * 1.24} height={T.w * 0.22} />
          </g>
        ))}
        {/* main cables + back-stays */}
        <g stroke={ink} fill="none" strokeWidth={1.6}>
          <path d={cable(0)} /><path d={cable(7)} strokeWidth={1.1} opacity={0.8} />
          <path d={`M${T1.x} ${T1.top + 10} L ${W + 20} 190`} /><path d={`M${T2.x} ${T2.top + 6} L 40 176`} strokeWidth={1} />
        </g>
        {/* hangers */}
        <g stroke={mid} strokeWidth={0.8}>
          {[...Array(17)].map((_, i) => {
            const tt = (i + 1) / 18, [x, y] = q(tt, 0);
            return <path key={i} d={`M${x} ${y} V${deckY(x)}`} />;
          })}
        </g>
        {/* deck */}
        <path d={`M${T2.x - 10} ${deckY(T2.x) - 1} L ${T1.x + 30} ${deckY(T1.x + 30)}`} stroke={ink} strokeWidth={3.2} />
        <path d={`M${T2.x - 10} ${deckY(T2.x) + 4} L ${T1.x + 30} ${deckY(T1.x + 30) + 7}`} stroke={mid} strokeWidth={1.2} />
        {/* water lines */}
        <g stroke={mid} strokeWidth={0.7} opacity={0.6}>
          {[0, 1, 2, 3].map((i) => <path key={i} d={`M${30 + i * 37} ${196 + i * 8} h ${120 + i * 20}`} />)}
        </g>
      </g>
    </svg>
  );
}

/** 78×44 asset thumbnails by asset type. */
export function Thumb({ kind }: { kind: "bridge" | "building" | "road" | "other" }) {
  const u = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 78 46" className="thumb" aria-hidden>
      <defs>
        <Grain id={`g${u}`} amount={0.9} freq={1.4} />
        <linearGradient id={`s${u}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#d8d3cd" /><stop offset="1" stopColor="#a9a39c" /></linearGradient>
      </defs>
      <g filter={`url(#g${u})`}>
        <rect width="78" height="46" fill={`url(#s${u})`} />
        {kind === "bridge" && (
          <g stroke="#2a2826" fill="none">
            <rect x="0" y="34" width="78" height="12" fill="#7d7872" stroke="none" />
            <path d="M14 8 V34 M62 4 V34" strokeWidth="3" />
            <path d="M14 9 Q 38 34 62 6" strokeWidth="1.2" />
            <path d="M0 30 L78 26" strokeWidth="2.2" />
            {[20, 26, 32, 38, 44, 50, 56].map((x) => <path key={x} d={`M${x} ${x < 38 ? 9 + (x - 14) * 0.6 : 22 - (x - 38) * 0.6} V${30 - (x / 78) * 4}`} strokeWidth=".6" />)}
          </g>
        )}
        {kind === "building" && (
          <g>
            <rect x="6" y="10" width="66" height="36" fill="#8e8882" />
            <path d="M4 10 L39 2 L74 10 Z" fill="#5f5a55" />
            {[0, 1, 2].map((r) => [0, 1, 2, 3, 4, 5].map((c) => <rect key={`${r}${c}`} x={10 + c * 10.4} y={15 + r * 9} width="5" height="6" fill="#3b3835" />))}
            <rect x="35" y="36" width="8" height="10" fill="#2a2826" />
          </g>
        )}
        {(kind === "road" || kind === "other") && (
          <g>
            <rect width="78" height="46" fill="#8a857f" />
            <path d="M0 0 L78 46" stroke="#b9b3ac" strokeWidth="8" opacity=".35" />
            <path d="M6 30 l9 -4 l5 5 l10 -9 l6 4 l9 -10 l7 3 l12 -8 l9 2" stroke="#2a2826" strokeWidth="1.6" fill="none" />
            <path d="M30 22 l4 10 l-3 6 M45 13 l-2 -8" stroke="#2a2826" strokeWidth=".9" fill="none" />
          </g>
        )}
      </g>
    </svg>
  );
}

const I = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <svg viewBox="0 0 24 24" className={`ico ${className || ""}`} fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden>{children}</svg>
);
export const Icon = {
  layers: <I><path d="M12 3 3 8l9 5 9-5-9-5Z" /><path d="m3 12 9 5 9-5" /><path d="m3 16 9 5 9-5" /></I>,
  pulse: <I><path d="M2 12h5l2-5 3 11 3-8 2 2h5" /></I>,
  globe: <I><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9s-1.2 6.4-3.8 9c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3Z" /></I>,
  nodes: <I><circle cx="12" cy="5" r="2.2" /><circle cx="5" cy="18" r="2.2" /><circle cx="19" cy="18" r="2.2" /><path d="M12 7.2v4.3M12 11.5 6.4 16.3M12 11.5l5.6 4.8" /></I>,
  warn: <I><path d="M12 3 2 20h20L12 3Z" /><path d="M12 10v4.5M12 17.2v.3" /></I>,
  tray: <I><path d="M12 3 3 8l9 5 9-5-9-5Z" /><path d="m3 13 9 5 9-5" /></I>,
  pin: <I><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z" /><circle cx="12" cy="9.5" r="2.5" /></I>,
  chevron: <I><path d="m9 6 6 6-6 6" /></I>,
  arrow: <I><path d="M4 12h16M14 6l6 6-6 6" /></I>,
  noLLM: <I><rect x="4" y="4" width="16" height="16" rx="3" /><path d="M9 9h6v6H9z" /><path d="M2 2l20 20" /></I>,
  play: <svg viewBox="0 0 24 24" className="ico" aria-hidden><path d="M9 6.5v11l9-5.5-9-5.5Z" fill="currentColor" /></svg>,
};
