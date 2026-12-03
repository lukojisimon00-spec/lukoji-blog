import React from 'react';
import {INK, P, smooth, poly, shade} from '../engine/svg';
import {rand} from '../engine/math';

export const Cloud: React.FC<{x: number; y: number; s: number; o?: number}> = ({x, y, s, o = 0.95}) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} opacity={o}>
    <path d="M-120,20 C-140,-10 -100,-40 -70,-30 C-60,-70 0,-80 20,-45 C40,-75 100,-65 105,-25 C140,-30 160,10 130,25 Z" fill="#fff8ec" />
    <path d="M-120,20 C-60,32 60,34 130,25" fill="none" stroke="#e9d3b4" strokeWidth={6} />
  </g>
);

export const Palm: React.FC<{x: number; y: number; h: number; t: number; seed?: number; lean?: number; lw?: number}> = ({x, y, h, t, seed = 0, lean = 0.12, lw = 4}) => {
  const sway = Math.sin(t * 1.1 + seed) * 0.03;
  const top: P = [x + h * (lean + sway), y - h];
  const trunk: P[] = [[x, y], [x + h * lean * 0.3, y - h * 0.4], [x + h * (lean * 0.75 + sway * 0.5), y - h * 0.75], top];
  const fronds: React.ReactNode[] = [];
  for (let i = 0; i < 8; i++) {
    const a = -Math.PI / 2 + (i - 3.5) * 0.42 + Math.sin(t * 1.6 + i + seed) * 0.05;
    const L = h * (0.42 + rand(i + seed) * 0.12);
    const tip: P = [top[0] + Math.cos(a) * L, top[1] + Math.sin(a) * L * 0.55 + L * 0.35];
    const mid: P = [top[0] + Math.cos(a) * L * 0.55, top[1] + Math.sin(a) * L * 0.55 - L * 0.08];
    const nx = -Math.sin(a) * L * 0.09, ny = Math.cos(a) * L * 0.09;
    fronds.push(<path key={i} d={smooth([top, [mid[0] + nx, mid[1] + ny], tip, [mid[0] - nx, mid[1] - ny]])} fill={i % 2 ? '#3f7a3a' : '#4d8c42'} stroke={INK} strokeWidth={lw} strokeLinejoin="round" />);
    fronds.push(<path key={`r${i}`} d={smooth([top, mid, tip], false)} fill="none" stroke="#2c5a2a" strokeWidth={lw * 0.6} />);
  }
  return (
    <g>
      <path d={smooth(trunk, false)} fill="none" stroke={INK} strokeWidth={h * 0.06 + lw * 2} strokeLinecap="round" />
      <path d={smooth(trunk, false)} fill="none" stroke="#8a6a46" strokeWidth={h * 0.06} strokeLinecap="round" />
      {[0.15, 0.3, 0.45, 0.6, 0.75].map((k) => {
        const px = x + h * lean * k * 0.9, py = y - h * k;
        return <path key={k} d={poly([[px - h * 0.03, py], [px + h * 0.03, py - 4]], false)} stroke="#5e4630" strokeWidth={lw * 0.8} />;
      })}
      {fronds}
      <circle cx={top[0] - 8} cy={top[1] + 10} r={h * 0.025} fill="#6a4a2a" stroke={INK} strokeWidth={lw * 0.6} />
      <circle cx={top[0] + 8} cy={top[1] + 12} r={h * 0.025} fill="#6a4a2a" stroke={INK} strokeWidth={lw * 0.6} />
    </g>
  );
};

export const RoundHut: React.FC<{x: number; y: number; s: number; wall?: string; roof?: string; lw?: number}> = ({x, y, s, wall = '#b9773f', roof = '#c9a256', lw = 4}) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-110,0 L-105,-120 Q0,-135 105,-120 L110,0 Q0,12 -110,0Z" fill={wall} stroke={INK} strokeWidth={lw / s} />
    <path d="M-110,0 L-105,-120 Q-40,-128 -30,-125 L-36,4 Z" fill="#000" opacity={0.1} />
    <path d="M60,-122 L105,-120 L110,0 L64,6Z" fill="#000" opacity={0.18} />
    <path d="M-28,4 L-28,-70 Q0,-92 28,-70 L28,4Z" fill="#3a2214" stroke={INK} strokeWidth={lw / s} />
    <path d="M-150,-105 L0,-285 L150,-105 Q0,-80 -150,-105Z" fill={roof} stroke={INK} strokeWidth={lw / s} />
    {[-120, -80, -40, 0, 40, 80, 120].map((k) => <path key={k} d={`M${k * 0.15},-270 L${k},-98`} stroke={shade(roof, -0.25)} strokeWidth={3 / s} />)}
    <path d="M-150,-105 Q0,-80 150,-105 L140,-92 Q0,-68 -140,-92Z" fill={shade(roof, -0.2)} stroke={INK} strokeWidth={lw * 0.7 / s} />
    <path d="M40,-260 L150,-105 Q100,-96 70,-94Z" fill="#000" opacity={0.15} />
  </g>
);

export const SquareHut: React.FC<{x: number; y: number; s: number; wall?: string; roof?: string; lw?: number}> = ({x, y, s, wall = '#c48b52', roof = '#b79348', lw = 4}) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x={-160} y={-140} width={320} height={140} fill={wall} stroke={INK} strokeWidth={lw / s} />
    {Array.from({length: 6}).map((_, j) => <path key={j} d={`M-160,${-120 + j * 22} L160,${-120 + j * 22}`} stroke={shade(wall, -0.15)} strokeWidth={2 / s} />)}
    <rect x={90} y={-140} width={70} height={140} fill="#000" opacity={0.15} />
    <rect x={-40} y={-95} width={70} height={95} fill="#3a2214" stroke={INK} strokeWidth={lw / s} />
    <rect x={70} y={-100} width={50} height={40} fill="#2a1a10" stroke={INK} strokeWidth={lw / s} />
    <path d="M-200,-125 L-110,-250 L110,-250 L200,-125 Z" fill={roof} stroke={INK} strokeWidth={lw / s} />
    {Array.from({length: 13}).map((_, k) => <path key={k} d={`M${-190 + k * 32},-128 L${-105 + k * 18},-248`} stroke={shade(roof, -0.25)} strokeWidth={3 / s} />)}
    <path d="M110,-250 L200,-125 L140,-125Z" fill="#000" opacity={0.15} />
  </g>
);

export const Tufts: React.FC<{x0: number; x1: number; y: number; n: number; seed?: number; col?: string; h?: number; t?: number}> = ({x0, x1, y, n, seed = 0, col = '#6e8f3a', h = 30, t = 0}) => (
  <g>
    {Array.from({length: n}).map((_, i) => {
      const x = x0 + rand(i + seed) * (x1 - x0), hh = h * (0.6 + rand(i + seed + 40) * 0.8);
      const sw = Math.sin(t * 2 + i) * hh * 0.08;
      return <path key={i} d={`M${x - hh * 0.4},${y} Q${x - hh * 0.2},${y - hh * 0.6} ${x - hh * 0.35 + sw},${y - hh} Q${x},${y - hh * 0.4} ${x + sw},${y - hh * 1.2} Q${x + hh * 0.15},${y - hh * 0.4} ${x + hh * 0.4 + sw},${y - hh * 0.9} Q${x + hh * 0.25},${y - hh * 0.4} ${x + hh * 0.4},${y} Z`} fill={col} stroke={INK} strokeWidth={2.5} strokeLinejoin="round" />;
    })}
  </g>
);

/** Zaïre flag (1971-1997): green field, yellow disc, arm holding a flaming torch */
export const ZaireFlag: React.FC<{x: number; y: number; w: number; t: number; pole?: boolean}> = ({x, y, w, t, pole = true}) => {
  const h = w * 0.66;
  const wv = (u: number) => Math.sin(t * 3 + u * 5) * w * 0.03 * u;
  const top: P[] = [], bot: P[] = [];
  for (let i = 0; i <= 8; i++) { const u = i / 8; top.push([x + u * w, y + wv(u)]); bot.push([x + u * w, y + h + wv(u)]); }
  const d = poly([...top, ...bot.reverse()]);
  const cx = x + w * 0.5, cy = y + h * 0.5 + wv(0.5);
  return (
    <g>
      {pole && <rect x={x - 10} y={y - 30} width={10} height={h * 3.6} fill="#c9a24a" stroke={INK} strokeWidth={3} />}
      {pole && <circle cx={x - 5} cy={y - 34} r={10} fill="#e0b850" stroke={INK} strokeWidth={3} />}
      <path d={d} fill="#1f8a43" stroke={INK} strokeWidth={3} />
      <circle cx={cx} cy={cy} r={h * 0.3} fill="#f3c63a" stroke={INK} strokeWidth={2} />
      <path d={`M${cx - h * 0.05},${cy + h * 0.25} L${cx + h * 0.02},${cy - h * 0.02}`} stroke="#5a3420" strokeWidth={h * 0.07} strokeLinecap="round" />
      <path d={`M${cx + h * 0.02},${cy - h * 0.02} L${cx + h * 0.06},${cy - h * 0.12}`} stroke="#3a2a1a" strokeWidth={h * 0.05} strokeLinecap="round" />
      <path d={`M${cx + h * 0.06},${cy - h * 0.12} q${-h * 0.06},${-h * 0.08} ${h * 0.02},${-h * 0.17} q${h * 0.02},${h * 0.1} ${h * 0.05},${h * 0.1} q${-h * 0.0},${h * 0.06} ${-h * 0.07},${h * 0.07}Z`} fill="#d83a22" />
    </g>
  );
};
