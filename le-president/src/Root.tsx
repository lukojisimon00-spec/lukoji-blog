import React from 'react';
import {Composition} from 'remotion';
import {Sheet} from './compositions/Sheet';
import {AgeSheet} from './compositions/AgeSheet';
import {Pilot, PILOT_SECONDS} from './compositions/Pilot';
import {EpisodePlayer} from './compositions/EpisodePlayer';
import {EPISODES} from './episodes';

export const Root: React.FC = () => (
  <>
    <Composition id="Pilot" component={Pilot} durationInFrames={Math.round(PILOT_SECONDS * 30)} fps={30} width={1920} height={1080} />
    {EPISODES.map(({episode: ep, mouth}) => (
      <Composition key={ep.id} id={`Ep-${ep.id}`} component={EpisodePlayer} defaultProps={{episode: ep, mouth}}
        durationInFrames={Math.round(ep.duration * ep.fps)} fps={ep.fps} width={ep.width} height={ep.height} />
    ))}
    <Composition id="AgeSheet" component={AgeSheet} durationInFrames={90} fps={30} width={1920} height={1080} />
    <Composition id="Sheet" component={Sheet} durationInFrames={90} fps={30} width={1920} height={1080} />
  </>
);
