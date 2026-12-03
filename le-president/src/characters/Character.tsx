import React, {useId} from 'react';
import {Model} from './models';
import {Head, EXPR, Expr} from './Head';
import {INK, Limb, P, smooth, poly, shade} from '../engine/svg';
import {clamp, easeInOut, noise1} from '../engine/math';

/** Arm pose: [outward angle from straight-down (deg), elbow bend (deg, + outward / - inward)] */
export type ArmPose = [number, number];
export const ARMS: Record<string, {l: ArmPose; r: ArmPose}> = {
  rest: {l: [7, -6], r: [7, -6]},
  point: {l: [7, -6], r: [88, 4]},
  raise: {l: [165, 5], r: [165, 5]},
  hips: {l: [42, -105], r: [42, -105]},
  cane: {l: [7, -6], r: [14, -38]},
  behind: {l: [-6, -12], r: [-6, -12]},
  cross: {l: [22, -125], r: [22, -125]},
  wave: {l: [7, -6], r: [148, 25]},
  basin: {l: [7, -6], r: [158, 38]},
  chin: {l: [18, -120], r: [14, -150]},
};

export type Action = 'stand' | 'walk' | 'run' | 'sit';
export type CharProps = {
  model: Model; x: number; y: number; height: number; t: number;
  facing?: 1 | -1; action?: Action; distance?: number;
  arms?: keyof typeof ARMS | {l: ArmPose; r: ArmPose}; gesture?: 'none' | 'talk' | 'wave';
  expr?: keyof typeof EXPR | Expr; look?: number; lookY?: number; turn?: number; tilt?: number;
  mouth?: number; walkBlend?: number; hatOff?: number; glassesOff?: number; seed?: number; lean?: number; opacity?: number;
};

const blinkAt = (t: number, seed: number) => {
  const period = 3.2 + (seed % 5) * 0.47;
  const ph = (t + seed * 0.83) % period;
  return ph < 0.16 ? Math.sin((ph / 0.16) * Math.PI) : 0;
};

/** 2-bone IK: returns knee position bending toward +x */
function ik(h: P, f: P, l1: number, l2: number, bendSign = 1): P {
  const dx = f[0] - h[0], dy = f[1] - h[1];
  const d = Math.min(Math.hypot(dx, dy), l1 + l2 - 0.01);
  const a = Math.atan2(dy, dx);
  const c = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1);
  const b = Math.acos(c);
  const ang = a - bendSign * b;
  return [h[0] + Math.cos(ang) * l1, h[1] + Math.sin(ang) * l1];
}

/** Fully articulated character. (x,y) = feet position in world px, height = standing height px. */
export const Character: React.FC<CharProps> = (p) => {
  const uid = useId().replace(/:/g, '');
  const {model, t} = p;
  const B = model.body, F = model.face, O = model.outfit;
  const s = p.height / 1000;
  const lw = clamp(3.3 / s, 1.6, 14);
  const o = lw;                                          // outline thickness for limbs
  const seed = p.seed ?? 1;
  const action = p.action ?? 'stand';
  const expr: Expr = typeof p.expr === 'object' ? p.expr : EXPR[p.expr ?? 'neutral'];
  const facing = p.facing ?? 1;

  // ---- cycle
  const run = action === 'run';
  const S = run ? 200 : 135;                             // step length (model units)
  const frac = run ? 0.38 : 0.5;                         // stance fraction
  const dist = (p.distance ?? 0) / s;
  const phase = action === 'walk' || run ? (dist * frac) / S : 0;
  const wb = action === 'walk' || action === 'run' ? (p.walkBlend ?? 1) : 0;
  const breath = Math.sin((t * 2 * Math.PI) / 3.6 + seed);
  const bob = wb * (action === 'walk' ? 9 * Math.cos(phase * 4 * Math.PI) : run ? -16 * Math.cos(phase * 4 * Math.PI) : 0);
  const sitting = action === 'sit';
  const standHip = -(B.thigh + B.shin + B.foot * 0.55) + 2;
  const hipY = sitting ? -430 : standHip + bob + (run ? 25 : 0);
  const lift = run ? 95 : 42;
  const lean = (p.lean ?? 0) + (run ? 9 : action === 'walk' ? 2 * wb : 0) + noise1(t * 0.4, seed) * 0.6;

  const legs: React.ReactNode[] = [];
  const feet: {foot: P; s: number; rot: number}[] = [];
  [-1, 1].forEach((side) => {
    const hip: P = [side * B.hipW, hipY];
    let foot: P, rot = 0;
    if (sitting) {
      foot = [side * (B.hipW + 22), -B.foot * 0.55];
    } else if (action === 'walk' || run) {
      const ps = (phase + (side > 0 ? 0.5 : 0)) % 1;
      let fx: number, fl = 0;
      if (ps < frac) { const q = ps / frac; fx = S / 2 - S * q; }
      else { const q = (ps - frac) / (1 - frac); fx = -S / 2 + S * easeInOut(q); fl = Math.sin(Math.PI * q) * lift; rot = -Math.sin(Math.PI * q) * 22; }
      foot = [side * B.hipW * (0.55 + 0.3 * (1 - wb)) + fx * wb, -B.foot * 0.55 - fl * wb];
      rot *= wb;
    } else {
      foot = [side * B.hipW * 0.85, -B.foot * 0.55];
    }
    const knee = sitting ? ([side * (B.hipW + 16), hipY + 70] as P) : ik(hip, foot, B.thigh, B.shin, 1);
    feet.push({foot, s: side, rot});
    if (O.kind === 'pagne') return;
    if (O.shorts) {
      const mid: P = [(hip[0] + knee[0] * 1.4) / 2.4, (hip[1] + knee[1] * 1.4) / 2.4];
      legs.push(<Limb key={`ls${side}`} pts={[mid, knee, foot]} w={B.legW * 0.78} fill={F.skin} o={o} />);
      legs.push(<Limb key={`lp${side}`} pts={[hip, mid]} w={B.legW * 1.22} fill={O.bottom} o={o} />);
    } else {
      legs.push(<Limb key={`l${side}`} pts={[hip, knee, foot]} w={B.legW} fill={O.bottom} o={o} />);
      legs.push(<path key={`lc${side}`} d={poly([[knee[0] - B.legW * 0.2, knee[1]], [foot[0] - B.legW * 0.15, foot[1] - 40]], false)} stroke={shade(O.bottom, -0.25)} strokeWidth={lw * 0.7} />);
    }
  });
  const shoes = feet.map(({foot, s: side, rot}) => (
    <g key={`f${side}`} transform={`translate(${foot[0] + B.foot * 0.35} ${foot[1] + B.foot * 0.18}) rotate(${rot})`}>
      <path d={smooth([[-B.foot * 0.9, B.foot * 0.25], [-B.foot * 0.85, -B.foot * 0.45], [B.foot * 0.4, -B.foot * 0.5], [B.foot * 1.15, -B.foot * 0.05], [B.foot * 1.05, B.foot * 0.35]])} fill={O.barefoot ? F.skin : O.shoes} stroke={INK} strokeWidth={lw} />
      {!O.barefoot && <path d={poly([[-B.foot * 0.85, B.foot * 0.28], [B.foot * 1.05, B.foot * 0.3]], false)} stroke={shade(O.shoes, 0.4)} strokeWidth={lw} />}
    </g>
  ));

  // ---- torso
  const shY = B.shY + breath * 2.5 + bob * 0.9 + (sitting ? 455 + B.hipY : 0);
  const neckY = B.neckY + breath * 2.2 + bob * 0.9 + (sitting ? 455 + B.hipY : 0);
  const bw = B.shW, bl = B.belly;
  const jacket = O.kind === 'abacost' || O.kind === 'suit' || O.kind === 'uniform';
  const hemY = O.kind === 'pagne' ? -70 : hipY + (jacket ? 125 : 25);
  const waistW = bw * 0.86 + bl * 34;
  const hemW = O.kind === 'pagne' ? bw * 1.35 : B.hipW * 2.1 + bl * 26 + (jacket ? 18 : 0);
  const torsoPts: P[] = [[-bw * 1.02, shY + 52], [-bw * 0.72, shY + 4], [0, shY - 10], [bw * 0.72, shY + 4], [bw * 1.02, shY + 52], [waistW, (shY + hipY) / 2 + 30], [hemW, hemY], [0, hemY + 6], [-hemW, hemY], [-waistW, (shY + hipY) / 2 + 30]];
  const torsoD = smooth(torsoPts, true, 0.55);
  const tclip = `tc-${uid}`;
  const torso: React.ReactNode[] = [
    <defs key="d"><clipPath id={tclip}><path d={torsoD} /></clipPath></defs>,
    <path key="t" d={torsoD} fill={O.top} />,
  ];
  const inner: React.ReactNode[] = [];
  if (O.pinstripe) for (let i = -14; i <= 14; i++) inner.push(<path key={`ps${i}`} d={poly([[i * 17, shY - 30], [i * 17 + 4, hemY + 20]], false)} stroke="#fff" strokeOpacity={0.16} strokeWidth={lw * 0.35} />);
  if (O.pattern) for (let j = 0; j < 14; j++) for (let i = -8; i <= 8; i++) inner.push(<circle key={`pt${i}_${j}`} cx={i * 34 + (j % 2) * 17} cy={shY + 30 + j * 46} r={8} fill={O.pattern} />);
  if (O.kind === 'pagne') inner.push(<rect key="band" x={-400} y={hipY - 40} width={800} height={34} fill={shade(O.top, -0.3)} />);
  inner.push(<path key="shade" d={smooth([[bw * 0.35, shY - 40], [bw * 1.4, shY - 40], [bw * 1.5, hemY + 30], [hemW * 0.4, hemY + 30], [bw * 0.55, (shY + hipY) / 2]])} fill="#000" opacity={0.17} />);
  torso.push(<g key="in" clipPath={`url(#${tclip})`}>{inner}</g>);
  torso.push(<path key="ol" d={torsoD} fill="none" stroke={INK} strokeWidth={lw * 1.1} />);
  if (O.kind === 'abacost') {
    torso.push(<path key="scarf" d={smooth([[-34, shY - 12], [0, shY + 60], [34, shY - 12], [0, shY - 4]])} fill={O.scarf} stroke={INK} strokeWidth={lw * 0.8} />);
    for (let k = 0; k < 4; k++) torso.push(<path key={`sc${k}`} d={poly([[-22 + k * 4, shY + 4 + k * 12], [22 - k * 4, shY + 4 + k * 12]], false)} stroke="#8b8985" strokeWidth={lw * 0.4} />);
    [-1, 1].forEach((sd) =>
      torso.push(<path key={`col${sd}`} d={poly([[sd * 30, shY - 16], [sd * bw * 0.98, shY + 6], [sd * bw * 0.92, shY + 42], [sd * bw * 0.52, shY + 150], [sd * 20, shY + 48]])} fill={shade(O.top, 0.1)} stroke={INK} strokeWidth={lw} strokeLinejoin="round" />),
    );
    torso.push(<path key="plk" d={poly([[0, shY + 60], [0, hemY]], false)} stroke={INK} strokeWidth={lw * 0.8} />);
    torso.push(<path key="pocket" d={poly([[bw * 0.38, shY + 150], [bw * 0.72, shY + 146], [bw * 0.66, shY + 128], [bw * 0.44, shY + 132]])} fill="#ecebe6" stroke={INK} strokeWidth={lw * 0.7} />);
    torso.push(<path key="pk" d={poly([[bw * 0.35, shY + 152], [bw * 0.76, shY + 147]], false)} stroke={INK} strokeWidth={lw} />);
    [-1, 1].forEach((sd) => torso.push(<path key={`hp${sd}`} d={poly([[sd * waistW * 0.35, hipY + 30], [sd * waistW * 0.85, hipY + 26]], false)} stroke={INK} strokeWidth={lw * 0.8} />));
  } else if (O.kind === 'suit') {
    torso.push(<path key="shirt" d={poly([[-40, shY - 12], [40, shY - 12], [0, shY + 170]])} fill="#f3f0e8" stroke={INK} strokeWidth={lw * 0.7} />);
    if (O.tie) torso.push(<path key="tie" d={poly([[-10, shY + 2], [10, shY + 2], [16, shY + 150], [0, shY + 172], [-16, shY + 150]])} fill={O.tie} stroke={INK} strokeWidth={lw * 0.7} />);
    [-1, 1].forEach((sd) => torso.push(<path key={`lap${sd}`} d={poly([[sd * 40, shY - 14], [sd * bw * 0.7, shY + 10], [sd * bw * 0.55, shY + 60], [sd * 6, shY + 190]])} fill={shade(O.top, 0.12)} stroke={INK} strokeWidth={lw} strokeLinejoin="round" />));
    torso.push(<circle key="b1" cx={0} cy={shY + 220} r={7} fill="#111" />);
  } else if (O.kind === 'uniform') {
    // Force Publique / ANC tunic: stand collar, 4 pockets, belt, brass buttons, epaulettes
    torso.push(<path key="col" d={poly([[-36, shY - 14], [36, shY - 14], [30, shY + 14], [-30, shY + 14]])} fill={shade(O.top, -0.12)} stroke={INK} strokeWidth={lw * 0.8} />);
    torso.push(<path key="plk" d={poly([[0, shY + 14], [0, hemY]], false)} stroke={INK} strokeWidth={lw * 0.8} />);
    for (let k = 0; k < 5; k++) torso.push(<circle key={`bt${k}`} cx={-7} cy={shY + 40 + k * ((hemY - shY - 60) / 5)} r={6} fill="#d9b24a" stroke={INK} strokeWidth={lw * 0.5} />);
    [-1, 1].forEach((sd) => {
      torso.push(<path key={`ep${sd}`} d={poly([[sd * bw * 0.45, shY - 2], [sd * bw * 0.98, shY + 18], [sd * bw * 0.96, shY + 36], [sd * bw * 0.45, shY + 18]])} fill={shade(O.top, -0.15)} stroke={INK} strokeWidth={lw * 0.7} />);
      torso.push(<path key={`pk${sd}`} d={poly([[sd * bw * 0.2, shY + 70], [sd * bw * 0.68, shY + 66], [sd * bw * 0.66, shY + 140], [sd * bw * 0.22, shY + 144]])} fill="none" stroke={INK} strokeWidth={lw * 0.7} />);
      torso.push(<path key={`pf${sd}`} d={poly([[sd * bw * 0.18, shY + 64], [sd * bw * 0.7, shY + 60], [sd * bw * 0.7, shY + 88], [sd * bw * 0.18, shY + 92]])} fill={shade(O.top, 0.08)} stroke={INK} strokeWidth={lw * 0.7} />);
      torso.push(<path key={`lp${sd}`} d={poly([[sd * waistW * 0.25, hipY + 10], [sd * waistW * 0.85, hipY + 6], [sd * waistW * 0.88, hipY + 70], [sd * waistW * 0.28, hipY + 74]])} fill="none" stroke={INK} strokeWidth={lw * 0.7} />);
    });
    torso.push(<path key="belt" d={poly([[-waistW * 1.02, hipY - 30], [waistW * 1.02, hipY - 30], [waistW * 1.02, hipY - 4], [-waistW * 1.02, hipY - 4]])} fill="#4a3220" stroke={INK} strokeWidth={lw * 0.8} />);
    torso.push(<rect key="bk" x={-16} y={hipY - 34} width={32} height={34} rx={4} fill="#d9b24a" stroke={INK} strokeWidth={lw * 0.7} />);
  } else if (O.kind === 'tee' || O.kind === 'shirt') {
    torso.push(<path key="nk" d={smooth([[-30, shY - 8], [0, shY + 26], [30, shY - 8]], false)} fill={shade(O.top, -0.1)} stroke={INK} strokeWidth={lw * 0.8} />);
    if (O.kind === 'shirt') {
      torso.push(<path key="pl" d={poly([[0, shY + 20], [0, hemY]], false)} stroke={INK} strokeWidth={lw * 0.6} />);
      [-1, 1].forEach((sd) => torso.push(<path key={`c${sd}`} d={poly([[sd * 8, shY - 10], [sd * 62, shY + 2], [sd * 40, shY + 46], [sd * 4, shY + 22]])} fill={shade(O.top, 0.12)} stroke={INK} strokeWidth={lw * 0.7} />));
    }
  } else if (O.kind === 'pagne') {
    torso.push(<path key="nk" d={smooth([[-44, shY - 6], [0, shY + 34], [44, shY - 6]], false)} fill={F.skin} stroke={INK} strokeWidth={lw * 0.8} />);
  }
  const pelvis = O.kind === 'pagne' ? null : <path d={smooth([[-B.hipW * 1.7, hipY - 40], [B.hipW * 1.7, hipY - 40], [B.hipW * 1.55, hipY + 40], [-B.hipW * 1.55, hipY + 40]])} fill={O.bottom} stroke={INK} strokeWidth={lw} />;

  // ---- arms
  const preset = typeof p.arms === 'object' ? p.arms : ARMS[p.arms ?? 'rest'];
  const arms: React.ReactNode[] = [];
  let caneHand: P | null = null;
  [-1, 1].forEach((side) => {
    let [a, b] = side < 0 ? preset.l : preset.r;
    if (p.gesture === 'talk') { a = 22 + 12 * Math.sin(t * 2.4 + side * 1.3); b = -72 + 18 * Math.sin(t * 3.1 + side); }
    if (p.gesture === 'wave' && side > 0) { a = 145; b = 25 + 28 * Math.sin(t * 9); }
    let th = (side * a * Math.PI) / 180;
    if (action === 'walk' || run) {
      const ps = (phase + (side > 0 ? 0.5 : 0)) % 1;
      th += ((-Math.cos(ps * 2 * Math.PI) * (run ? 34 : 17) * wb) * Math.PI) / 180;
      if (run) b = -88;
    }
    th += (breath * 1.2 * side * Math.PI) / 180;
    const sh: P = [side * bw * 0.9, shY + 26];
    const el: P = [sh[0] + Math.sin(th) * B.upper, sh[1] + Math.cos(th) * B.upper];
    const ph2 = th + (side * b * Math.PI) / 180;
    const hd: P = [el[0] + Math.sin(ph2) * B.fore, el[1] + Math.cos(ph2) * B.fore];
    const sleeveShort = O.sleeves === 'short';
    if (sleeveShort) {
      const m: P = [sh[0] + (el[0] - sh[0]) * 0.55, sh[1] + (el[1] - sh[1]) * 0.55];
      arms.push(<Limb key={`as${side}`} pts={[m, el, hd]} w={B.armW * 0.8} fill={F.skin} o={o} />);
      arms.push(<Limb key={`asl${side}`} pts={[sh, m]} w={B.armW * 1.25} fill={O.top} o={o} />);
    } else {
      arms.push(<Limb key={`a${side}`} pts={[sh, el, hd]} w={B.armW} fill={O.top} o={o} />);
      arms.push(<path key={`cf${side}`} d={poly([[hd[0] - Math.sin(ph2) * B.hand * 1.3 - B.armW * 0.5 * Math.cos(ph2), hd[1] - Math.cos(ph2) * B.hand * 1.3 + B.armW * 0.5 * Math.sin(ph2)], [hd[0] - Math.sin(ph2) * B.hand * 1.3 + B.armW * 0.5 * Math.cos(ph2), hd[1] - Math.cos(ph2) * B.hand * 1.3 - B.armW * 0.5 * Math.sin(ph2)]], false)} stroke={INK} strokeWidth={lw * 0.8} />);
    }
    const pointing = (p.arms === 'point' && side > 0);
    arms.push(<circle key={`h${side}`} cx={hd[0]} cy={hd[1]} r={B.hand} fill={F.skin} stroke={INK} strokeWidth={lw} />);
    if (pointing) arms.push(<Limb key={`fing${side}`} pts={[hd, [hd[0] + Math.sin(ph2) * B.hand * 1.9, hd[1] + Math.cos(ph2) * B.hand * 1.9]]} w={B.hand * 0.55} fill={F.skin} o={o * 0.8} />);
    if (O.prop === 'cane' && side > 0 && p.arms === 'cane') caneHand = hd;
  });

  // ---- props
  const props: React.ReactNode[] = [];
  if (caneHand) {
    const [cx, cy] = caneHand as P;
    const wood = '#8a5a30';
    props.push(
      <g key="cane">
        <Limb pts={[[cx, cy - 10], [cx + 14, -4]]} w={17} fill={wood} o={o * 0.8} />
        <path d={smooth([[cx - 26, cy + 8], [cx - 30, cy - 40], [cx - 10, cy - 72], [cx + 20, cy - 68], [cx + 34, cy - 40], [cx + 24, cy - 6]])} fill={wood} stroke={INK} strokeWidth={lw} />
        <ellipse cx={cx + 4} cy={cy - 90} rx={20} ry={22} fill={wood} stroke={INK} strokeWidth={lw} />
        <path d={poly([[cx - 4, cy - 92], [cx + 2, cy - 92]], false)} stroke={INK} strokeWidth={lw * 0.8} />
        <path d={poly([[cx + 8, cy - 92], [cx + 14, cy - 92]], false)} stroke={INK} strokeWidth={lw * 0.8} />
        {[0, 1, 2].map((k) => <path key={k} d={poly([[cx - 22, cy - 22 - k * 15], [cx + 26, cy - 26 - k * 15]], false)} stroke={shade(wood, -0.35)} strokeWidth={lw * 0.7} />)}
      </g>,
    );
  }

  // ---- head
  const blink = blinkAt(t, seed);
  const tilt = (p.tilt ?? 0) + noise1(t * 0.35, seed + 5) * 1.6 + (action === 'walk' ? Math.sin(phase * 4 * Math.PI) * 1.2 : 0);
  const headOff = B.headY - B.neckY;
  const head = (
    <g transform={`translate(0 ${neckY}) rotate(${tilt}) translate(0 ${headOff})`}>
      <Head face={F} R={B.headR} Hh={B.headH} expr={expr} look={p.look ?? 0} lookY={p.lookY} turn={p.turn ?? 0} blink={blink} mouth={p.mouth ?? 0} hatOff={p.hatOff} glassesOff={p.glassesOff} lw={lw} uid={uid} />
      {O.prop === 'basin' && <g transform={`translate(0 ${-B.headH * 1.55})`}>
        <path d={smooth([[-B.headR * 1.6, 0], [B.headR * 1.6, 0], [B.headR * 1.2, B.headH * 0.5], [-B.headR * 1.2, B.headH * 0.5]], true, 0.3)} fill="#b8bcc0" stroke={INK} strokeWidth={lw} />
        {[-0.8, -0.2, 0.5].map((k, i) => <ellipse key={i} cx={B.headR * k} cy={-B.headH * 0.12} rx={B.headR * 0.38} ry={B.headH * 0.2} fill={['#e0a030', '#78a040', '#e05a30'][i]} stroke={INK} strokeWidth={lw * 0.7} />)}
      </g>}
    </g>
  );

  return (
    <g transform={`translate(${p.x} ${p.y}) scale(${s * facing} ${s})`} opacity={p.opacity ?? 1}>
      <ellipse cx={0} cy={0} rx={B.shW * 1.3} ry={22} fill="#000" opacity={0.22} />
      <g transform={`rotate(${lean} 0 ${hipY})`}>
        {legs}
        {shoes}
        {pelvis}
        <rect x={-B.headR * 0.38} y={neckY - 40} width={B.headR * 0.76} height={shY - neckY + 50} fill={F.skinDark} stroke={INK} strokeWidth={lw} />
        {torso}
        {props}
        {head}
        {arms}
      </g>
    </g>
  );
};
