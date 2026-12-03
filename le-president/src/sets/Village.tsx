import React from 'react';
import {Layer} from '../engine/Camera';
import {INK, smooth, shade} from '../engine/svg';
import {rand} from '../engine/math';
import {Cloud, Palm, RoundHut, SquareHut, Tufts} from './elements';

const Pirogue: React.FC<{x: number; y: number; t: number}> = ({x, y, t}) => {
  const b = Math.sin(t * 2) * 3;
  return (
    <g transform={`translate(${x} ${y + b})`}>
      <path d="M-90,0 Q0,22 90,0 L80,-10 L-80,-10Z" fill="#5a3a22" stroke={INK} strokeWidth={3} />
      <circle cx={10} cy={-48} r={11} fill="#4a2c1a" stroke={INK} strokeWidth={2.5} />
      <path d="M2,-38 L18,-38 L20,-10 L0,-10Z" fill="#e8e0cc" stroke={INK} strokeWidth={2.5} />
      <path d={`M16,-30 L${50 + Math.sin(t * 2.4) * 10},${12}`} stroke="#3a2614" strokeWidth={4} />
    </g>
  );
};

const MangoTree: React.FC<{x: number; y: number; s: number; t: number}> = ({x, y, s, t}) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-28,0 Q-20,-120 -40,-220 L-10,-230 Q5,-140 30,-230 L50,-220 Q20,-120 28,0Z" fill="#6a4a2e" stroke={INK} strokeWidth={4 / s} />
    {[[-120, -300, 120], [40, -340, 140], [150, -270, 110], [-30, -420, 120], [-170, -220, 90], [120, -190, 90]].map(([cx, cy, r], i) => (
      <circle key={i} cx={cx + Math.sin(t + i) * 3} cy={cy} r={r} fill={i % 2 ? '#3e7a34' : '#4b8a3c'} stroke={INK} strokeWidth={4 / s} />
    ))}
    {[[-60, -280], [80, -300], [-120, -230], [130, -230], [10, -380]].map(([cx, cy], i) => <circle key={`m${i}`} cx={cx} cy={cy} r={11} fill="#e9a63a" stroke={INK} strokeWidth={2.5 / s} />)}
    <ellipse cx={-30} cy={-380} rx={80} ry={30} fill="#fff" opacity={0.1} />
  </g>
);

const Chicken: React.FC<{x: number; y: number; t: number; seed: number}> = ({x, y, t, seed}) => {
  const peck = Math.max(0, Math.sin(t * 3 + seed * 2)) * 10;
  const wx = Math.sin(t * 0.7 + seed) * 30;
  return (
    <g transform={`translate(${x + wx} ${y})`}>
      <ellipse cx={0} cy={-22} rx={24} ry={18} fill="#f4eee0" stroke={INK} strokeWidth={3} />
      <path d="M-22,-30 L-36,-44 L-30,-22Z" fill="#e8dfc8" stroke={INK} strokeWidth={3} />
      <circle cx={18} cy={-40 + peck} r={10} fill="#f4eee0" stroke={INK} strokeWidth={3} />
      <path d={`M26,${-42 + peck} L36,${-38 + peck} L26,${-35 + peck}Z`} fill="#e8a030" />
      <path d={`M14,${-50 + peck} q4,-8 8,0`} fill="#d23a2a" />
      <path d="M-4,-5 L-4,4 M6,-5 L6,4" stroke="#e8a030" strokeWidth={3} />
    </g>
  );
};

/** Lisala, on the Congo river, 1930s. World ~ x -500..3400 at the character plane. */
export const Village: React.FC<{t: number; children?: React.ReactNode}> = ({t, children}) => (
  <>
    <Layer depth={0.04}>
      <defs>
        <linearGradient id="vsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7fb6d6" /><stop offset="0.55" stopColor="#cfe0d6" /><stop offset="1" stopColor="#f6dcae" /></linearGradient>
        <radialGradient id="vsun"><stop offset="0" stopColor="#fff6d6" stopOpacity="1" /><stop offset="0.25" stopColor="#ffe6a6" stopOpacity="0.8" /><stop offset="1" stopColor="#ffe6a6" stopOpacity="0" /></radialGradient>
      </defs>
      <rect x={-800} y={-400} width={3600} height={1300} fill="url(#vsky)" />
      <circle cx={1350} cy={300} r={260} fill="url(#vsun)" />
      <circle cx={1350} cy={300} r={60} fill="#fff8e0" />
    </Layer>
    <Layer depth={0.12}>
      {[0, 1, 2, 3, 4].map((i) => <Cloud key={i} x={((i * 620 + t * 14) % 3200) - 700} y={110 + (i % 3) * 70} s={0.8 + (i % 2) * 0.5} />)}
    </Layer>
    <Layer depth={0.25}>
      <path d={smooth([[-900, 560], [-300, 440], [300, 500], [800, 420], [1300, 490], [1900, 410], [2600, 480], [3200, 430], [3200, 700], [-900, 700]])} fill="#8fa98a" stroke={INK} strokeWidth={3} strokeOpacity={0.4} />
      <path d={smooth([[-900, 600], [-100, 520], [600, 570], [1200, 510], [1800, 560], [2600, 515], [3300, 560], [3300, 700], [-900, 700]])} fill="#6f9466" stroke={INK} strokeWidth={3} strokeOpacity={0.5} />
    </Layer>
    <Layer depth={0.42}>
      <rect x={-1200} y={575} width={4800} height={170} fill="#5f9aa6" />
      <rect x={-1200} y={575} width={4800} height={14} fill="#4a7f88" />
      {Array.from({length: 40}).map((_, i) => {
        const x = ((rand(i) * 4800 + t * 25 * (0.5 + rand(i + 3))) % 4800) - 1200, y = 600 + rand(i + 7) * 130;
        return <path key={i} d={`M${x},${y} l${40 + rand(i + 1) * 50},0`} stroke="#d8eef0" strokeWidth={3} strokeLinecap="round" opacity={0.5 + 0.4 * Math.sin(t * 3 + i)} />;
      })}
      {Array.from({length: 26}).map((_, i) => <circle key={`b${i}`} cx={-1100 + i * 190} cy={578} r={40 + rand(i + 20) * 30} fill={i % 2 ? '#4f7f46' : '#5c8c4e'} stroke={INK} strokeWidth={3} strokeOpacity={0.6} />)}
      <Pirogue x={200 + t * 30} y={665} t={t} />
      <Pirogue x={1900 - t * 22} y={700} t={t + 1} />
    </Layer>
    <Layer depth={0.7}>
      <rect x={-1500} y={735} width={5600} height={400} fill="#c99a5a" />
      <path d={smooth([[-1500, 742], [0, 730], [1500, 745], [4100, 735]], false)} fill="none" stroke="#7a8a3a" strokeWidth={22} />
      <RoundHut x={-200} y={790} s={0.55} />
      <SquareHut x={420} y={795} s={0.5} />
      <Palm x={700} y={800} h={330} t={t} seed={2} lean={-0.1} />
      <RoundHut x={1180} y={790} s={0.5} wall="#a96a36" />
      <RoundHut x={1420} y={800} s={0.6} />
      <Palm x={1650} y={800} h={360} t={t} seed={5} />
      <SquareHut x={2150} y={800} s={0.55} wall="#b67d48" />
      <Palm x={2500} y={800} h={300} t={t} seed={7} lean={-0.15} />
      <RoundHut x={2850} y={795} s={0.5} />
      <Tufts x0={-1400} x1={4000} y={800} n={60} seed={3} col="#7d9a46" h={22} t={t} />
    </Layer>
    <Layer depth={1}>
      <rect x={-1200} y={800} width={5200} height={500} fill="#d6a76a" />
      <path d={smooth([[-1200, 905], [400, 880], [1400, 900], [2600, 885], [4000, 900], [4000, 1010], [2600, 1000], [1400, 1020], [400, 1000], [-1200, 1015]])} fill="#e7c08a" />
      {Array.from({length: 30}).map((_, i) => <ellipse key={i} cx={-1100 + rand(i + 60) * 5000} cy={830 + rand(i + 61) * 240} rx={6 + rand(i) * 8} ry={3 + rand(i) * 3} fill="#a87a48" opacity={0.6} />)}
      <SquareHut x={-60} y={850} s={0.85} />
      <MangoTree x={560} y={850} s={0.95} t={t} />
      <RoundHut x={1650} y={845} s={0.85} wall="#ad6e3a" roof="#c49a50" />
      <Palm x={2150} y={860} h={520} t={t} seed={9} lean={0.1} />
      <RoundHut x={2700} y={850} s={0.9} />
      <path d="M3050,860 L3500,860" stroke={INK} strokeWidth={4} />
      {Array.from({length: 10}).map((_, i) => <rect key={`f${i}`} x={3050 + i * 48} y={800} width={10} height={70} fill="#8a6a42" stroke={INK} strokeWidth={2.5} />)}
      <Chicken x={1250} y={930} t={t} seed={1} />
      <Chicken x={1340} y={960} t={t} seed={2} />
      <Chicken x={2420} y={940} t={t} seed={3} />
      {/* cooking fire */}
      <g transform="translate(1080 905)">
        {[0, 1, 2].map((k) => <path key={k} d={`M${-40 + k * 30},10 L${-20 + k * 10},-8`} stroke="#5a3a22" strokeWidth={10} strokeLinecap="round" />)}
        <path d={`M-22,0 Q-30,-40 ${-4 + Math.sin(t * 9) * 5},-70 Q10,-40 22,0Z`} fill="#f0902a" stroke={INK} strokeWidth={3} />
        <path d={`M-10,0 Q-12,-24 ${-2 + Math.sin(t * 11) * 4},-42 Q6,-22 10,0Z`} fill="#fbd24a" />
        {[0, 1, 2].map((k) => { const u = (t * 0.6 + k / 3) % 1; return <circle key={`s${k}`} cx={Math.sin(u * 6 + k) * 20} cy={-80 - u * 260} r={14 + u * 30} fill="#efe6da" opacity={0.5 * (1 - u)} />; })}
      </g>
      {children}
    </Layer>
    <Layer depth={1.4}>
      <Tufts x0={-1500} x1={4600} y={1120} n={45} seed={8} col="#5f8a34" h={70} t={t} />
      {[-700, 3900].map((x, i) => (
        <g key={i} transform={`translate(${x} 1150) rotate(${Math.sin(t * 1.3 + i) * 2})`}>
          {[-50, -20, 20, 55].map((a, k) => <path key={k} d={smooth([[0, 0], [Math.sin(a / 57) * 160 - 30, -260 - k * 20], [Math.sin(a / 57) * 320, -420 + k * 40], [Math.sin(a / 57) * 160 + 30, -250 - k * 20]])} fill={k % 2 ? '#3d7a36' : '#4e8c40'} stroke={INK} strokeWidth={5} />)}
        </g>
      ))}
    </Layer>
  </>
);

export const VILLAGE_GROUND = 940;
export const shadeGround = shade('#d6a76a', -0.1);
