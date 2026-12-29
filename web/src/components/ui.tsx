import type { ReactNode } from "react";
import { SLOT_HEX, STATUS, glyphPath } from "../lib/palette";
import type { Agent, Status } from "../lib/types";
import { fmtClock, fmtDur, fmtTok } from "../lib/format";

export function Glyph({ slot, size = 12 }: { slot: number; size?: number }) {
  return (
    <svg viewBox="-9 -9 18 18" width={size} height={size} aria-hidden="true">
      <path d={glyphPath(slot, 6)} fill={SLOT_HEX[slot]} fillRule="evenodd" />
    </svg>
  );
}

export function gradeColor(score: number | null) {
  if (score == null) return "var(--ink-tertiary)";
  return score >= 0.75 ? STATUS.pass : score >= 0.5 ? STATUS.warn : STATUS.fail;
}

export function Ring({ score, size, label, stroke = 7 }: { score: number | null; size: number; label: string; stroke?: number }) {
  const r = 50 - stroke, c = 2 * Math.PI * r, v = score ?? 0;
  return (
    <svg viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
      <circle cx="50" cy="50" r={r} fill="none" stroke="var(--surface-4)" strokeWidth={stroke} />
      <circle cx="50" cy="50" r={r} fill="none" stroke={gradeColor(score)} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${(c * v).toFixed(1)} ${c.toFixed(1)}`} transform="rotate(-90 50 50)" />
      <text x="50" y="50" dy="0.36em" textAnchor="middle" fill="var(--ink)"
        style={{ font: `600 ${size > 70 ? 30 : 26}px var(--display)`, letterSpacing: "-0.5px" }}>{label}</text>
    </svg>
  );
}

const STATUS_ICON: Record<Status, ReactNode> = {
  pass: <path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />,
  warn: <path d="M8 3v6.2M8 12.4v.3" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />,
  fail: <path d="M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />,
  skip: <path d="M4 8h8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />,
};
export const STATUS_LABEL: Record<Status, string> = { pass: "Pass", warn: "Look", fail: "Fail", skip: "N/A" };
export function StatusPill({ status }: { status: Status }) {
  return (
    <span className="status-pill" style={{ color: STATUS[status] }}>
      <svg viewBox="0 0 16 16">{STATUS_ICON[status]}</svg>
      {STATUS_LABEL[status]}
    </span>
  );
}

export const Icon = {
  search: <svg viewBox="0 0 16 16" width="14" height="14"><circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M10.5 10.5L14 14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>,
  play: <svg viewBox="0 0 12 12"><path fill="currentColor" d="M3 1.6l7.4 4.4L3 10.4z" /></svg>,
  close: <svg viewBox="0 0 16 16"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>,
  lock: <svg viewBox="0 0 16 16"><rect x="3" y="7" width="10" height="7" rx="1.6" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M5.5 7V5a2.5 2.5 0 015 0v2" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>,
  sky: <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.4" /><circle cx="8" cy="8" r="2.6" fill="none" stroke="currentColor" strokeWidth="1.4" /><circle cx="8" cy="2" r="1.4" fill="currentColor" /></svg>,
  cube: <svg viewBox="0 0 16 16"><path d="M8 1.8l5.4 3.1v6.2L8 14.2l-5.4-3.1V4.9z M2.6 4.9L8 8l5.4-3.1 M8 8v6.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" /></svg>,
  rows: <svg viewBox="0 0 16 16"><path d="M2 4h7M5 8h9M3 12h6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>,
  check: <svg viewBox="0 0 16 16"><path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>,
  squeeze: <svg viewBox="0 0 16 16"><path d="M2 8h4M10 8h4M6 5v6M10 5v6" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /></svg>,
  eye: <svg viewBox="0 0 16 16"><path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8z" fill="none" stroke="currentColor" strokeWidth="1.3" /><circle cx="8" cy="8" r="2" fill="currentColor" /></svg>,
  reset: <svg viewBox="0 0 16 16"><path d="M3 8a5 5 0 105-5H5M5 1v2.5h2.5" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>,
  orbit: <svg viewBox="0 0 16 16"><ellipse cx="8" cy="8" rx="6.5" ry="3" fill="none" stroke="currentColor" strokeWidth="1.3" transform="rotate(-20 8 8)" /><circle cx="8" cy="8" r="1.8" fill="currentColor" /></svg>,
};

export function Brand() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#c9ceff" d="M12 1l2.2 7.8L22 11l-7.8 2.2L12 21l-2.2-7.8L2 11l7.8-2.2z" /></svg>
  );
}

export type Tip = { agent: Agent; x: number; y: number } | null;
export function Tooltip({ tip }: { tip: Tip }) {
  if (!tip) return null;
  const a = tip.agent;
  const pad = 16, w = 300, h = 150;
  const left = tip.x + pad + w > innerWidth ? tip.x - w - pad : tip.x + pad;
  const top = tip.y + pad + h > innerHeight ? tip.y - h - pad : tip.y + pad;
  const calls = Object.values(a.tools).reduce((s, x) => s + x, 0);
  return (
    <div className="tooltip" style={{ left, top }}>
      <div className="t"><Glyph slot={a.slot} />{a.description}</div>
      <div className="r"><span>Type</span><b>{a.type}</b></div>
      <div className="r"><span>Ran</span><b>{fmtClock(a.start)} → {fmtClock(a.end)} · {fmtDur(a.end - a.start)}</b></div>
      <div className="r"><span>Tokens</span><b>{fmtTok(a.tokens.total)}</b></div>
      <div className="r"><span>Tool calls</span><b>{calls}</b></div>
      {a.writes.length > 0 && <div className="r"><span>Files written</span><b>{a.writes.length}</b></div>}
    </div>
  );
}
