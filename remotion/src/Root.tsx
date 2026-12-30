import React from "react";
import { Composition } from "remotion";
import { AdReel, AdReelProps } from "./AdReel";

const defaultProps: AdReelProps = {
  productClips: [],
  reactionClips: [],
  layoutStyle: "native_raw",
  svgType: "crash",
  captions: [],
  hookLine: "150+ anime characters ready for Blender & Unity",
  ctaKeyword: "ANIME",
  urgencyText: "",
  logoFiles: [],
  musicFile: "",
  voiceFile: "",
  sfxHook: "",
  sfxReveal: "",
  sfxCta: "",
  durationSec: 10.0,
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
        const dur = Math.max(6, Math.min(45, props.durationSec || 10.0));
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
