import React from 'react';
import {AbsoluteFill, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Audio} from '@remotion/media';
import {Camera, Cam, toScreen} from '../engine/Camera';
import {Episode, ShotSpec, ActorSpec, track, exprAt, armsAt, walkedDistance, shotAt, stateAt, EaseName} from '../engine/episode';
import {clamp, easeIn, easeInOut, easeOut, keysObj, Key, noise1, smoothstep} from '../engine/math';
import {Character} from '../characters/Character';
import {MODELS} from '../characters/registry';
import {SETS} from '../sets/registry';
import {PROPS} from '../sets/props';
import {Bubble, DateTag, Flash, Grade, LocationPill, NamePill, Watermark} from '../fx/Overlays';

const EASE: Record<EaseName, (x: number) => number> = {inOut: easeInOut, out: easeOut, in: easeIn, linear: (x) => clamp(x)};

/** camera of a shot at episode time T (handheld drift runs on shot-local time) */
export function shotCam(s: ShotSpec, T: number): Cam {
  const ks: Key<Cam>[] = s.camera.map(([kt, x, y, zoom, rot = 0, e]) => ({t: kt, v: {x, y, zoom, rot}, ease: e ? EASE[e] : undefined}));
  const c = keysObj(T, ks);
  const t = T - s.from;
  const sh = s.shake ?? 0.4;
  return {x: c.x + noise1(t * 0.7, 1) * 6 * sh, y: c.y + noise1(t * 0.6, 2) * 4 * sh, zoom: c.zoom, rot: c.rot + noise1(t * 0.5, 3) * 0.25 * sh};
}

const visible = (a: ActorSpec, T: number) => !a.show || (T >= a.show[0] && T < a.show[1]);

const Actor: React.FC<{a: ActorSpec; T: number; vo: number}> = ({a, T, vo}) => {
  const model = MODELS[a.model];
  if (!model) throw new Error(`Unknown model "${a.model}"`);
  const babble = (a.speak ?? []).some(([t0, t1]) => T >= t0 && T < t1) ? Math.abs(Math.sin(T * 14)) * 0.7 : 0;
  const mouth = a.mouth === 'vo' ? vo : Math.max(babble, track(a.mouth, T, 0));
  return (
    <Character model={model} x={track(a.x, T)} y={a.y} height={a.height} t={T} facing={a.facing ?? 1}
      action={a.action ?? 'stand'} distance={walkedDistance(a.x, T)} walkBlend={track(a.move, T, a.action && a.action !== 'stand' ? 1 : 0)}
      expr={exprAt(a.expr, T)} turn={track(a.turn, T)} look={track(a.look, T)} lookY={track(a.lookY, T)} tilt={track(a.tilt, T)}
      lean={track(a.lean, T)} arms={typeof a.arms === 'string' ? (a.arms as never) : armsAt(a.arms, T)} gesture={stateAt(a.gesture, T, 'none') as 'none' | 'talk' | 'wave'} mouth={mouth}
      glassesOff={track(a.glassesOff, T)} hatOff={track(a.hatOff, T)} seed={a.seed ?? 1} />
  );
};

const ShotView: React.FC<{s: ShotSpec; T: number; vo: number}> = ({s, T, vo}) => {
  const cam = shotCam(s, T);
  const set = SETS[s.set];
  if (!set) throw new Error(`Unknown set "${s.set}"`);
  const actors = s.actors ?? [];
  const head = (i: number, k?: number): [number, number] => {
    const a = actors[i];
    return toScreen(cam, track(a.x, T), a.y - a.height * (k ?? 1.15));
  };
  return (
    <>
      <Camera cam={cam}>
        {set({t: T, ...(s.setProps ?? {}), children: <>
          {(s.props ?? []).map((p, i) => <React.Fragment key={`p${i}`}>{PROPS[p.type]?.({...p, t: T})}</React.Fragment>)}
          {actors.map((a, i) => (visible(a, T) ? <Actor key={i} a={a} T={T} vo={vo} /> : null))}
        </>})}
      </Camera>
      {(s.overlays ?? []).map((o, i) => {
        switch (o.type) {
          case 'name': {
            const [x, y] = o.pos ?? (o.actor !== undefined ? head(o.actor, o.head) : [960, 200]);
            return <NamePill key={i} text={o.text} sub={o.sub} x={x} y={Math.max(80, y)} age={T - o.at} out={o.out !== undefined ? o.out - T : 99} />;
          }
          case 'date': return <DateTag key={i} text={o.text} sub={o.sub} age={T - o.at} out={o.out !== undefined ? o.out - T : 99} />;
          case 'location': return <LocationPill key={i} text={o.text} age={T - o.at} />;
          case 'bubble': {
            const [wx, wy] = head(o.actor, 1.3);
            return <Bubble key={i} text={o.text} x={Math.min(1700, wx - 60)} y={Math.max(110, wy - 40)} tx={wx + 30} ty={wy + 70} age={T - o.at} out={o.out !== undefined ? o.out - T : 99} />;
          }
          case 'hearts': return <Hearts key={i} cam={cam} T={T} at={o.at} x={o.x} y={o.y} />;
        }
        return null;
      })}
      <Grade warm={s.grade ?? 0.5} />
    </>
  );
};

const Hearts: React.FC<{cam: Cam; T: number; at: number; x: number; y: number}> = ({cam, T, at, x, y}) => (
  <>
    {[0, 1, 2].map((k) => {
      const u = clamp((T - at - k * 0.35) / 1.6);
      if (u <= 0 || u >= 1) return null;
      const [hx, hy] = toScreen(cam, x + (k - 1) * 70 + Math.sin(u * 6 + k) * 20, y - u * 260);
      const sc = (0.6 + 0.6 * Math.sin(Math.PI * Math.min(1, u * 2))) * cam.zoom * 0.5;
      return (
        <svg key={k} style={{position: 'absolute', left: hx - 40, top: hy - 40, opacity: 1 - u * u}} width={80} height={80} viewBox="-40 -40 80 80">
          <path transform={`scale(${sc})`} d="M0,14 C-30,-8 -18,-32 0,-16 C18,-32 30,-8 0,14Z" fill="#e2463c" stroke="#161210" strokeWidth={4} />
        </svg>
      );
    })}
  </>
);

/** Plays any Episode: hard-cut shot track, flashes, grade, watermark, voice-over + music bed. */
export const EpisodePlayer: React.FC<{episode: Episode; mouth?: {fps: number; mouth: number[]}}> = ({episode: ep, mouth}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const T = f / fps;
  const s = shotAt(ep, T);
  const vo = mouth ? Math.min(1, mouth.mouth[Math.floor(T * mouth.fps)] ?? 0) : 0;
  const flash = Math.max(0, ...(ep.flashes ?? []).map(([c, d]) => (T < c ? smoothstep(c - d * 0.4, c, T) : 1 - smoothstep(c, c + d * 0.6, T))));
  const fade = ep.fadeOut ?? 0.5;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <ShotView s={s} T={T} vo={vo} />
      <Flash k={flash} />
      <Watermark />
      <AbsoluteFill style={{background: '#000', opacity: smoothstep(ep.duration - fade, ep.duration, T)}} />
      <Audio src={staticFile(ep.audio.vo)} />
      {ep.audio.bed && <Audio src={staticFile(ep.audio.bed)} volume={ep.audio.bedVolume ?? 0.5} />}
    </AbsoluteFill>
  );
};
