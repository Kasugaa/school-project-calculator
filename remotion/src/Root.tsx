import React from "react";
import { Composition } from "remotion";
import { AdReel, AdReelProps } from "./AdReel";

const defaultProps: AdReelProps = {
  clips: [],
  adStyle: "hook",
  hookTop: "2 WEEKS ON 1 MODEL?",
  hookAccent: "150+ READY TONIGHT",
  skitPrompt: "Client: Need 10 anime characters by Friday 💀",
  skitReply: "Me dropping 150+ game-ready models into Blender:",
  beats: [
    "GAME-READY • ANIMATION-READY",
    "BLENDER & UNITY • GRAB & DROP",
    "DON'T FALL BEHIND IN THE AI RACE",
  ],
  ctaKeyword: "ANIME",
  musicFile: "",
  voiceFile: "",
  durationSec: 13.5,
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
        const dur = Math.max(8, Math.min(25, props.durationSec || 13.5));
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
