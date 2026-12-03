import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {Character} from '../characters/Character';
import {MOBUTU_OLD, MOBUTU_CHILD, VILLAGE_WOMAN, VILLAGE_MAN, VILLAGE_KID} from '../characters/models';
import {EXPR} from '../characters/Head';

/** Model sheet: expressions + poses, used to validate a character before production. */
export const Sheet: React.FC = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const exprs = ['neutral', 'happy', 'sad', 'surprised', 'angry', 'pensive'] as const;
  return (
    <AbsoluteFill style={{background: '#efe4cf'}}>
      <svg width={1920} height={1080}>
        {exprs.map((e, i) => (
          <g key={e}>
            <svg x={20 + i * 150} y={10} width={150} height={240} viewBox="0 0 150 240" overflow="hidden">
              <Character model={MOBUTU_OLD} x={75} y={1200} height={1250} t={t} expr={e} arms="rest" seed={i} />
            </svg>
            <text x={95 + i * 150} y={270} textAnchor="middle" fontFamily="Inter" fontWeight={700} fontSize={18}>{e}</text>
          </g>
        ))}
        <svg x={940} y={10} width={150} height={240} viewBox="0 0 150 240"><Character model={MOBUTU_OLD} x={75} y={1200} height={1250} t={t} expr="neutral" look={-1} turn={-0.6} /></svg>
        <svg x={1100} y={10} width={150} height={240} viewBox="0 0 150 240"><Character model={MOBUTU_OLD} x={75} y={1200} height={1250} t={t} expr="neutral" look={1} turn={0.6} /></svg>
        <svg x={1260} y={10} width={150} height={240} viewBox="0 0 150 240"><Character model={MOBUTU_OLD} x={75} y={1200} height={1250} t={t} expr="talking" mouth={0.7} /></svg>
        {exprs.map((e, i) => (
          <svg key={'c' + e} x={1420 + (i % 3) * 165} y={10 + Math.floor(i / 3) * 140} width={160} height={135} viewBox="0 0 160 135">
            <Character model={MOBUTU_CHILD} x={80} y={420} height={420} t={t} expr={e} seed={i + 9} />
          </svg>
        ))}
        <Character model={MOBUTU_OLD} x={170} y={1040} height={700} t={t} arms="cane" expr="stern" />
        <Character model={MOBUTU_OLD} x={430} y={1040} height={700} t={t} arms="point" expr="angry" turn={0.4} />
        <Character model={MOBUTU_OLD} x={690} y={1040} height={700} t={t} arms="raise" expr="happy" />
        <Character model={MOBUTU_OLD} x={950} y={1040} height={700} t={t} action="walk" distance={t * 160 + 40} arms="rest" />
        <Character model={MOBUTU_CHILD} x={1150} y={1040} height={420} t={t} action="run" distance={t * 300 + 60} expr="happy" />
        <Character model={MOBUTU_CHILD} x={1330} y={1040} height={420} t={t} action="walk" distance={t * 120 + 30} />
        <Character model={VILLAGE_WOMAN} x={1520} y={1040} height={640} t={t} arms="basin" gesture="none" expr="happy" />
        <Character model={VILLAGE_MAN} x={1700} y={1040} height={660} t={t} gesture="talk" expr="talking" mouth={0.5} />
        <Character model={VILLAGE_KID} x={1850} y={1040} height={400} t={t} arms="wave" expr="happy" />
      </svg>
    </AbsoluteFill>
  );
};
