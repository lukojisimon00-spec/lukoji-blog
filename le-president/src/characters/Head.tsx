import React from 'react';
import {Face} from './models';
import {INK, P, smooth, poly, shade} from '../engine/svg';
import {rand} from '../engine/math';

export type Expr = {brow: number; browY: number; eye: number; smile: number; open: number; wide: number};
export const EXPR: Record<string, Expr> = {
  neutral: {brow: 0, browY: 0, eye: 1, smile: 0, open: 0, wide: 1},
  happy: {brow: -0.25, browY: 0.25, eye: 0.78, smile: 1, open: 0.28, wide: 1.15},
  sad: {brow: -1, browY: 0.15, eye: 0.7, smile: -0.75, open: 0, wide: 0.9},
  surprised: {brow: -0.1, browY: 1, eye: 1.35, smile: 0, open: 0.75, wide: 0.7},
  angry: {brow: 1, browY: -0.45, eye: 0.85, smile: -0.6, open: 0.18, wide: 1.1},
  pensive: {brow: -0.4, browY: -0.1, eye: 0.62, smile: -0.15, open: 0, wide: 0.85},
  stern: {brow: 0.55, browY: -0.3, eye: 0.82, smile: -0.35, open: 0, wide: 1},
  talking: {brow: 0, browY: 0.1, eye: 1, smile: 0.1, open: 0, wide: 1},
};
export const mixExpr = (a: Expr, b: Expr, k: number): Expr => {
  const o = {} as Expr;
  (Object.keys(a) as (keyof Expr)[]).forEach((key) => (o[key] = a[key] + (b[key] - a[key]) * k));
  return o;
};

const SHAPES: Record<Face['shape'], P[]> = {
  mobutu: [[0, -1], [0.7, -0.92], [0.95, -0.55], [1.0, -0.1], [0.98, 0.28], [0.9, 0.58], [0.68, 0.86], [0.34, 1.0], [0, 1.04]],
  child: [[0, -1], [0.74, -0.9], [0.99, -0.45], [1.0, 0.06], [0.93, 0.46], [0.72, 0.79], [0.38, 0.97], [0, 1.0]],
  round: [[0, -1], [0.7, -0.9], [0.96, -0.45], [0.98, 0.05], [0.9, 0.46], [0.66, 0.82], [0.32, 0.98], [0, 1.0]],
  oval: [[0, -1], [0.68, -0.9], [0.93, -0.45], [0.95, 0.05], [0.86, 0.46], [0.6, 0.82], [0.28, 0.98], [0, 1.01]],
  long: [[0, -1], [0.64, -0.92], [0.88, -0.45], [0.9, 0.1], [0.8, 0.5], [0.56, 0.86], [0.26, 1.0], [0, 1.03]],
};
const mirror = (half: P[]): P[] => [...half, ...half.slice(1, -1).reverse().map(([x, y]) => [-x, y] as P)];

export type HeadProps = {
  face: Face; R: number; Hh: number; expr: Expr; look: number; lookY?: number; turn: number; blink: number;
  mouth: number; hatOff?: number; glassesOff?: number; lw: number; uid: string;
};

/** Head centred on (0,0). R = half width, Hh = half height. */
export const Head: React.FC<HeadProps> = ({face, R, Hh, expr, look, lookY = 0, turn, blink, mouth, hatOff = 0, glassesOff = 0, lw, uid}) => {
  const kid = face.eyes === 'child';
  const skin = face.skin, dark = face.skinDark;
  const outline = mirror(SHAPES[face.shape]).map(([x, y]) => [x * R, y * Hh] as P);
  const fx = turn * 0.22 * R;             // feature shift (yaw)
  const X = (x: number, y: number): P => [x * R + fx * (1 - Math.abs(y) * 0.25), y * Hh];
  const eyeY = kid ? 0.12 : -0.02;
  const browY = (kid ? -0.16 : -0.27) - expr.browY * 0.07;
  const noseY = kid ? 0.42 : 0.34;
  const mouthY = kid ? 0.64 : 0.63;
  const open = Math.max(expr.open, mouth);
  const clip = `hc-${uid}`;
  const els: React.ReactNode[] = [];

  // ears
  [-1, 1].forEach((s) => {
    const vis = 1 - Math.max(0, s * turn) * 0.8;
    if (vis < 0.25) return;
    const ex = s * R * 0.97 - turn * 0.18 * R;
    els.push(
      <g key={`ear${s}`}>
        <ellipse cx={ex} cy={Hh * (kid ? 0.12 : 0.08)} rx={R * (kid ? 0.2 : 0.17) * vis} ry={Hh * (kid ? 0.2 : 0.24)} fill={skin} stroke={INK} strokeWidth={lw} />
        <ellipse cx={ex} cy={Hh * (kid ? 0.12 : 0.08)} rx={R * 0.07 * vis} ry={Hh * 0.11} fill={dark} />
        {face.earrings && <circle cx={ex} cy={Hh * 0.33} r={R * 0.07} fill="#e8b93a" stroke={INK} strokeWidth={lw * 0.6} />}
      </g>,
    );
  });

  // skull + shading
  els.push(
    <g key="skull">
      <defs><clipPath id={clip}><path d={smooth(outline)} /></clipPath></defs>
      <path d={smooth(outline)} fill={skin} />
      <g clipPath={`url(#${clip})`}>
        <path d={smooth([[R * (0.38 - turn * 0.3), -Hh * 1.2], [R * 1.3, -Hh * 1.2], [R * 1.3, Hh * 1.3], [R * (0.1 - turn * 0.3), Hh * 1.3], [R * (0.55 - turn * 0.3), Hh * 0.55], [R * (0.62 - turn * 0.3), -Hh * 0.2]])} fill={dark} opacity={0.5} />
        <ellipse cx={-R * 0.35 + fx} cy={-Hh * 0.55} rx={R * 0.3} ry={Hh * 0.12} fill="#fff" opacity={0.12} />
        <ellipse cx={-R * 0.45 + fx} cy={Hh * 0.3} rx={R * 0.2} ry={Hh * 0.1} fill="#fff" opacity={0.08} />
        {face.jowls && <ellipse cx={fx * 0.5} cy={Hh * 1.05} rx={R * 0.75} ry={Hh * 0.16} fill={dark} opacity={0.45} />}
      </g>
      <path d={smooth(outline)} fill="none" stroke={INK} strokeWidth={lw * 1.1} />
    </g>,
  );

  // hair
  if (face.hair === 'kid' || face.hair === 'short') {
    const pts: P[] = [];
    for (let i = 0; i <= 16; i++) {
      const a = Math.PI + (i / 16) * Math.PI;
      const bump = 1 + (i % 2 ? 0.03 : -0.01);
      pts.push([Math.cos(a) * R * 1.02 * bump + fx * 0.25, Math.sin(a) * Hh * 1.04 * bump]);
    }
    const lowY = face.hair === 'kid' ? -0.38 : -0.42;
    pts.push([R * 0.98 + fx * 0.25, -Hh * 0.05], [R * 0.82 + fx * 0.3, Hh * lowY], [R * 0.35 + fx, Hh * (lowY - 0.12)], [-R * 0.2 + fx, Hh * (lowY - 0.1)], [-R * 0.8 + fx * 0.3, Hh * lowY], [-R * 0.98 + fx * 0.25, -Hh * 0.05]);
    els.push(<path key="hair" d={smooth(pts)} fill={face.hairCol} stroke={INK} strokeWidth={lw} />);
    for (let i = 0; i < 18; i++) {
      const a = Math.PI * 1.1 + rand(i + 3) * Math.PI * 0.8;
      const rr = 0.6 + rand(i + 9) * 0.3;
      els.push(<circle key={`hc${i}`} cx={Math.cos(a) * R * rr + fx * 0.25} cy={Math.sin(a) * Hh * rr} r={R * 0.045} fill="#fff" opacity={0.13} />);
    }
  } else if (face.hair === 'receding') {
    const g = face.greySides ? '#8d8780' : face.hairCol;
    [-1, 1].forEach((s) =>
      els.push(<path key={`side${s}`} d={smooth([[s * R * 0.92, -Hh * 0.62], [s * R * 1.0, -Hh * 0.05], [s * R * 0.9, Hh * 0.06], [s * R * 0.8, -Hh * 0.5]])} fill={g} stroke={INK} strokeWidth={lw * 0.7} />),
    );
    els.push(<path key="crown" d={smooth([[-R * 0.9, -Hh * 0.6], [-R * 0.6, -Hh * 0.92], [0, -Hh * 1.03], [R * 0.6, -Hh * 0.92], [R * 0.9, -Hh * 0.6], [R * 0.5, -Hh * 0.8], [0, -Hh * 0.86], [-R * 0.5, -Hh * 0.8]])} fill={shade(g, -0.15)} stroke={INK} strokeWidth={lw * 0.7} />);
  }

  // age lines / Mobutu folds
  const L = face.lines ?? 0;
  if (L > 0) {
    [-1, 1].forEach((s) => {
      els.push(<path key={`nl${s}`} d={smooth([X(s * 0.27, noseY - 0.04), X(s * 0.4, noseY + 0.12), X(s * 0.38, mouthY + 0.02), X(s * 0.32, mouthY + 0.14)], false)} fill="none" stroke={shade(skin, -0.5)} strokeWidth={lw * 0.8} strokeLinecap="round" />);
      if (face.jowls) els.push(<path key={`jw${s}`} d={smooth([X(s * 0.68, 0.5), X(s * 0.64, 0.68), X(s * 0.52, 0.82)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.7} strokeLinecap="round" />);
      if (L > 0.6) els.push(<path key={`bag${s}`} d={smooth([X(s * 0.24, eyeY + 0.15), X(s * 0.36, eyeY + 0.2), X(s * 0.48, eyeY + 0.15)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.6} strokeLinecap="round" />);
    });
    if (L > 0.6 && hatOff > 0.5) els.push(<path key="fh" d={smooth([X(-0.3, -0.5), X(0, -0.53), X(0.3, -0.5)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.6} />);
  }

  // eyes
  const eo = Math.max(0, expr.eye * (1 - blink));
  [-1, 1].forEach((s) => {
    const [ex, ey] = X(s * (kid ? 0.36 : 0.36), eyeY);
    const ew = R * (kid ? 0.15 : 0.15), eh = Hh * (kid ? 0.16 : 0.085);
    const px = ex + look * ew * 0.45 + turn * ew * 0.25, py = ey + lookY * eh * 0.3;
    if (eo < 0.12) {
      els.push(<path key={`eyec${s}`} d={smooth([[ex - ew, ey], [ex, ey + eh * 0.35], [ex + ew, ey]], false)} fill="none" stroke={INK} strokeWidth={lw * 1.2} strokeLinecap="round" />);
      return;
    }
    if (kid) {
      els.push(<ellipse key={`e${s}`} cx={ex} cy={ey} rx={ew} ry={eh * Math.min(1.2, eo)} fill="#fbf6ee" stroke={INK} strokeWidth={lw} />);
      els.push(<ellipse key={`i${s}`} cx={px} cy={py + eh * 0.05} rx={ew * 0.62} ry={eh * 0.7 * Math.min(1.1, eo)} fill="#1a100b" />);
      els.push(<circle key={`h${s}`} cx={px + ew * 0.25} cy={py - eh * 0.3 * eo} r={ew * 0.22} fill="#fff" />);
      els.push(<circle key={`h2${s}`} cx={px - ew * 0.22} cy={py + eh * 0.35 * eo} r={ew * 0.09} fill="#fff" />);
    } else {
      const top = ey - eh * eo, bot = ey + eh * 0.85 * Math.min(1, eo + 0.2);
      const shape = smooth([[ex - ew, ey], [ex - ew * 0.3, top], [ex + ew * 0.4, top], [ex + ew, ey], [ex + ew * 0.2, bot], [ex - ew * 0.4, bot]]);
      const ec = `ec-${uid}-${s}`;
      els.push(
        <g key={`e${s}`}>
          <defs><clipPath id={ec}><path d={shape} /></clipPath></defs>
          <path d={shape} fill="#f6efe4" />
          <g clipPath={`url(#${ec})`}>
            <circle cx={px} cy={py} r={ew * 0.52} fill="#2a1710" />
            <circle cx={px} cy={py} r={ew * 0.28} fill="#0c0806" />
            <circle cx={px + ew * 0.2} cy={py - ew * 0.18} r={ew * 0.13} fill="#fff" />
            <rect x={ex - ew} y={top - eh} width={ew * 2} height={eh * 1.2} fill={dark} opacity={0.35} />
          </g>
          <path d={smooth([[ex - ew * 1.05, ey + eh * 0.1], [ex - ew * 0.3, top], [ex + ew * 0.4, top], [ex + ew * 1.05, ey]], false)} fill="none" stroke={INK} strokeWidth={lw * 1.25} strokeLinecap="round" />
        </g>,
      );
    }
  });

  // brows
  [-1, 1].forEach((s) => {
    const inner = X(s * 0.12, browY + expr.brow * 0.07 - (expr.brow < 0 ? 0.04 * -expr.brow : 0));
    const mid = X(s * 0.3, browY - 0.03 - (expr.brow < 0 ? -0.02 * expr.brow : 0));
    const outer = X(s * 0.5, browY + (expr.brow < 0 ? 0.06 * -expr.brow : -0.01) + (kid ? 0.03 : 0));
    els.push(<path key={`b${s}`} d={smooth([inner, mid, outer], false)} fill="none" stroke={face.greySides ? '#2c2522' : '#16100c'} strokeWidth={Hh * (kid ? 0.07 : 0.085)} strokeLinecap="round" />);
  });
  if (expr.brow > 0.3 && !kid) {
    els.push(<path key="frown" d={poly([X(-0.05, browY + 0.02), X(-0.03, browY + 0.13)], false)} stroke={shade(skin, -0.5)} strokeWidth={lw * 0.6} fill="none" />);
    els.push(<path key="frown2" d={poly([X(0.05, browY + 0.02), X(0.03, browY + 0.13)], false)} stroke={shade(skin, -0.5)} strokeWidth={lw * 0.6} fill="none" />);
  }

  // nose
  const nf = turn * 0.08 * R;
  if (face.nose === 'euro') {
    els.push(<path key="nose" d={smooth([X(0.02, noseY - 0.25), X(0.12, noseY), X(0.06, noseY + 0.05), X(-0.05, noseY + 0.04)], false)} fill="none" stroke={INK} strokeWidth={lw} strokeLinecap="round" />);
  } else {
    const nw = face.nose === 'broad' ? (kid ? 0.2 : 0.25) : 0.14;
    const np = [X(-nw, noseY + 0.03), X(-nw * 0.5, noseY - 0.06), X(0, noseY - 0.04), X(nw * 0.5, noseY - 0.06), X(nw, noseY + 0.03), X(nw * 0.5, noseY + 0.1), X(0, noseY + 0.08), X(-nw * 0.5, noseY + 0.1)].map(([x, y]) => [x + nf, y] as P);
    if (!kid) els.push(<path key="bridge" d={smooth([X(-0.07, eyeY + 0.05), X(-0.1, noseY - 0.15), X(-nw * 0.8, noseY - 0.02)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.7} strokeLinecap="round" />);
    els.push(<path key="nose" d={smooth(np)} fill={shade(skin, 0.04)} stroke={INK} strokeWidth={lw * 0.85} />);
    [-1, 1].forEach((s) => {
      const [nx, ny] = X(s * nw * 0.5, noseY + 0.05);
      els.push(<ellipse key={`nn${s}`} cx={nx + nf} cy={ny} rx={R * 0.045} ry={Hh * 0.025} fill="#241208" />);
    });
  }

  // moustache
  if (face.mustache) {
    els.push(<path key="must" d={smooth([X(-0.26, mouthY - 0.08), X(-0.1, mouthY - 0.15), X(0, mouthY - 0.14), X(0.1, mouthY - 0.15), X(0.26, mouthY - 0.08), X(0.1, mouthY - 0.1), X(0, mouthY - 0.1), X(-0.1, mouthY - 0.1)])} fill={face.mustache} stroke={INK} strokeWidth={lw * 0.4} />);
  }

  // mouth
  {
    const mw = (kid ? 0.2 : 0.24) * expr.wide;
    const cy = mouthY - expr.smile * 0.06;
    const [lx, ly] = X(-mw, cy), [rx, ry] = X(mw, cy);
    const [mx, my] = X(0, mouthY);
    const o = Math.min(1, open);
    if (o > 0.06) {
      const low = my + Hh * (0.04 + o * 0.17), up = my - Hh * (0.02 + Math.max(0, expr.smile) * 0.02);
      const d = smooth([[lx, ly], [mx - R * mw * 0.5, up], [mx + R * mw * 0.5, up], [rx, ry], [mx + R * mw * 0.45, low], [mx - R * mw * 0.45, low]]);
      els.push(<path key="mouth" d={d} fill="#4a1712" stroke={INK} strokeWidth={lw} strokeLinejoin="round" />);
      els.push(<path key="teeth" d={smooth([[lx + R * 0.05, ly + 1], [mx, up + Hh * 0.02], [rx - R * 0.05, ry + 1], [mx, up + Hh * 0.05 + o * Hh * 0.02]])} fill="#f4efe6" />);
      if (o > 0.3) els.push(<ellipse key="tongue" cx={mx} cy={low - Hh * 0.04} rx={R * mw * 0.45} ry={Hh * 0.04} fill="#b4473c" />);
    } else {
      els.push(<path key="mouth" d={smooth([[lx, ly], [mx, my + Hh * (0.015 + expr.smile * 0.025)], [rx, ry]], false)} fill="none" stroke={INK} strokeWidth={lw * 1.15} strokeLinecap="round" />);
      if (!kid) els.push(<path key="lip" d={smooth([X(-mw * 0.55, mouthY + 0.07), X(0, mouthY + 0.11), X(mw * 0.55, mouthY + 0.07)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.8} strokeLinecap="round" />);
    }
    if (expr.smile > 0.4) [-1, 1].forEach((s) => els.push(<ellipse key={`ck${s}`} cx={X(s * 0.55, mouthY - 0.15)[0]} cy={X(0, mouthY - 0.15)[1]} rx={R * 0.13} ry={Hh * 0.06} fill="#c4503a" opacity={0.22} />));
  }
  if (face.jowls) els.push(<path key="chin" d={smooth([X(-0.12, 0.84), X(0, 0.87), X(0.12, 0.84)], false)} fill="none" stroke={shade(skin, -0.45)} strokeWidth={lw * 0.6} strokeLinecap="round" />);

  // glasses (heavy black frames, clear lenses)
  if (face.glasses && glassesOff < 1) {
    const go = glassesOff;
    const gy = -go * Hh * 2.2, ga = 1 - go * go;
    const g: React.ReactNode[] = [];
    [-1, 1].forEach((s) => {
      const [gx, gyy] = X(s * 0.37, eyeY - 0.01);
      const w = R * 0.52, h = Hh * 0.33;
      g.push(<rect key={`l${s}`} x={gx - w / 2} y={gyy - h / 2} width={w} height={h} rx={h * 0.22} fill={face.glasses === 'dark' ? '#1b1717' : '#dfeaf0'} fillOpacity={face.glasses === 'dark' ? 1 : 0.16} stroke="#0f0d0c" strokeWidth={lw * (face.glasses === 'thin' ? 1.1 : 2.2)} />);
      if (face.glasses !== 'thin') g.push(<path key={`t${s}`} d={poly([[gx - w / 2 + 2, gyy - h / 2], [gx + w / 2 - 2, gyy - h / 2]], false)} stroke="#0f0d0c" strokeWidth={lw * 3} strokeLinecap="round" />);
      g.push(<path key={`gl${s}`} d={poly([[gx - s * w * 0.25, gyy - h * 0.15], [gx - s * w * 0.05, gyy - h * 0.32]], false)} stroke="#fff" strokeOpacity={0.6} strokeWidth={lw * 0.9} strokeLinecap="round" />);
      if (go < 0.2) g.push(<path key={`a${s}`} d={poly([[gx + s * w / 2, gyy - h * 0.3], [s * R * 0.98 - turn * 0.18 * R, -Hh * 0.04]], false)} stroke="#0f0d0c" strokeWidth={lw * 1.6} />);
    });
    g.push(<path key="br" d={smooth([X(-0.12, eyeY - 0.06), X(0, eyeY - 0.09), X(0.12, eyeY - 0.06)], false)} stroke="#0f0d0c" strokeWidth={lw * 1.8} fill="none" />);
    els.push(<g key="glasses" opacity={ga} transform={`translate(${go * R * 0.6} ${gy}) rotate(${go * -18})`}>{g}</g>);
  }

  // hats
  if (face.hat === 'toque' && hatOff < 1) els.push(<Toque key="toque" R={R} Hh={Hh} lw={lw} off={hatOff} fx={fx * 0.3} uid={uid} />);
  if (face.hat === 'kepi' && hatOff < 1) {
    const c = face.hatCol ?? '#6b6a3e', by = -Hh * 0.55;
    els.push(
      <g key="kepi" transform={`translate(${fx * 0.25 + hatOff * R * 0.8} ${-hatOff * Hh * 2.4}) rotate(${hatOff * 20})`} opacity={1 - hatOff * hatOff}>
        <path d={smooth([[-R * 0.98, by], [-R * 0.9, by - Hh * 0.7], [0, by - Hh * 0.8], [R * 0.9, by - Hh * 0.7], [R * 0.98, by], [0, by + Hh * 0.06]])} fill={c} stroke={INK} strokeWidth={lw} />
        <path d={poly([[-R * 1.0, by - Hh * 0.02], [R * 1.0, by - Hh * 0.02], [R * 0.98, by - Hh * 0.18], [-R * 0.98, by - Hh * 0.18]])} fill={shade(c, -0.3)} stroke={INK} strokeWidth={lw * 0.8} />
        <path d={smooth([[-R * 0.95 + fx * 0.3, by + Hh * 0.02], [fx * 0.5, by + Hh * 0.2], [R * 0.95 + fx * 0.3, by + Hh * 0.02]], false)} fill="none" stroke="#1b1612" strokeWidth={lw * 3.2} strokeLinecap="round" />
        <circle cx={fx * 0.3} cy={by - Hh * 0.42} r={R * 0.11} fill="#d9b24a" stroke={INK} strokeWidth={lw * 0.6} />
      </g>,
    );
  }
  if (face.hat === 'headwrap') {
    const c = face.hatCol ?? '#e2a136';
    els.push(
      <g key="wrap">
        <path d={smooth([[-R * 1.05, -Hh * 0.15], [-R * 1.15, -Hh * 0.9], [-R * 0.3, -Hh * 1.65], [R * 0.85, -Hh * 1.5], [R * 1.15, -Hh * 0.85], [R * 1.05, -Hh * 0.15], [fx, -Hh * 0.5]])} fill={c} stroke={INK} strokeWidth={lw} />
        {[0, 1, 2].map((k) => <path key={k} d={smooth([[-R * 0.98, -Hh * (0.55 + k * 0.3)], [-R * 0.2, -Hh * (0.85 + k * 0.3)], [R * 0.95, -Hh * (0.7 + k * 0.25)]], false)} fill="none" stroke={shade(c, -0.3)} strokeWidth={lw * 0.9} />)}
        <path d={smooth([[R * 0.3, -Hh * 1.45], [R * 0.75, -Hh * 1.8], [R * 1.05, -Hh * 1.5], [R * 0.7, -Hh * 1.3]])} fill={shade(c, 0.1)} stroke={INK} strokeWidth={lw} />
      </g>,
    );
  }
  return <g>{els}</g>;
};

/** Tall leopard-skin toque with rosettes (from reference photos). */
const Toque: React.FC<{R: number; Hh: number; lw: number; off: number; fx: number; uid: string}> = ({R, Hh, lw, off, fx, uid}) => {
  const by = -Hh * 0.5, w = R * 2.02, h = Hh * 1.22, tw = w * 1.06;
  const pts: P[] = [[-w / 2, by + h * 0.04], [-tw / 2, by - h * 0.9], [-tw * 0.42, by - h * 0.99], [0, by - h * 1.02], [tw * 0.42, by - h * 0.99], [tw / 2, by - h * 0.9], [w / 2, by + h * 0.04], [0, by + h * 0.1]];
  const d = smooth(pts, true, 0.4);
  const id = `tq-${uid}`;
  const ros: React.ReactNode[] = [];
  let n = 0;
  for (let j = 0; j < 5; j++)
    for (let i = 0; i < 7; i++) {
      n++;
      const x = -tw * 0.58 + (i + 0.5 * (j % 2)) * (tw * 1.16) / 6 + (rand(n) - 0.5) * w * 0.07;
      const y = by + h * 0.06 - (j * h * 1.08) / 4 + (rand(n + 50) - 0.5) * h * 0.08;
      const r = w * (0.07 + rand(n + 99) * 0.02);
      const k = 3 + Math.floor(rand(n + 7) * 2), a0 = rand(n + 3) * 6.28;
      const arcs: string[] = [];
      for (let q = 0; q < k; q++) {
        const a = a0 + (q * 6.283) / k, b = a + (6.283 / k) * 0.6;
        arcs.push(`M${x + Math.cos(a) * r},${y + Math.sin(a) * r * 0.8} A${r},${r * 0.8} 0 0 1 ${x + Math.cos(b) * r},${y + Math.sin(b) * r * 0.8}`);
      }
      ros.push(<g key={n}><ellipse cx={x} cy={y} rx={r * 0.72} ry={r * 0.56} fill="#b17733" /><path d={arcs.join(' ')} fill="none" stroke="#2a190d" strokeWidth={r * 0.34} strokeLinecap="round" /></g>);
    }
  return (
    <g transform={`translate(${fx + off * R * 0.8} ${-off * Hh * 2.6}) rotate(${off * 22})`} opacity={1 - off * off}>
      <defs><clipPath id={id}><path d={d} /></clipPath></defs>
      <path d={d} fill="#d6a95e" />
      <g clipPath={`url(#${id})`}>
        {ros}
        <rect x={w * 0.2} y={by - h * 1.2} width={w * 0.6} height={h * 1.4} fill="#6a4318" opacity={0.3} />
        <ellipse cx={-w * 0.1} cy={by - h * 0.95} rx={w * 0.32} ry={h * 0.07} fill="#f6e2b4" opacity={0.6} />
      </g>
      <path d={d} fill="none" stroke={INK} strokeWidth={lw * 1.1} />
      <path d={smooth([[-tw * 0.47, by - h * 0.88], [0, by - h * 0.8], [tw * 0.47, by - h * 0.88]], false)} fill="none" stroke="#8a5a24" strokeWidth={lw * 0.7} opacity={0.8} />
    </g>
  );
};
