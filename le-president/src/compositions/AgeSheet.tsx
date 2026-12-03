import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {Character} from '../characters/Character';
import {MOBUTU_AGES} from '../characters/models';

const LABELS = ['BÉBÉ · 1930', 'ENFANT · 1937', 'ADOLESCENT · 1945', 'JEUNE ADULTE · 1956', 'SERGENT · 1950', 'PRÉSIDENT · 1970', 'ÂGÉ · 1997'];
const HEIGHTS = [330, 470, 700, 800, 800, 810, 790];

/** Mobutu through the ages: one face DNA, seven models (close-ups on top, full body below). */
export const AgeSheet: React.FC = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const col = 1920 / 7;
  return (
    <AbsoluteFill style={{background: '#efe4cf'}}>
      <svg width={1920} height={1080}>
        <text x={960} y={46} textAnchor="middle" fontFamily="Inter" fontWeight={900} fontSize={34} fill="#161210">MOBUTU — LES 7 ÂGES</text>
        {MOBUTU_AGES.map((m, i) => {
          const cx = col * (i + 0.5);
          const h = HEIGHTS[i];
          const hh = 72000 / m.body.headH, hy = m.face.hat ? 160 : 135;
          return (
            <g key={m.id}>
              <svg x={cx - 120} y={64} width={240} height={250} viewBox="-120 0 240 250" overflow="hidden">
                <rect x={-118} y={0} width={236} height={250} rx={18} fill="#f8f1e2" stroke="#161210" strokeWidth={3} />
                <Character model={m} x={0} y={hy - (m.body.headY * hh) / 1000} height={hh} t={t} expr={i === 4 ? 'stern' : i < 2 ? 'happy' : 'neutral'} turn={0.15} look={0.2} seed={i} />
              </svg>
              <Character model={m} x={cx} y={1030} height={h} t={t} expr={i === 4 ? 'stern' : 'neutral'} arms={i === 6 ? 'cane' : i === 4 ? 'behind' : i === 5 ? 'hips' : 'rest'} seed={i + 3} />
              <text x={cx} y={1068} textAnchor="middle" fontFamily="Inter" fontWeight={800} fontSize={20} fill="#161210">{LABELS[i]}</text>
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};
