/* Agent-type slots, validated for colour-vision deficiency on the dark
   surface (adjacent CVD delta-E >= 10). Colour follows the type, never rank,
   and every type also has its own glyph so it never rests on colour alone. */
export const SLOT_HEX: Record<number, string> = {
  1: "#338ced",
  2: "#e76624",
  3: "#00a888",
  4: "#d28e05",
  5: "#e24d8b",
  6: "#0aac23",
  7: "#9887ef",
};

export const STATUS = { pass: "#27a644", warn: "#fbb315", fail: "#eb6263", skip: "#62666d" } as const;

export function glyphPath(slot: number, r: number): string {
  const p = (pts: number[][]) => "M" + pts.map((q) => q.map((v) => v.toFixed(2)).join(" ")).join("L") + "Z";
  const poly = (n: number, rot: number, rr = r) =>
    Array.from({ length: n }, (_, i) => {
      const a = rot + (i * 2 * Math.PI) / n;
      return [rr * Math.cos(a), rr * Math.sin(a)];
    });
  switch (slot) {
    case 1:
      return `M${-r} 0a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
    case 2:
      return p(poly(4, -Math.PI / 2, r * 1.2));
    case 3:
      return p(poly(3, -Math.PI / 2, r * 1.25));
    case 4:
      return p(poly(4, Math.PI / 4, r * 1.15));
    case 5: {
      const pts: number[][] = [];
      for (let i = 0; i < 8; i++) {
        const a = -Math.PI / 2 + (i * Math.PI) / 4;
        const rr = i % 2 ? r * 0.45 : r * 1.35;
        pts.push([rr * Math.cos(a), rr * Math.sin(a)]);
      }
      return p(pts);
    }
    case 6:
      return p(poly(6, 0, r * 1.1));
    default:
      return `M${-r} 0a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0ZM${-r * 0.45} 0a${r * 0.45} ${r * 0.45} 0 1 1 ${r * 0.9} 0a${r * 0.45} ${r * 0.45} 0 1 1 ${-r * 0.9} 0Z`;
  }
}
