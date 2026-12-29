import { useEffect, useRef, useState } from "react";
import type { Agent, SessionData } from "../lib/types";
import type { Warp } from "../lib/warp";
import { SLOT_HEX, glyphPath, STATUS } from "../lib/palette";
import { fmtClock, fmtDur, fmtTok } from "../lib/format";

type Props = {
  data: SessionData; agents: Agent[]; warp: Warp; selected: string | null;
  onHover: (a: Agent | null, e?: React.MouseEvent) => void; onSelect: (id: string | null) => void;
};

export function TimelineView({ data, agents, warp, selected, onHover, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(900);
  useEffect(() => {
    const ro = new ResizeObserver(() => setWidth(Math.max(720, (box.current?.clientWidth ?? 900) - 36)));
    if (box.current) ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  const S = data.session;
  const labelW = 260, right = 64, top = 38, rowH = 34;
  const height = top + agents.length * rowH + 34;
  const x = (t: number) => labelW + warp.f(t) * (width - labelW - right);
  // agents that shared a file with another writer while both were running
  const clash = new Set<string>();
  const writers = data.agents.filter((a) => a.writes.length);
  for (let i = 0; i < writers.length; i++) for (let j = i + 1; j < writers.length; j++) {
    const p = writers[i], q = writers[j];
    if (p.start < q.end && q.start < p.end && p.writes.some((f) => q.writes.includes(f))) { clash.add(p.id); clash.add(q.id); }
  }
  return (
    <div className="panel scroll fit" ref={box}>
      <div className="timeline">
        <svg width={width} height={height} role="img" aria-label="Subagent timeline">
          <title>Each row is one subagent; a red dot marks a writer that shared a file with another writer running at the same time</title>
          {Array.from({ length: 7 }, (_, i) => {
            const u = i / 6, gx = labelW + u * (width - labelW - right);
            return (
              <g key={i}>
                <line x1={gx} y1={top - 10} x2={gx} y2={height - 26} stroke="#1d1f24" />
                <text x={gx} y={top - 18} textAnchor={i === 0 ? "start" : "middle"} className="tl-axis">
                  {i === 0 ? fmtClock(S.start) : "+" + fmtDur(warp.inv(u) - S.start)}
                </text>
              </g>
            );
          })}
          {warp.gaps.map(([g0, g1], i) => {
            const gx = x((g0 + g1) / 2);
            return (
              <g key={"g" + i}>
                <line x1={gx} y1={top - 6} x2={gx} y2={height - 26} stroke="#3e3e44" strokeDasharray="2 4" />
                <text x={gx} y={height - 8} textAnchor="middle" className="tl-gap">{fmtDur(g1 - g0)}, no subagents</text>
              </g>
            );
          })}
          {agents.map((a, i) => {
            const y = top + i * rowH, x0 = x(a.start), x1 = Math.max(x(a.end ?? a.start), x0 + 4);
            const sub = `${fmtDur(a.end - a.start)} · ${fmtTok(a.tokens.total)}`;
            const flip = x1 + 8 + 120 > width;
            return (
              <g key={a.id} className={"tl-row" + (a.id === selected ? " selected" : "")}
                onMouseEnter={(e) => onHover(a, e)} onMouseMove={(e) => onHover(a, e)} onMouseLeave={() => onHover(null)} onClick={() => onSelect(a.id)}>
                <rect className="tl-row-bg" x={0} y={y} width={width} height={rowH} rx={8} />
                <path d={glyphPath(a.slot, 5)} fill={SLOT_HEX[a.slot]} fillRule="evenodd" transform={`translate(16 ${y + rowH / 2})`} />
                <text x={32} y={y + rowH / 2 + 4} className="tl-label">{a.description.length > 31 ? a.description.slice(0, 30) + "…" : a.description}</text>
                <rect x={x0} y={y + 11} width={x1 - x0} height={rowH - 22} rx={4} fill={SLOT_HEX[a.slot]} />
                <text x={flip ? x0 - 8 : x1 + 8} y={y + rowH / 2 + 4} textAnchor={flip ? "end" : "start"} className="tl-sub">{sub}</text>
                {clash.has(a.id) && <circle cx={x1 - 6} cy={y + rowH / 2} r={4} fill={STATUS.fail} stroke="#0f1011" strokeWidth={2} />}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
