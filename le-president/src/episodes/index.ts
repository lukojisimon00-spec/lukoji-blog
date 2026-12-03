import {Episode} from '../engine/episode';
import ep01pilot from './ep01-pilot.json';
import ep01mouth from '../data/vo_pilot_mouth.json';
import ep01draft from './ep01-draft.json';

/** Every episode file registered here becomes a Remotion composition "Ep-<id>". */
export const EPISODES: {episode: Episode; mouth?: {fps: number; mouth: number[]}}[] = [
  {episode: ep01pilot as unknown as Episode, mouth: ep01mouth},
  {episode: ep01draft as unknown as Episode},
];
