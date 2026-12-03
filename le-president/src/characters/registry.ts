import * as M from './models';
import {Model} from './models';

/** All characters addressable by id from episode files. New episode = new entries here (or in models.ts). */
export const MODELS: Record<string, Model> = Object.fromEntries(
  Object.values(M).filter((v): v is Model => typeof v === 'object' && v !== null && 'face' in v && 'body' in v).map((m) => [m.id, m]),
);
