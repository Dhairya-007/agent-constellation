import { useEffect, useMemo, useRef } from "react";
import type { Agent, SessionData } from "../lib/types";
import type { Warp } from "../lib/warp";
import { SLOT_HEX, glyphPath } from "../lib/palette";
import { fmtClock, fmtDur, fmtTok } from "../lib/format";
import { sweep } from "../lib/signal";
import { Starfield } from "../components/Starfield";

type Props = {
  data: SessionData;
  agents: Agent[];
  warp: Warp;
  selected: string | null;
  hover: string | null;
  onHover: (a: Agent | null, e?: React.MouseEvent) => void;
  onSelect: (id: string | null) => void;
};

const C = 500;
const TURN = Math.PI * 2 * 0.985;
const ang = (u: number) => -Math.PI / 2 + u * TURN;
const pol = (r: number, a: number): [number, number] => [C + r * Math.cos(a), C + r * Math.sin(a)];

type Node = {
  a: Agent; r: number; a0: number; a1: number; u0: number; u1: number; size: number;
  d: string; x0: number; y0: number; x1: number; y1: number; px: number; py: number;
  label: { x: number; y: number; anchor: "start" | "end" } | null; text: string;
};

export function layoutSky(agents: Agent[], all: Agent[], warp: Warp) {
  const depths = [...new Set(all.map((a) => a.depth))].sort((x, y) => x - y);
  const lanesAt: Record<number, number> = {};
  for (const a of all) lanesAt[a.depth] = Math.max(lanesAt[a.depth] ?? 0, a.lane + 1);
  let off = 0;
  const base: Record<number, number> = {};
  for (const d of depths) { base[d] = off; off += lanesAt[d] + 0.8; }
  const totalLanes = Math.max(off - 0.8, 1);
  const R0 = 128, RMAX = 420;
  const gap = totalLanes > 1 ? Math.min(34, (RMAX - R0) / (totalLanes - 1)) : 0;
  const radius = (a: Agent) => R0 + (base[a.depth] + a.lane) * gap;
  const outer = R0 + (totalLanes - 1) * gap + 28;
  const byId = Object.fromEntries(all.map((a) => [a.id, a]));
  const nodes: Node[] = agents.map((a) => {
    const r = radius(a), u0 = warp.f(a.start), u1 = warp.f(a.end ?? a.start);
    const a0 = ang(u0), a1 = Math.max(ang(u1), a0 + 0.025);
    const [x0, y0] = pol(r, a0), [x1, y1] = pol(r, a1);
    const large = a1 - a0 > Math.PI ? 1 : 0;
    const parent = a.parent === "main" ? null : byId[a.parent];
    const [px, py] = parent ? pol(radius(parent), a0) : [C, C];
    const size = Math.max(4.5, Math.min(13, 2.2 + Math.sqrt(a.tokens.total) / 90));
    const text = a.description.length > 30 ? a.description.slice(0, 28) + "…" : a.description;
    return { a, r, a0, a1, u0, u1, size, x0, y0, x1, y1, px, py, label: null, text,
      d: `M${x0.toFixed(1)} ${y0.toFixed(1)}A${r} ${r} 0 ${large} 1 ${x1.toFixed(1)} ${y1.toFixed(1)}` };
  });
  // greedy label placement: a few anchors per agent, skip what cannot fit
  const boxes: number[][] = [[C - 64, C - 34, C + 64, C + 78]];
  for (const n of nodes) boxes.push([n.x0 - n.size - 2, n.y0 - n.size - 2, n.x0 + n.size + 2, n.y0 + n.size + 2]);
  const hits = (b: number[]) => boxes.some((o) => b[0] < o[2] && o[0] < b[2] && b[1] < o[3] && o[1] < b[3]);
  for (const n of [...nodes].sort((p, q) => q.size - p.size)) {
    const w = n.text.length * 5.9 + 6, h = 14, mid = (n.a0 + n.a1) / 2;
    const tries: [number, number][] = [[n.a0, n.size + 8], [n.a0, -(n.size + 8)], [mid, 11], [mid, -11], [n.a1, 10], [n.a1, -10]];
    for (const [a, dr] of tries) {
      const [px, py] = pol(n.r + dr, a);
      const right = Math.cos(a) >= 0;
      const x = right ? px + 4 : px - 4;
      const b = right ? [x, py - h / 2, x + w, py + h / 2] : [x - w, py - h / 2, x, py + h / 2];
      if (hits(b)) continue;
      boxes.push(b);
      n.label = { x, y: py + 4, anchor: right ? "start" : "end" };
      break;
    }
  }
  return { nodes, outer, totalLanes, gap, R0 };
}

export function SkyView({ data, agents, warp, selected, hover, onHover, onSelect }: Props) {
  const S = data.session;
  const geo = useMemo(() => layoutSky(agents, data.agents, warp), [agents, data.agents, warp]);
  const arcs = useRef<Map<string, SVGGElement>>(new Map());
  const sweepRef = useRef<SVGLineElement>(null);
  const clockRef = useRef<HTMLDivElement>(null);
  const focus = hover || selected;

  useEffect(() => {
    const apply = (u: number) => {
      for (const n of geo.nodes) {
        const g = arcs.current.get(n.a.id);
        if (!g) continue;
        const on = u >= n.u0;
        const p = n.u1 > n.u0 ? Math.min(1, Math.max(0, (u - n.u0) / (n.u1 - n.u0))) : on ? 1 : 0;
        g.style.opacity = on ? "" : "0";
        const arc = g.querySelector<SVGPathElement>(".arc");
        arc?.setAttribute("stroke-dashoffset", String(1 - p));
        const ret = g.querySelector<SVGCircleElement>(".ret");
        if (ret) ret.style.opacity = p >= 1 ? "" : "0";
      }
      const line = sweepRef.current;
      if (line) {
        const a = ang(u);
        line.setAttribute("x2", String(C + geo.outer * Math.cos(a)));
        line.setAttribute("y2", String(C + geo.outer * Math.sin(a)));
        line.style.display = u >= 1 ? "none" : "";
      }
      if (clockRef.current) {
        const running = geo.nodes.filter((n) => u >= n.u0 && u < n.u1).length;
        clockRef.current.textContent = u >= 1 ? `${agents.length} subagents · ${fmtDur(S.duration)}` : `+${fmtDur(warp.inv(u) - S.start)} · ${running} running`;
      }
    };
    apply(sweep.get());
    return sweep.subscribe(apply);
  }, [geo, warp, agents.length, S.start, S.duration]);

  const ticks = Array.from({ length: 61 }, (_, i) => {
    const a = -Math.PI / 2 + (i / 60) * TURN, big = i % 10 === 0;
    const [x1, y1] = pol(geo.outer, a), [x2, y2] = pol(geo.outer + (big ? 12 : 5), a);
    return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} stroke={big ? "#3e3e44" : "#23252a"} />;
  });
  const labels = Array.from({ length: 6 }, (_, i) => {
    const u = i / 6, a = ang(u);
    const [x, y] = pol(geo.outer + 32, a);
    const anchor = Math.abs(Math.cos(a)) < 0.3 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
    return <text key={i} x={x} y={y + 4} textAnchor={anchor} className="sky-tick">{i === 0 ? "start " + fmtClock(S.start) : "+" + fmtDur(warp.inv(u) - S.start)}</text>;
  });

  return (
    <div className="panel sky-panel" onClick={() => onSelect(null)}>
      <Starfield />
      <svg viewBox="0 0 1000 1000" className="sky-svg" role="img" aria-label="Subagents arranged clockwise by time">
        <defs>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3.4" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
          <radialGradient id="core"><stop offset="0" stopColor="#ffffff" /><stop offset=".3" stopColor="#c9ceff" stopOpacity=".8" /><stop offset="1" stopColor="#5e6ad2" stopOpacity="0" /></radialGradient>
          <radialGradient id="halo"><stop offset="0" stopColor="#5e6ad2" stopOpacity=".16" /><stop offset="1" stopColor="#5e6ad2" stopOpacity="0" /></radialGradient>
        </defs>
        <circle cx={C} cy={C} r={geo.outer + 60} fill="url(#halo)" />
        {geo.gap > 0 && Array.from({ length: Math.round(geo.totalLanes) }, (_, i) => (
          <circle key={i} cx={C} cy={C} r={geo.R0 + i * geo.gap} fill="none" stroke="rgba(160,170,230,.07)" />
        ))}
        <circle cx={C} cy={C} r={geo.outer} fill="none" stroke="#23252a" />
        {ticks}
        {labels}
        {warp.gaps.map(([g0, g1], i) => {
          const a = ang(warp.f((g0 + g1) / 2));
          const [x1, y1] = pol(geo.R0 - 30, a), [x2, y2] = pol(geo.outer + 2, a), [lx, ly] = pol(geo.outer + 56, a);
          return (
            <g key={i}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#3e3e44" strokeDasharray="2 4" />
              <text x={lx} y={ly} textAnchor="middle" className="sky-gap">{fmtDur(g1 - g0)}, no subagents</text>
            </g>
          );
        })}
        <circle cx={C} cy={C} r={74} fill="url(#core)" opacity=".5" />
        <path d="M0-26L5-5L26 0L5 5L0 26L-5 5L-26 0L-5-5Z" fill="#fff" transform={`translate(${C} ${C})`} filter="url(#glow)" />
        <text x={C} y={C + 52} textAnchor="middle" className="sky-core">Main thread</text>
        <text x={C} y={C + 69} textAnchor="middle" className="sky-core-sub">{fmtTok(S.tokens.total)} tokens</text>
        <g className={focus ? "sky-agents dim" : "sky-agents"}>
          {geo.nodes.map((n) => {
            const col = SLOT_HEX[n.a.slot];
            const lit = n.a.id === focus || n.a.id === selected;
            const events = {
              onMouseEnter: (e: React.MouseEvent) => onHover(n.a, e),
              onMouseMove: (e: React.MouseEvent) => onHover(n.a, e),
              onMouseLeave: () => onHover(null),
              onClick: (e: React.MouseEvent) => { e.stopPropagation(); onSelect(n.a.id); },
            };
            return (
              <g key={n.a.id} ref={(el) => { if (el) arcs.current.set(n.a.id, el); else arcs.current.delete(n.a.id); }}
                className={"sky-agent" + (lit ? " lit" : "") + (n.a.id === selected ? " selected" : "")}>
                <line className="thread" x1={n.px} y1={n.py} x2={n.x0} y2={n.y0} stroke={col} />
                <path className="arc" d={n.d} stroke={col} filter="url(#glow)" pathLength={1} strokeDasharray="1 1" />
                <path className="arc-hit" d={n.d} {...events} />
                <circle className="ret" cx={n.x1} cy={n.y1} r={3.4} stroke={col} />
                <path className="glyph" d={glyphPath(n.a.slot, n.size)} fill={col} fillRule="evenodd"
                  transform={`translate(${n.x0.toFixed(1)} ${n.y0.toFixed(1)})`} filter="url(#glow)" {...events} />
                {n.label && <text className="sky-label" x={n.label.x} y={n.label.y} textAnchor={n.label.anchor}>{n.text}</text>}
              </g>
            );
          })}
        </g>
        <line ref={sweepRef} x1={C} y1={C} x2={C} y2={C - geo.outer} stroke="#c9ceff" strokeWidth={1.2} opacity={0.85} />
      </svg>
      <div className="clock-float" ref={clockRef} />
    </div>
  );
}
