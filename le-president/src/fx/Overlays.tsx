import React from 'react';
import {AbsoluteFill} from 'remotion';
import {backOut, clamp, easeOut} from '../engine/math';

const font = 'Inter, "DejaVu Sans", sans-serif';

/** White rounded name tag that pops in (reference grammar). age = seconds since appear. */
export const NamePill: React.FC<{text: string; sub?: string; x: number; y: number; age: number; out?: number; size?: number}> = ({text, sub, x, y, age, out = 99, size = 40}) => {
  if (age < 0 || out < 0) return null;
  const k = age < 0.3 ? backOut(age / 0.3) : 1;
  const a = clamp(out / 0.2);
  return (
    <div style={{position: 'absolute', left: x, top: y, transform: `translate(-50%,-50%) scale(${k})`, opacity: a, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8}}>
      <div style={{background: '#fff', border: `${size * 0.09}px solid #161210`, borderRadius: 999, padding: `${size * 0.16}px ${size * 0.55}px`, fontFamily: font, fontWeight: 800, fontSize: size, color: '#161210', letterSpacing: 1, boxShadow: '4px 6px 0 rgba(0,0,0,0.28)', whiteSpace: 'nowrap'}}>{text}</div>
      {sub && <div style={{fontFamily: font, fontWeight: 800, fontSize: size * 0.55, color: '#fff', background: 'rgba(16,13,12,0.85)', borderRadius: 999, padding: '4px 16px', opacity: clamp((age - 0.35) / 0.25)}}>{sub}</div>}
    </div>
  );
};

/** Black location pill top-right */
export const LocationPill: React.FC<{text: string; age: number}> = ({text, age}) => {
  if (age < 0) return null;
  const a = easeOut(age / 0.4);
  return (
    <div style={{position: 'absolute', right: 40, top: 34, transform: `translateX(${(1 - a) * 60}px)`, opacity: a, background: 'rgba(16,13,12,0.86)', borderRadius: 999, padding: '12px 30px 12px 22px', display: 'flex', alignItems: 'center', gap: 14, fontFamily: font, fontWeight: 800, fontSize: 28, color: '#fff', letterSpacing: 1.5}}>
      <span style={{width: 14, height: 14, borderRadius: 7, background: '#f2c040', display: 'inline-block'}} />{text}
    </div>
  );
};

/** date card bottom-left: typed letters */
export const DateTag: React.FC<{text: string; sub?: string; age: number; out?: number}> = ({text, sub, age, out = 99}) => {
  if (age < 0) return null;
  const n = Math.floor(clamp(age * 24, 0, text.length));
  const a = clamp(age / 0.2) * clamp(out / 0.25);
  return (
    <div style={{position: 'absolute', left: 70, bottom: 80, opacity: a}}>
      <div style={{background: '#fff', border: '4px solid #161210', borderRadius: 14, padding: '10px 26px', fontFamily: font, fontWeight: 900, fontSize: 54, color: '#161210', boxShadow: '5px 7px 0 rgba(0,0,0,0.3)'}}>{text.slice(0, n)}<span style={{opacity: n < text.length ? 1 : 0}}>|</span></div>
      {sub && <div style={{marginTop: 10, display: 'inline-block', background: '#f2c040', border: '3px solid #161210', borderRadius: 999, padding: '4px 18px', fontFamily: font, fontWeight: 800, fontSize: 26, opacity: clamp((age - text.length / 24) / 0.3)}}>{sub}</div>}
    </div>
  );
};

/** Speech bubble with tail pointing at (tx,ty) */
export const Bubble: React.FC<{text: string; x: number; y: number; tx: number; ty: number; age: number; out?: number}> = ({text, x, y, tx, ty, age, out = 99}) => {
  if (age < 0 || out < 0) return null;
  const k = age < 0.3 ? backOut(age / 0.3) : 1;
  return (
    <svg style={{position: 'absolute', inset: 0, opacity: clamp(out / 0.2)}} width={1920} height={1080}>
      <g transform={`translate(${x} ${y}) scale(${k})`}>
        <path d={`M-30,30 L${tx - x},${ty - y} L20,30Z`} fill="#fff" stroke="#161210" strokeWidth={5} strokeLinejoin="round" />
        <rect x={-150} y={-55} width={300} height={95} rx={40} fill="#fff" stroke="#161210" strokeWidth={5} />
        <rect x={-30} y={26} width={52} height={14} fill="#fff" />
        <text x={0} y={8} textAnchor="middle" fontFamily={font} fontWeight={900} fontSize={44} fill="#161210">{text}</text>
      </g>
    </svg>
  );
};

/** Channel watermark (own brand) */
export const Watermark: React.FC = () => (
  <div style={{position: 'absolute', left: 36, top: 34, display: 'flex', alignItems: 'center', gap: 12, opacity: 0.6, fontFamily: font, fontWeight: 800, fontSize: 24, color: '#fff', textShadow: '0 2px 4px rgba(0,0,0,0.6)'}}>
    <svg width={46} height={46} viewBox="-23 -23 46 46"><circle r={21} fill="#9e1f19" stroke="#fff" strokeWidth={3} /><path d="M-12,8 L-13,-7 L-5,1 L0,-11 L5,1 L13,-7 L12,8Z" fill="#f7cf55" /></svg>
    LE PRÉSIDENT
  </div>
);

/** Cinematic grade: warm vignette + soft light */
export const Grade: React.FC<{warm?: number}> = ({warm = 0.5}) => (
  <AbsoluteFill style={{pointerEvents: 'none', background: `radial-gradient(ellipse at 50% 45%, rgba(255,220,170,${0.06 * warm}) 0%, rgba(0,0,0,0) 55%, rgba(20,10,5,0.42) 100%)`}} />
);

export const Flash: React.FC<{k: number; color?: string}> = ({k, color = '#fff6e6'}) => (k > 0 ? <AbsoluteFill style={{background: color, opacity: clamp(k)}} /> : null);
