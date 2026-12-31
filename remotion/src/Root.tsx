import React from "react";
import { Composition } from "remotion";
import { Recap, RecapProps } from "./Recap";
import defaultsFile from "../data/defaults.json";

const FPS = 30;
const defaults: RecapProps = {
  stats: defaultsFile.stats,
  beatMap: defaultsFile.beatMap,
  audio: null,
  wordmark: null,
  motionBlur: true,
};

const metadata = ({ props }: { props: RecapProps }) => ({
  durationInFrames: Math.max(1, Math.round((props.beatMap?.duration ?? 1) * FPS)),
});

export const Root: React.FC = () => (
  <>
    <Composition id="Vertical" component={Recap} width={1080} height={1920} fps={FPS} durationInFrames={1} defaultProps={defaults} calculateMetadata={metadata} />
    <Composition id="Square" component={Recap} width={1080} height={1080} fps={FPS} durationInFrames={1} defaultProps={defaults} calculateMetadata={metadata} />
  </>
);
