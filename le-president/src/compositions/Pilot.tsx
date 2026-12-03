import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Camera, camAt, shot, toScreen, Cam} from '../engine/Camera';
import {ShotTrack, Shot} from '../engine/Timeline';
import {clamp, easeInOut, easeOut, keys, lerp, smoothstep} from '../engine/math';
import {Character} from '../characters/Character';
import {EXPR, mixExpr} from '../characters/Head';
import {MOBUTU_OLD, MOBUTU_CHILD, VILLAGE_WOMAN, VILLAGE_KID} from '../characters/models';
import {Palace, Desk} from '../sets/Palace';
import {Village} from '../sets/Village';
import {Bubble, DateTag, Flash, Grade, LocationPill, NamePill, Watermark} from '../fx/Overlays';

/* Pilot timeline (seconds, relative to the extracted voice-over: sentences 9-14 of the script)
   0.15  Tu t'appelles Mobutu Sese Seko.
   2.95  Tu es l'homme qui dirige le Zaïre pendant trente-deux ans.
   6.45  Mais avant les uniformes, les lunettes noires et la toque en peau de léopard, tu n'es qu'un enfant.
  12.17  Nous sommes le 14 octobre 1930.
  14.99  Tu nais à Lisala, dans le Congo belge, au bord du fleuve Congo.
  18.88  Tu portes alors le prénom de Joseph-Désiré Mobutu. */
export const PILOT_SECONDS = 22.6;

// ---- old Mobutu blocking in the palace
const MOB_H = 560, MOB_Y = 1010;
const mobX = (T: number) => 1760 - easeOut(clamp(T / 2.0)) * 330;
const mobDist = (T: number) => 1760 - mobX(T);
const mobWalk = (T: number) => 1 - smoothstep(1.55, 2.05, T);

// ---- child blocking in the village
const KID_H = 420, KID_Y = 950;
const kidX = (T: number) => (T < 14.99 ? 1000 + (T - 12.17) * 55 : T < 18.88 ? 1155 + (T - 14.99) * 150 : 1155 + 3.89 * 150 + 85 * easeOut((T - 18.88) / 0.9));
const kidWalk = (T: number) => (T < 18.88 ? 1 : 1 - smoothstep(18.9, 19.7, T));

const PalaceShot: React.FC<{cam: Cam; T: number; turn: number; look: number; expr: ReturnType<typeof mixExpr>; glassesOff?: number; hatOff?: number; lookY?: number}> = ({cam, T, turn, look, expr, glassesOff, hatOff, lookY}) => (
  <Camera cam={cam}>
    <Palace t={T}>
      <Desk x={620} y={965} s={0.85} />
      <Character model={MOBUTU_OLD} x={mobX(T)} y={MOB_Y} height={MOB_H} t={T} action="walk" distance={mobDist(T)} walkBlend={mobWalk(T)}
        facing={-1} arms="cane" expr={expr} turn={turn} look={look} lookY={lookY} glassesOff={glassesOff} hatOff={hatOff} seed={3} />
    </Palace>
  </Camera>
);

const VillageShot: React.FC<{cam: Cam; T: number; kidTurn?: number; kidLook?: number; kidExpr?: ReturnType<typeof mixExpr>}> = ({cam, T, kidTurn = 0.35, kidLook = 0.6, kidExpr = EXPR.neutral}) => {
  const waveOn = T > 16.25 && T < 18.2;
  const friendX = lerp(2700, 700, clamp((T - 15.3) / 3.6));
  return (
    <Camera cam={cam}>
      <Village t={T}>
        <Character model={VILLAGE_KID} x={friendX} y={872} height={300} t={T} action="run" distance={2700 - friendX} facing={-1} expr="happy" seed={8} opacity={T > 15.3 && T < 19 ? 1 : 0} />
        <Character model={VILLAGE_WOMAN} x={2180} y={915} height={540} t={T} facing={-1} arms="basin" gesture={waveOn ? 'wave' : 'none'}
          expr={waveOn ? 'happy' : 'neutral'} mouth={waveOn && T < 17.6 ? Math.abs(Math.sin(T * 14)) * 0.7 : 0} turn={0.3} look={0.6} seed={4} />
        <Character model={MOBUTU_CHILD} x={kidX(T)} y={KID_Y} height={KID_H} t={T} action="walk" distance={kidX(T) - 1000} walkBlend={kidWalk(T)}
          expr={kidExpr} turn={kidTurn} look={kidLook} seed={11} />
      </Village>
    </Camera>
  );
};

const headScreen = (cam: Cam, x: number, y: number, h: number, k: number) => toScreen(cam, x, y - h * k);

const shots: Shot[] = [
  {id: 'A-palace-wide', from: 0, to: 2.95, render: (t, T) => {
    const cam = camAt(t, [shot(0, 1100, 560, 1.0), shot(2.95, 1160, 610, 1.24)], 0.6);
    const [px, py] = headScreen(cam, mobX(T), MOB_Y, MOB_H, 1.16);
    return <>
      <PalaceShot cam={cam} T={T} turn={0.25} look={0.4} expr={EXPR.stern} />
      <NamePill text="MOBUTU SESE SEKO" sub="(c'est toi)" x={px} y={py} age={T - 0.7} />
    </>;
  }},
  {id: 'B1-medium-headturn', from: 2.95, to: 4.6, render: (t, T) => {
    const cam = camAt(t, [shot(0, 1410, 640, 2.0), shot(1.65, 1425, 625, 2.15)], 0.5);
    const k = easeInOut((T - 3.45) / 0.75);
    return <PalaceShot cam={cam} T={T} turn={lerp(-0.6, 0.05, k)} look={lerp(-1, 0.1, k)} expr={EXPR.stern} />;
  }},
  {id: 'B2-closeup', from: 4.6, to: 6.45, render: (t, T) => {
    const cam = camAt(t, [shot(0, 1420, 498, 4.1), shot(1.85, 1428, 496, 4.45)], 0.4);
    return <PalaceShot cam={cam} T={T} turn={0.05} look={0.1} expr={mixExpr(EXPR.stern, EXPR.pensive, smoothstep(5.4, 6.0, T))} />;
  }},
  {id: 'C-extreme-closeup', from: 6.45, to: 10.95, render: (t, T) => {
    const cam = camAt(t, [shot(0, 1428, 505, 5.0), shot(0.8, 1428, 505, 5.05), shot(1.0, 1428, 508, 5.45, 0, easeOut), shot(4.5, 1428, 520, 5.8)], 0.35);
    const g = smoothstep(8.25, 8.95, T), h = smoothstep(9.15, 9.95, T);
    const e = mixExpr(EXPR.pensive, mixExpr(EXPR.neutral, EXPR.sad, 0.35), smoothstep(10.0, 10.5, T));
    return <PalaceShot cam={cam} T={T} turn={0.05 * (1 - g)} look={keys(T, [{t: 7.8, v: 0.1}, {t: 8.2, v: 0.8}, {t: 9.0, v: -0.7}, {t: 9.6, v: 0}])} lookY={keys(T, [{t: 8.8, v: 0}, {t: 9.2, v: -1}, {t: 9.8, v: 0}, {t: 10.3, v: 0.9}])} expr={e} glassesOff={g} hatOff={h} />;
  }},
  {id: 'D-child-closeup', from: 10.95, to: 12.17, render: (t, T) => {
    const cam = camAt(t, [shot(0, 1000, 625, 3.5), shot(1.22, 1000, 690, 2.2)], 0.3);
    const [px, py] = headScreen(cam, kidX(T), KID_Y, KID_H, 1.02);
    return <>
      <VillageShot cam={cam} T={T} kidTurn={lerp(0, 0.15, t)} kidLook={0} kidExpr={mixExpr(EXPR.surprised, EXPR.happy, smoothstep(11.2, 11.6, T))} />
      <NamePill text="TOI" x={px} y={Math.max(70, py)} age={T - 11.35} />
    </>;
  }},
  {id: 'E-village-establishing', from: 12.17, to: 14.99, render: (t, T) => {
    const cam = camAt(t, [shot(0, 760, 520, 1.0), shot(2.82, 1240, 540, 1.06)], 0.25);
    return <>
      <VillageShot cam={cam} T={T} />
      <DateTag text="14 OCTOBRE 1930" sub="LISALA · CONGO BELGE" age={T - 12.35} out={14.95 - T} />
    </>;
  }},
  {id: 'F-tracking-walk', from: 14.99, to: 18.88, render: (t, T) => {
    const cam = camAt(0, [shot(0, kidX(T) + 140, 735, 1.55)], 0.5);
    const near = smoothstep(16.0, 16.6, T);
    const [wx, wy] = headScreen(cam, 2180, 915, 540, 1.3);
    return <>
      <VillageShot cam={cam} T={T} kidTurn={lerp(0.35, 0.6, near)} kidLook={lerp(0.6, 1, near)} kidExpr={mixExpr(EXPR.neutral, EXPR.happy, smoothstep(16.6, 17.0, T))} />
      <LocationPill text="CONGO BELGE · LISALA" age={T - 15.2} />
      <Bubble text="MBOTE !" x={Math.min(1700, wx - 60)} y={Math.max(110, wy - 40)} tx={wx + 30} ty={wy + 70} age={T - 16.35} out={17.8 - T} />
    </>;
  }},
  {id: 'G-medium-name', from: 18.88, to: 99, render: (t, T) => {
    const cx = kidX(T);
    const cam = camAt(t, [shot(0, cx - 40, 735, 1.95), shot(3.7, cx + 0, 700, 2.45)], 0.4);
    const k = smoothstep(19.3, 19.9, T);
    const [px, py] = headScreen(cam, cx, KID_Y, KID_H, 1.05);
    return <>
      <VillageShot cam={cam} T={T} kidTurn={lerp(0.5, 0.0, k)} kidLook={lerp(1, 0, k)} kidExpr={mixExpr(EXPR.neutral, EXPR.happy, smoothstep(19.8, 20.3, T))} />
      <LocationPill text="CONGO BELGE · LISALA" age={9} />
      <NamePill text="JOSEPH-DÉSIRÉ" sub="Mobutu" x={px} y={Math.max(80, py)} age={T - 19.5} />
    </>;
  }},
];

export const Pilot: React.FC = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const T = f / fps;
  const flash = T < 10.95 ? smoothstep(10.7, 10.95, T) : 1 - smoothstep(10.95, 11.35, T);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <ShotTrack shots={shots} />
      <Grade warm={T < 10.95 ? 0.9 : 0.5} />
      <Flash k={flash} />
      <Watermark />
      <AbsoluteFill style={{background: '#000', opacity: smoothstep(22.15, 22.6, T)}} />
      <Audio src={staticFile('vo_pilot.wav')} />
      <Audio src={staticFile('bed_pilot.wav')} volume={0.5} />
    </AbsoluteFill>
  );
};
