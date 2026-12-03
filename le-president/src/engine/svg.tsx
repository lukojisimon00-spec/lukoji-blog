import React from 'react';
export type P = [number, number];
export const INK = '#1c130e';

/** Catmull-Rom spline through points -> SVG path */
export function smooth(pts: P[], closed = true, k = 1): string {
  const n = pts.length;
  if (n < 2) return '';
  let d = `M${pts[0][0].toFixed(2)},${pts[0][1].toFixed(2)}`;
  const last = closed ? n : n - 1;
  for (let i = 0; i < last; i++) {
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n];
    const a = closed || i > 0 ? p0 : p1;
    const b = closed || i + 2 < n ? p3 : p2;
    const c1: P = [p1[0] + ((p2[0] - a[0]) * k) / 6, p1[1] + ((p2[1] - a[1]) * k) / 6];
    const c2: P = [p2[0] - ((b[0] - p1[0]) * k) / 6, p2[1] - ((b[1] - p1[1]) * k) / 6];
    d += `C${c1[0].toFixed(2)},${c1[1].toFixed(2)} ${c2[0].toFixed(2)},${c2[1].toFixed(2)} ${p2[0].toFixed(2)},${p2[1].toFixed(2)}`;
  }
  return closed ? d + 'Z' : d;
}
export const poly = (pts: P[], closed = true) => 'M' + pts.map((p) => `${p[0].toFixed(2)},${p[1].toFixed(2)}`).join('L') + (closed ? 'Z' : '');

/** thick outlined stroke (limbs, poles). Points go through a quadratic for 3-point limbs. */
export const Limb: React.FC<{pts: P[]; w: number; fill: string; o: number; ink?: string}> = ({pts, w, fill, o, ink = INK}) => {
  const d = pts.length === 3
    ? `M${pts[0][0]},${pts[0][1]} Q${pts[1][0]},${pts[1][1]} ${pts[2][0]},${pts[2][1]}`
    : poly(pts, false);
  const dd = pts.length === 3 ? `M${pts[0][0]},${pts[0][1]} L${pts[1][0]},${pts[1][1]} L${pts[2][0]},${pts[2][1]}` : d;
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      <path d={dd} stroke={ink} strokeWidth={w + 2 * o} />
      <path d={dd} stroke={fill} strokeWidth={w} />
    </g>
  );
};

export const shade = (hex: string, k: number) => {
  const n = parseInt(hex.slice(1), 16);
  let r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  if (k < 0) { r *= 1 + k; g *= 1 + k; b *= 1 + k; } else { r += (255 - r) * k; g += (255 - g) * k; b += (255 - b) * k; }
  const h = (v: number) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0');
  return `#${h(r)}${h(g)}${h(b)}`;
};
