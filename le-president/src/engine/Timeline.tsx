import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** A shot: [start,end) in seconds on the episode timeline, rendered with shot-local time. */
export type Shot = {id: string; from: number; to: number; render: (t: number, T: number) => React.ReactNode};

/** Narration line (from the aligned script) */
export type Line = {i: number; text: string; t0: number; t1: number};

/** Plays a list of shots with hard cuts (reference editing grammar). */
export const ShotTrack: React.FC<{shots: Shot[]}> = ({shots}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const T = f / fps;
  const s = shots.find((x) => T >= x.from && T < x.to) ?? shots[shots.length - 1];
  return <AbsoluteFill>{s.render(T - s.from, T)}</AbsoluteFill>;
};

/** Mouth openness from a pre-analysed voice envelope (tools/analyze_audio.py) */
export const mouthAt = (env: {fps: number; mouth: number[]}, T: number, gain = 1) => {
  const i = Math.floor(T * env.fps);
  return Math.min(1, (env.mouth[i] ?? 0) * gain);
};
