import React from 'react';
import {Palace} from './Palace';
import {Village} from './Village';

/** Sets addressable by id. Each set draws its parallax layers and places children on the character plane (depth 1). */
export type SetRender = (p: {t: number; children: React.ReactNode; [k: string]: unknown}) => React.ReactNode;
export const SETS: Record<string, SetRender> = {
  palace: ({t, children, fg}) => <Palace t={t} fg={fg !== false}>{children}</Palace>,
  village: ({t, children}) => <Village t={t}>{children}</Village>,
};
