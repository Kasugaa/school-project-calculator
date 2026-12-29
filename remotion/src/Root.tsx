import React from "react";
import { Composition } from "remotion";
import { AdReel, AdReelProps } from "./AdReel";

const defaultProps: AdReelProps = {
  productClips: [],
  reactionClips: [],
  svgType: "crash",
  captions: [],
  ctaKeyword: "ANIME",
  urgencyText: "SALE ENDS SOON",
  logoFiles: [],
  musicFile: "",
  voiceFile: "",
  durationSec: 14.0,
  variantSeed: 0,
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AdReel"
      component={AdReel}
      durationInFrames={Math.round(defaultProps.durationSec * 30)}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => {
        const dur = Math.max(9, Math.min(28, props.durationSec || 14.0));
        return {
          durationInFrames: Math.round(dur * 30),
          fps: 30,
          width: 1080,
          height: 1920,
        };
      }}
    />
  );
};
