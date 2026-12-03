import React from 'react';
import {Layer} from '../engine/Camera';
import {INK, smooth, poly, shade} from '../engine/svg';
import {ZaireFlag, Palm} from './elements';
import {Head, EXPR} from '../characters/Head';
import {MOBUTU_OLD} from '../characters/models';

const WALL = '#7a2e22', WALL2 = '#5e2018', GOLD = '#d4a44a';

const Window: React.FC<{x: number; t: number; id: string}> = ({x, t, id}) => {
  const w = 250, top = 150, bot = 690;
  const d = `M${x - w / 2},${bot} L${x - w / 2},${top + w / 2} A${w / 2},${w / 2} 0 0 1 ${x + w / 2},${top + w / 2} L${x + w / 2},${bot} Z`;
  return (
    <g>
      <path d={d} fill={GOLD} stroke={INK} strokeWidth={5} transform={`translate(${x} ${(top + bot) / 2}) scale(1.12 1.05) translate(${-x} ${-(top + bot) / 2})`} />
      <defs>
        <clipPath id={id}><path d={d} /></clipPath>
        <linearGradient id={`${id}g`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#f0905a" /><stop offset="0.6" stopColor="#f8c27a" /><stop offset="1" stopColor="#ffe2a8" />
        </linearGradient>
      </defs>
      <g clipPath={`url(#${id})`}>
        <rect x={x - w} y={top - 10} width={w * 2} height={bot - top + 20} fill={`url(#${id}g)`} />
        <circle cx={x + 30} cy={560} r={70} fill="#fff1c8" opacity={0.9} />
        <path d={`M${x - w},620 Q${x},590 ${x + w},630 L${x + w},${bot} L${x - w},${bot}Z`} fill="#6b4a5a" />
        <Palm x={x - 70} y={700} h={260} t={t} seed={x} lw={3} />
      </g>
      <path d={d} fill="none" stroke={INK} strokeWidth={5} />
      <path d={poly([[x, top], [x, bot]], false)} stroke={shade(GOLD, -0.2)} strokeWidth={10} />
      <path d={poly([[x - w / 2, 430], [x + w / 2, 430]], false)} stroke={shade(GOLD, -0.2)} strokeWidth={10} />
      <rect x={x - w / 2 - 30} y={bot} width={w + 60} height={26} fill={GOLD} stroke={INK} strokeWidth={4} />
    </g>
  );
};

const Curtain: React.FC<{x: number; side: number; t: number}> = ({x, side, t}) => {
  const sw = Math.sin(t * 0.9 + x) * 6;
  return (
    <g>
      <path d={smooth([[x - 90, 90], [x + 90, 90], [x + 60 + sw, 420], [x + 80 + side * 20, 780], [x - 70 + side * 10, 790], [x - 60, 420]])} fill="#8e1f22" stroke={INK} strokeWidth={5} />
      {[-40, 0, 40].map((k) => <path key={k} d={smooth([[x + k, 100], [x + k * 0.8 + sw * 0.6, 420], [x + k + side * 10, 770]], false)} fill="none" stroke="#5c1214" strokeWidth={5} />)}
      <path d={smooth([[x - 70, 430], [x + 75, 420], [x + 70, 450], [x - 65, 462]])} fill={GOLD} stroke={INK} strokeWidth={4} />
    </g>
  );
};

/** Presidential palace hall (multi-layer). World ~ x -300..2220 */
export const Palace: React.FC<{t: number; children?: React.ReactNode; fg?: boolean}> = ({t, children, fg = true}) => (
  <>
    <Layer depth={0.55}>
      <defs>
        <linearGradient id="pwall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={WALL2} /><stop offset="1" stopColor={WALL} /></linearGradient>
        <radialGradient id="pglow" cx="0.5" cy="0.45" r="0.6"><stop offset="0" stopColor="#ffcf80" stopOpacity="0.35" /><stop offset="1" stopColor="#ffcf80" stopOpacity="0" /></radialGradient>
      </defs>
      <rect x={-700} y={-300} width={3320} height={1100} fill="url(#pwall)" />
      {Array.from({length: 26}).map((_, i) => <path key={i} d={`M${-700 + i * 130},-300 L${-700 + i * 130},780`} stroke="#000" strokeOpacity={0.06} strokeWidth={30} />)}
      <rect x={-700} y={-300} width={3320} height={90} fill="#4a160f" />
      <rect x={-700} y={-215} width={3320} height={22} fill={GOLD} stroke={INK} strokeWidth={4} />
      <Window x={330} t={t} id="w1" />
      <Window x={1590} t={t} id="w2" />
      {/* portrait */}
      <rect x={790} y={120} width={340} height={430} fill={GOLD} stroke={INK} strokeWidth={6} />
      <rect x={815} y={145} width={290} height={380} fill="#9fb0a8" stroke={INK} strokeWidth={4} />
      <svg x={815} y={145} width={290} height={380} viewBox="-145 -230 290 380" overflow="hidden">
        <path d="M-150,150 L-130,40 Q0,0 130,40 L150,150Z" fill="#6c7682" stroke={INK} strokeWidth={4} />
        <path d="M-30,60 L0,120 L30,60Z" fill="#c8c6c0" stroke={INK} strokeWidth={3} />
        <rect x={-25} y={20} width={50} height={40} fill="#432617" />
        <g transform="translate(0 -40)">
          <Head face={MOBUTU_OLD.face} R={78} Hh={96} expr={EXPR.stern} look={0.2} turn={0.15} blink={0} mouth={0} lw={3.5} uid="portrait" />
        </g>
      </svg>
      <ZaireFlag x={600} y={150} w={140} t={t} />
      <ZaireFlag x={1330} y={150} w={140} t={t + 1} />
      {/* wainscot */}
      <rect x={-700} y={700} width={3320} height={100} fill="#4a1d14" stroke={INK} strokeWidth={4} />
      {Array.from({length: 22}).map((_, i) => <rect key={i} x={-680 + i * 155} y={715} width={130} height={70} fill="none" stroke={GOLD} strokeOpacity={0.6} strokeWidth={3} />)}
      {/* chandelier */}
      <g transform={`rotate(${Math.sin(t * 0.8) * 1.2} 960 -200)`}>
        <path d="M960,-200 L960,40" stroke={GOLD} strokeWidth={5} />
        <path d="M840,60 Q960,120 1080,60" fill="none" stroke={GOLD} strokeWidth={8} />
        {[-1, -0.5, 0, 0.5, 1].map((k) => <g key={k}><circle cx={960 + k * 120} cy={60 + (1 - k * k) * 30} r={12} fill="#fff3c4" /><circle cx={960 + k * 120} cy={60 + (1 - k * k) * 30} r={40} fill="#ffdd88" opacity={0.25 + 0.05 * Math.sin(t * 7 + k * 3)} /></g>)}
      </g>
      <rect x={-700} y={-300} width={3320} height={1100} fill="url(#pglow)" />
    </Layer>
    <Layer depth={0.8}>
      {/* floor */}
      <rect x={-900} y={780} width={3720} height={700} fill="#c8b58e" />
      {Array.from({length: 9}).map((_, j) => {
        const y = 780 + Math.pow(j / 8, 1.8) * 620;
        return <path key={`h${j}`} d={`M-900,${y} L2820,${y}`} stroke="#8d7a58" strokeWidth={2 + j * 0.5} />;
      })}
      {Array.from({length: 31}).map((_, i) => {
        const xb = -900 + i * 124;
        return <path key={`v${i}`} d={`M${960 + (xb - 960) * 0.25},780 L${xb + (xb - 960) * 0.9},1480`} stroke="#8d7a58" strokeWidth={3} />;
      })}
      <path d="M840,780 L1080,780 L1400,1480 L520,1480Z" fill="#9b1e22" stroke={INK} strokeWidth={4} />
      <path d="M860,780 L1060,780 L1360,1480 L560,1480Z" fill="none" stroke={GOLD} strokeWidth={5} />
      <rect x={-900} y={780} width={3720} height={90} fill="#000" opacity={0.12} />
      {/* light rays */}
      {[330, 1590].map((x) => <path key={x} d={`M${x - 120},300 L${x + 120},300 L${x + 420},1400 L${x - 80},1400Z`} fill="#ffd590" opacity={0.13} />)}
    </Layer>
    <Layer depth={1}>{children}</Layer>
    {fg && (
      <Layer depth={1.3}>
        <rect x={-260} y={-300} width={190} height={1700} fill="#3a120d" stroke={INK} strokeWidth={6} />
        <rect x={-220} y={-300} width={40} height={1700} fill={GOLD} opacity={0.35} />
        <rect x={2000} y={-300} width={190} height={1700} fill="#3a120d" stroke={INK} strokeWidth={6} />
        <rect x={2040} y={-300} width={40} height={1700} fill={GOLD} opacity={0.35} />
        <Curtain x={-30} side={1} t={t} />
        <Curtain x={1950} side={-1} t={t} />
      </Layer>
    )}
  </>
);

/** Mahogany desk + leopard armchair (character plane props) */
export const Desk: React.FC<{x: number; y: number; s?: number}> = ({x, y, s = 1}) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-330,-210 L330,-210 L360,-180 L-360,-180Z" fill="#7a3a1e" stroke={INK} strokeWidth={5} />
    <rect x={-340} y={-180} width={680} height={180} fill="#5a2814" stroke={INK} strokeWidth={5} />
    <rect x={-300} y={-150} width={170} height={120} fill="none" stroke={GOLD} strokeWidth={4} />
    <rect x={130} y={-150} width={170} height={120} fill="none" stroke={GOLD} strokeWidth={4} />
    <rect x={-60} y={-160} width={120} height={60} rx={10} fill="none" stroke={GOLD} strokeWidth={4} />
    <rect x={-250} y={-250} width={140} height={34} fill="#f3eee2" stroke={INK} strokeWidth={3} transform="rotate(-4 -180 -233)" />
    <rect x={160} y={-262} width={90} height={42} rx={8} fill="#1d1a19" stroke={INK} strokeWidth={4} />
    <path d="M170,-262 Q205,-300 240,-262" fill="none" stroke="#1d1a19" strokeWidth={12} />
    <path d="M40,-210 L40,-300" stroke={GOLD} strokeWidth={6} />
    <path d="M0,-300 L80,-300 L60,-350 L20,-350Z" fill="#2f6a3a" stroke={INK} strokeWidth={4} />
  </g>
);
