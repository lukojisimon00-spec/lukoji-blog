/** Episode format: pure, JSON-serialisable data describing a whole video.
 *  script + voice-over timings + characters + sets + shots  ->  rendered timeline.
 *  All times are seconds on the episode timeline (same clock as the voice-over). */
import {clamp, easeIn, easeInOut, easeOut, lerp} from './math';
import {EXPR, Expr, mixExpr} from '../characters/Head';
import {ARMS, ArmPose} from '../characters/Character';

export type EaseName = 'inOut' | 'out' | 'in' | 'linear';
/** constant, or keyframes [t, value, ease?] */
export type Track = number | [number, number, EaseName?][];
/** step-wise named states that crossfade: [t, name] */
export type StateTrack = string | [number, string][];
export type ArmsTrack = string | [number, string | {l: ArmPose; r: ArmPose}][];

export type ActorSpec = {
  model: string;               // model id from the registry (characters/registry.ts)
  x: Track; y: number; height: number;
  facing?: 1 | -1;
  action?: 'stand' | 'walk' | 'run';
  move?: Track;                // 1 = walking/running, 0 = standing (crossfade of the gait)
  expr?: StateTrack; turn?: Track; look?: Track; lookY?: Track; tilt?: Track; lean?: Track;
  arms?: ArmsTrack; gesture?: StateTrack;   // 'none' | 'talk' | 'wave', step-wise
  mouth?: Track | 'vo';        // 'vo' = lip-sync on the voice-over envelope
  speak?: [number, number][];  // intervals where the character babbles (secondary dialogue)
  glassesOff?: Track; hatOff?: Track;
  show?: [number, number];     // visible interval
  seed?: number;
};

export type PropSpec = {type: string; x: number; y: number; s?: number; [k: string]: unknown};

export type OverlaySpec =
  | {type: 'name'; text: string; sub?: string; at: number; out?: number; actor?: number; head?: number; pos?: [number, number]}
  | {type: 'date'; text: string; sub?: string; at: number; out?: number}
  | {type: 'location'; text: string; at: number}
  | {type: 'bubble'; text: string; at: number; out?: number; actor: number}
  | {type: 'hearts'; at: number; x: number; y: number};

export type ShotSpec = {
  id: string; from: number; to: number;
  set: string; setProps?: Record<string, unknown>;
  camera: [number, number, number, number, number?, EaseName?][];   // [T, x, y, zoom, rot?, ease?] (episode time)
  shake?: number;
  actors?: ActorSpec[];
  props?: PropSpec[];
  overlays?: OverlaySpec[];
  grade?: number;              // warmth 0..1
};

export type Sentence = {t0: number; t1: number; text: string};

export type Episode = {
  id: string; title: string; fps: number; width: number; height: number;
  duration: number;
  audio: {vo: string; bed?: string; bedVolume?: number};
  mouthEnv?: string;           // json in public/ produced by tools/analyze_audio.py
  sentences: Sentence[];
  shots: ShotSpec[];
  flashes?: [number, number][];  // [time of cut, duration]
  fadeOut?: number;
};

// ---------------------------------------------------------------- evaluation
const EASE: Record<EaseName, (x: number) => number> = {inOut: easeInOut, out: easeOut, in: easeIn, linear: (x) => clamp(x)};

export function track(tr: Track | undefined, T: number, dflt = 0): number {
  if (tr === undefined) return dflt;
  if (typeof tr === 'number') return tr;
  if (T <= tr[0][0]) return tr[0][1];
  for (let i = 0; i < tr.length - 1; i++) {
    const a = tr[i], b = tr[i + 1];
    if (T <= b[0]) return lerp(a[1], b[1], EASE[b[2] ?? 'inOut']((T - a[0]) / (b[0] - a[0])));
  }
  return tr[tr.length - 1][1];
}

const XF = 0.35; // crossfade seconds between named states

export function exprAt(tr: StateTrack | undefined, T: number): Expr {
  if (tr === undefined) return EXPR.neutral;
  if (typeof tr === 'string') return EXPR[tr] ?? EXPR.neutral;
  let cur = EXPR[tr[0][1]] ?? EXPR.neutral;
  for (let i = 1; i < tr.length; i++) {
    const [t, name] = tr[i];
    if (T < t) break;
    cur = mixExpr(cur, EXPR[name] ?? EXPR.neutral, clamp((T - t) / XF));
  }
  return cur;
}

const armOf = (v: string | {l: ArmPose; r: ArmPose}) => (typeof v === 'string' ? ARMS[v] ?? ARMS.rest : v);
const mixArm = (a: ArmPose, b: ArmPose, k: number): ArmPose => [lerp(a[0], b[0], k), lerp(a[1], b[1], k)];

export function armsAt(tr: ArmsTrack | undefined, T: number): {l: ArmPose; r: ArmPose} {
  if (tr === undefined) return ARMS.rest;
  if (typeof tr === 'string') return armOf(tr);
  let cur = armOf(tr[0][1]);
  for (let i = 1; i < tr.length; i++) {
    const [t, v] = tr[i];
    if (T < t) break;
    const n = armOf(v), k = easeInOut(clamp((T - t) / XF));
    cur = {l: mixArm(cur.l, n.l, k), r: mixArm(cur.r, n.r, k)};
  }
  return cur;
}

/** distance walked since the first key: drives the foot cycle so feet never slide */
export function walkedDistance(x: Track, T: number): number {
  if (typeof x === 'number') return 0;
  // integrate |dx| along the keyframed path (piecewise, 1/30 s steps is plenty)
  let d = 0, prev = track(x, x[0][0]);
  for (let t = x[0][0] + 1 / 30; t <= T + 1e-6; t += 1 / 30) {
    const v = track(x, t);
    d += Math.abs(v - prev);
    prev = v;
  }
  return d;
}

export const shotAt = (ep: Episode, T: number) => ep.shots.find((s) => T >= s.from && T < s.to) ?? ep.shots[ep.shots.length - 1];

export function stateAt(tr: StateTrack | undefined, T: number, dflt: string): string {
  if (tr === undefined) return dflt;
  if (typeof tr === 'string') return tr;
  let cur = dflt;
  for (const [t, v] of tr) if (T >= t) cur = v;
  return cur;
}
