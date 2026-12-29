import type { Agent } from "./types";

/* Time warp: long stretches with no subagent running are squeezed to a sliver,
   sized against active time, so the busy parts get the room. */
export type Warp = { f: (t: number) => number; inv: (u: number) => number; gaps: [number, number][] };

export function buildWarp(start: number, end: number, agents: Agent[], compress: boolean): Warp {
  const span = Math.max(end - start, 1);
  const linear = (t: number) => Math.min(1, Math.max(0, (t - start) / span));
  if (!compress) return { f: linear, inv: (u) => start + u * span, gaps: [] };
  const iv = agents
    .filter((a) => a.start != null)
    .map((a) => [a.start, Math.max(a.end ?? a.start, a.start)] as [number, number])
    .sort((x, y) => x[0] - y[0]);
  const merged: [number, number][] = [];
  for (const [a, b] of iv) {
    const last = merged[merged.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else merged.push([a, b]);
  }
  const active = merged.reduce((t, [a, b]) => t + (b - a), 0) || span;
  const threshold = Math.max(active * 0.12, span * 0.01);
  const squeezed = Math.max(active * 0.035, 1);
  const segs: [number, number, number][] = [];
  const gaps: [number, number][] = [];
  let cur = start;
  const pushGap = (a: number, b: number) => {
    if (b - a > threshold) {
      segs.push([a, b, squeezed]);
      gaps.push([a, b]);
    } else if (b > a) segs.push([a, b, b - a]);
  };
  for (const [a, b] of merged) {
    pushGap(cur, a);
    const s = Math.max(a, cur);
    segs.push([s, b, Math.max(b - s, 0)]);
    cur = Math.max(cur, b);
  }
  pushGap(cur, end);
  const total = segs.reduce((s, x) => s + x[2], 0) || 1;
  const cum: number[] = [];
  let acc = 0;
  for (const s of segs) {
    cum.push(acc);
    acc += s[2];
  }
  const f = (t: number) => {
    if (t <= start) return 0;
    if (t >= end) return 1;
    for (let i = 0; i < segs.length; i++) {
      const [a, b, len] = segs[i];
      if (t <= b) return (cum[i] + (b > a ? ((t - a) / (b - a)) * len : 0)) / total;
    }
    return 1;
  };
  const inv = (u: number) => {
    let lo = start, hi = end;
    for (let k = 0; k < 44; k++) {
      const mid = (lo + hi) / 2;
      if (f(mid) < u) lo = mid;
      else hi = mid;
    }
    return lo;
  };
  return { f, inv, gaps };
}
