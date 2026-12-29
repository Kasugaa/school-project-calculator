import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface AdReelProps {
  clips: string[];
  adStyle?: "hook" | "skit";
  hookTop: string;
  hookAccent: string;
  skitPrompt?: string;
  skitReply?: string;
  beats: string[];
  ctaKeyword: string;
  musicFile?: string;
  voiceFile?: string;
  durationSec: number;
}

const isVideoExt = (name: string) => /\.(mp4|mov|webm|mkv)$/i.test(name);

const ClipScene: React.FC<{ srcName: string; durationInFrames: number }> = ({
  srcName,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const src = staticFile(srcName);
  const scale = interpolate(frame, [0, durationInFrames], [1.0, 1.09], {
    extrapolateRight: "clamp",
  });
  const opacity = interpolate(frame, [0, 5], [0.4, 1], {
    extrapolateRight: "clamp",
  });

  const MediaEl = isVideoExt(srcName) ? OffthreadVideo : Img;

  return (
    <AbsoluteFill style={{ backgroundColor: "#09090b", opacity }}>
      {/* Blurred 9:16 ambient backdrop */}
      <AbsoluteFill
        style={{
          transform: `scale(${scale * 1.15})`,
          filter: "blur(28px) brightness(0.42)",
        }}
      >
        <MediaEl
          src={src}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
          muted
        />
      </AbsoluteFill>

      {/* Crisp foreground asset */}
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          transform: `scale(${scale})`,
        }}
      >
        <MediaEl
          src={src}
          style={{ width: "92%", height: "62%", objectFit: "contain" }}
          muted
        />
      </AbsoluteFill>

      {/* Subtle dark gradient for text readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.68) 0%, rgba(0,0,0,0.12) 32%, rgba(0,0,0,0.18) 68%, rgba(0,0,0,0.75) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const AdReel: React.FC<AdReelProps> = ({
  clips,
  adStyle = "hook",
  hookTop,
  hookAccent,
  skitPrompt = "Need 10 characters by tomorrow?",
  skitReply = "Me with 150+ game-ready models:",
  beats,
  ctaKeyword,
  musicFile,
  voiceFile,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const ctaFrames = Math.round(fps * 3.6);
  const bodyEnd = Math.max(fps * 4, durationInFrames - ctaFrames);
  const sceneDur = Math.max(36, Math.round(fps * 1.45));
  const numScenes = Math.ceil(durationInFrames / sceneDur);

  const hookPop = spring({ frame, fps, config: { damping: 14, stiffness: 160 } });
  const replyPop = spring({
    frame: Math.max(0, frame - Math.round(fps * 0.9)),
    fps,
    config: { damping: 14, stiffness: 165 },
  });
  const ctaLocalFrame = Math.max(0, frame - bodyEnd);
  const ctaPop = spring({
    frame: ctaLocalFrame,
    fps,
    config: { damping: 13, stiffness: 180 },
  });

  const beatList = beats.length > 0 ? beats : ["GAME-READY • GRAB & DROP"];
  const beatStart = Math.round(fps * 2.6);
  const beatSpan = Math.max(fps * 2, Math.floor((bodyEnd - beatStart) / beatList.length));

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#09090b",
        fontFamily: "Montserrat, Inter, system-ui, sans-serif",
      }}
    >
      {/* Background visual cuts */}
      {clips.length > 0 &&
        Array.from({ length: numScenes }).map((_, idx) => {
          const from = idx * sceneDur;
          const dur = Math.min(sceneDur, durationInFrames - from);
          if (dur <= 0) return null;
          const clipName = clips[idx % clips.length];
          return (
            <Sequence key={idx} from={from} durationInFrames={dur}>
              <ClipScene srcName={clipName} durationInFrames={dur} />
            </Sequence>
          );
        })}

      {/* Audio */}
      {musicFile ? (
        <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.78} loop />
      ) : null}
      {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}

      {/* Top Safe-Zone Native IG Text (clean white + gold text, no template boxes) */}
      <Sequence from={0} durationInFrames={bodyEnd}>
        <AbsoluteFill
          style={{
            paddingTop: 210,
            paddingLeft: 80,
            paddingRight: 140,
            alignItems: "center",
            justifyContent: "flex-start",
          }}
        >
          {adStyle === "skit" ? (
            <div style={{ width: "100%", maxWidth: 840, display: "flex", flexDirection: "column", gap: 18 }}>
              <div
                style={{
                  alignSelf: "flex-start",
                  transform: `scale(${interpolate(hookPop, [0, 1], [0.9, 1])})`,
                  opacity: hookPop,
                  color: "#FFFFFF",
                  fontSize: 44,
                  fontWeight: 800,
                  textShadow: "0 4px 16px rgba(0,0,0,0.95), 0 0 4px rgba(0,0,0,1)",
                }}
              >
                {skitPrompt}
              </div>
              <div
                style={{
                  alignSelf: "flex-end",
                  transform: `scale(${interpolate(replyPop, [0, 1], [0.9, 1])})`,
                  opacity: replyPop,
                  color: "#FFD60A",
                  fontSize: 44,
                  fontWeight: 900,
                  textAlign: "right",
                  textShadow: "0 4px 16px rgba(0,0,0,0.95), 0 0 4px rgba(0,0,0,1)",
                }}
              >
                {skitReply}
              </div>
            </div>
          ) : (
            <div
              style={{
                transform: `scale(${interpolate(hookPop, [0, 1], [0.88, 1])})`,
                opacity: hookPop,
                textAlign: "center",
              }}
            >
              <div
                style={{
                  fontSize: 52,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  letterSpacing: -0.5,
                  textShadow: "0 5px 18px rgba(0,0,0,0.95), 0 0 5px rgba(0,0,0,1)",
                  marginBottom: 8,
                }}
              >
                {hookTop}
              </div>
              <div
                style={{
                  fontSize: 56,
                  fontWeight: 900,
                  color: "#FFD60A",
                  textShadow: "0 5px 18px rgba(0,0,0,0.95), 0 0 5px rgba(0,0,0,1)",
                }}
              >
                {hookAccent}
              </div>
            </div>
          )}
        </AbsoluteFill>
      </Sequence>

      {/* Mid-Screen Kinetic Value Beats (Safe Zone) */}
      {beatList.map((txt, idx) => {
        const from = beatStart + idx * beatSpan;
        const dur = Math.min(beatSpan, bodyEnd - from);
        if (dur <= 8) return null;
        return (
          <Sequence key={idx} from={from} durationInFrames={dur}>
            <BeatPill text={txt} />
          </Sequence>
        );
      })}

      {/* Held Dead-Center COMMENT "KEYWORD" Text (last 3.6s -> end) */}
      <Sequence from={bodyEnd} durationInFrames={durationInFrames - bodyEnd}>
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "center",
            paddingLeft: 80,
            paddingRight: 140,
            backgroundColor: "rgba(0,0,0,0.32)",
          }}
        >
          <div
            style={{
              transform: `scale(${interpolate(ctaPop, [0, 1], [0.82, 1])})`,
              opacity: ctaPop,
              textAlign: "center",
            }}
          >
            <div
              style={{
                fontSize: 82,
                fontWeight: 900,
                color: "#FFD60A",
                letterSpacing: 1,
                lineHeight: 1.05,
                textShadow: "0 6px 24px rgba(0,0,0,0.95), 0 0 6px rgba(0,0,0,1)",
                marginBottom: 12,
              }}
            >
              COMMENT &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
            </div>
            <div
              style={{
                fontSize: 36,
                fontWeight: 800,
                color: "#FFFFFF",
                textShadow: "0 4px 16px rgba(0,0,0,0.95)",
              }}
            >
              to get the link in DM
            </div>
          </div>
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};

const BeatPill: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 170 } });
  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: 540,
        paddingLeft: 80,
        paddingRight: 145,
      }}
    >
      <div
        style={{
          transform: `translateY(${interpolate(pop, [0, 1], [22, 0])}px)`,
          opacity: pop,
          color: "#FFFFFF",
          fontSize: 42,
          fontWeight: 900,
          textAlign: "center",
          textShadow: "0 5px 18px rgba(0,0,0,0.98), 0 0 6px rgba(0,0,0,1)",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};
