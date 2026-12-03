import React, {createContext, useContext} from 'react';
import {keysObj, Key, noise1} from './math';

export const W = 1920, H = 1080;
/** cam.x / cam.y = world point at screen centre, zoom = magnification, rot = roll (deg) */
export type Cam = {x: number; y: number; zoom: number; rot: number};
export const DEFAULT_CAM: Cam = {x: W / 2, y: H / 2, zoom: 1, rot: 0};

const Ctx = createContext<Cam>(DEFAULT_CAM);

/** Interpolated camera move + optional handheld drift. */
export function camAt(t: number, ks: Key<Cam>[], shake = 0): Cam {
  const c = keysObj(t, ks);
  if (shake) {
    c.x += noise1(t * 0.7, 1) * 6 * shake;
    c.y += noise1(t * 0.6, 2) * 4 * shake;
    c.rot += noise1(t * 0.5, 3) * 0.25 * shake;
  }
  return c;
}

export const Camera: React.FC<{cam: Cam; children: React.ReactNode}> = ({cam, children}) => (
  <Ctx.Provider value={cam}>
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute', inset: 0}}>
      {children}
    </svg>
  </Ctx.Provider>
);

/** A parallax layer: depth 1 = character plane, <1 farther (moves less), >1 foreground. */
export const Layer: React.FC<{depth?: number; children: React.ReactNode}> = ({depth = 1, children}) => {
  const c = useContext(Ctx);
  const z = 1 + (c.zoom - 1) * depth;
  const cx = W / 2 + (c.x - W / 2) * depth;
  const cy = H / 2 + (c.y - H / 2) * depth;
  return (
    <g transform={`translate(${W / 2} ${H / 2}) rotate(${c.rot}) scale(${z}) translate(${-cx} ${-cy})`}>{children}</g>
  );
};

/** helper to build camera keys from a framing: centre (x,y) and zoom */
export const shot = (t: number, x: number, y: number, zoom: number, rot = 0, ease?: (x: number) => number): Key<Cam> => ({t, v: {x, y, zoom, rot}, ease});

/** project a world point on a layer of given depth to screen px */
export function toScreen(c: Cam, wx: number, wy: number, depth = 1): [number, number] {
  const z = 1 + (c.zoom - 1) * depth;
  const cx = W / 2 + (c.x - W / 2) * depth, cy = H / 2 + (c.y - H / 2) * depth;
  const dx = (wx - cx) * z, dy = (wy - cy) * z;
  const r = (c.rot * Math.PI) / 180;
  return [W / 2 + dx * Math.cos(r) - dy * Math.sin(r), H / 2 + dx * Math.sin(r) + dy * Math.cos(r)];
}
