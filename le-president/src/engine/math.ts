export const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const easeInOut = (x: number) => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
export const easeOut = (x: number) => 1 - Math.pow(1 - clamp(x), 3);
export const easeIn = (x: number) => Math.pow(clamp(x), 3);
export const backOut = (x: number) => { x = clamp(x); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
export const smoothstep = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

/** deterministic pseudo-random */
export const rand = (seed: number) => { const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
/** smooth 1D value noise in [-1,1] */
export const noise1 = (t: number, seed = 0) => {
  const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f);
  return lerp(rand(i + seed * 97) * 2 - 1, rand(i + 1 + seed * 97) * 2 - 1, u);
};

export type Key<T> = {t: number; v: T; ease?: (x: number) => number};
/** keyframe interpolation for numbers or number records */
export function keys(t: number, ks: Key<number>[]): number {
  if (t <= ks[0].t) return ks[0].v;
  for (let i = 0; i < ks.length - 1; i++) {
    const a = ks[i], b = ks[i + 1];
    if (t <= b.t) return lerp(a.v, b.v, (b.ease ?? easeInOut)((t - a.t) / (b.t - a.t)));
  }
  return ks[ks.length - 1].v;
}
export function keysObj<T extends Record<string, number>>(t: number, ks: Key<T>[]): T {
  if (t <= ks[0].t) return ks[0].v;
  for (let i = 0; i < ks.length - 1; i++) {
    const a = ks[i], b = ks[i + 1];
    if (t <= b.t) {
      const k = (b.ease ?? easeInOut)((t - a.t) / (b.t - a.t));
      const o: Record<string, number> = {};
      for (const key of Object.keys(b.v)) o[key] = lerp(a.v[key] ?? b.v[key], b.v[key], k);
      return o as T;
    }
  }
  return ks[ks.length - 1].v;
}
