/* A tiny observable value. The replay clock changes 60 times a second; views
   subscribe and update imperatively, so React never re-renders per frame. */
export type Signal<T> = { get: () => T; set: (v: T) => void; subscribe: (fn: (v: T) => void) => () => void };

export function signal<T>(initial: T): Signal<T> {
  let value = initial;
  const subs = new Set<(v: T) => void>();
  return {
    get: () => value,
    set: (v) => {
      value = v;
      subs.forEach((fn) => fn(v));
    },
    subscribe: (fn) => {
      subs.add(fn);
      return () => subs.delete(fn);
    },
  };
}

export const REDUCED = typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/* The replay sweep, 0 (session start) to 1 (fully drawn). */
export const sweep = signal(1);
let raf = 0;
export function replay(agentCount: number) {
  cancelAnimationFrame(raf);
  if (REDUCED) return sweep.set(1);
  const dur = Math.min(12000, 5200 + agentCount * 160);
  const t0 = performance.now();
  const step = (t: number) => {
    const u = Math.min(1, (t - t0) / dur);
    sweep.set(u < 1 ? u * (2 - u) * 0.15 + u * 0.85 : 1);
    if (u < 1) raf = requestAnimationFrame(step);
  };
  sweep.set(0);
  raf = requestAnimationFrame(step);
}
export const stopReplay = () => { cancelAnimationFrame(raf); sweep.set(1); };
