import React from 'react';
import {INK} from '../engine/svg';
import {Desk} from './Palace';

/** Cooking pot over a fire, with a stirring spoon and steam */
export const Pot: React.FC<{x: number; y: number; t: number; stir?: number}> = ({x, y, t, stir = 1}) => {
  const st = Math.sin(t * 5.5) * stir;
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M-70,-40 Q-80,30 0,40 Q80,30 70,-40Z" fill="#2a2522" stroke={INK} strokeWidth={5} />
      <ellipse cx={0} cy={-40} rx={72} ry={16} fill="#8a5a2a" stroke={INK} strokeWidth={5} />
      <path d={`M${10 + st * 25},-46 L${40 + st * 30},-150`} stroke="#6a4a2a" strokeWidth={9} strokeLinecap="round" />
      {[0, 1, 2].map((k) => { const u = (t * 0.5 + k / 3) % 1; return <circle key={k} cx={Math.sin(u * 5 + k) * 25} cy={-70 - u * 220} r={16 + u * 30} fill="#f3ede4" opacity={0.55 * (1 - u)} />; })}
    </g>
  );
};

type PropRender = (p: {x: number; y: number; s?: number; t: number; [k: string]: unknown}) => React.ReactNode;
export const PROPS: Record<string, PropRender> = {
  desk: (p) => <Desk x={p.x} y={p.y} s={p.s} />,
  pot: (p) => <Pot x={p.x} y={p.y} t={p.t} stir={typeof p.stir === 'number' ? p.stir : 1} />,
};
