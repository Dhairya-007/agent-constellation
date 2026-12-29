import { useEffect, useRef } from "react";
import { REDUCED } from "../lib/signal";

/* A quiet field of twinkling stars behind the 2D sky. */
export function Starfield() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current!, ctx = c.getContext("2d")!;
    let stars: { x: number; y: number; r: number; a: number; p: number; s: number }[] = [];
    let raf = 0, dpr = 1;
    const resize = () => {
      dpr = Math.min(devicePixelRatio || 1, 2);
      const w = c.clientWidth, h = c.clientHeight;
      c.width = w * dpr; c.height = h * dpr;
      let seed = 7;
      const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      stars = Array.from({ length: Math.round((w * h) / 4200) }, () => ({
        x: rnd() * c.width, y: rnd() * c.height, r: (rnd() ** 3 * 1.2 + 0.25) * dpr, a: rnd() * 0.55 + 0.12, p: rnd() * 6.28, s: rnd() * 0.8 + 0.2,
      }));
    };
    const draw = (t: number) => {
      ctx.clearRect(0, 0, c.width, c.height);
      for (const s of stars) {
        ctx.globalAlpha = s.a * (REDUCED ? 1 : 0.65 + 0.35 * Math.sin((t / 1000) * s.s + s.p));
        ctx.fillStyle = s.r > 1.1 * dpr ? "#fff6e4" : "#cdd3ff";
        ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, 6.283); ctx.fill();
      }
      if (!REDUCED) raf = requestAnimationFrame(draw);
    };
    const ro = new ResizeObserver(() => { resize(); if (REDUCED) draw(0); });
    ro.observe(c);
    resize();
    raf = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, []);
  return <canvas ref={ref} className="starfield" aria-hidden="true" />;
}
