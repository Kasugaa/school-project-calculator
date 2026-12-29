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

      {/* Top Safe-Zone Hook OR Story-Skit Chat Bubbles */}
      <Sequence from={0} durationInFrames={bodyEnd}>
        <AbsoluteFill
          style={{
            paddingTop: 185,
            paddingLeft: 70,
            paddingRight: 135,
            alignItems: "center",
            justifyContent: "flex-start",
          }}
        >
          {adStyle === "skit" ? (
            <div style={{ width: "100%", maxWidth: 840, display: "flex", flexDirection: "column", gap: 16 }}>
              <div
                style={{
                  alignSelf: "flex-start",
                  transform: `scale(${interpolate(hookPop, [0, 1], [0.85, 1])})`,
                  opacity: hookPop,
                  backgroundColor: "rgba(39, 39, 42, 0.94)",
                  border: "2px solid rgba(255,255,255,0.18)",
                  color: "#FFFFFF",
                  fontSize: 38,
                  fontWeight: 800,
                  padding: "18px 26px",
                  borderRadius: "22px 22px 22px 6px",
                  boxShadow: "0 12px 30px rgba(0,0,0,0.7)",
                }}
              >
                {skitPrompt}
              </div>
              <div
                style={{
                  alignSelf: "flex-end",
                  transform: `scale(${interpolate(replyPop, [0, 1], [0.85, 1])})`,
                  opacity: replyPop,
                  backgroundColor: "#FFD60A",
                  color: "#09090B",
                  fontSize: 38,
                  fontWeight: 900,
                  padding: "18px 26px",
                  borderRadius: "22px 22px 6px 22px",
                  boxShadow: "0 12px 30px rgba(0,0,0,0.7)",
                }}
              >
                {skitReply}
              </div>
            </div>
          ) : (
            <div
              style={{
                transform: `scale(${interpolate(hookPop, [0, 1], [0.82, 1])})`,
                opacity: hookPop,
                textAlign: "center",
              }}
            >
              <div
                style={{
                  fontSize: 54,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  letterSpacing: -1,
                  textShadow: "0 6px 24px rgba(0,0,0,0.95)",
                  marginBottom: 14,
                }}
              >
                {hookTop}
              </div>
              <div
                style={{
                  display: "inline-block",
                  backgroundColor: "#FFD60A",
                  color: "#09090B",
                  fontSize: 52,
                  fontWeight: 900,
                  padding: "12px 28px",
                  borderRadius: 16,
                  boxShadow: "0 10px 30px rgba(0,0,0,0.65)",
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

      {/* Held Dead-Center COMMENT "KEYWORD" Card (last 3.6s -> end) */}
      <Sequence from={bodyEnd} durationInFrames={durationInFrames - bodyEnd}>
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "center",
            paddingLeft: 70,
            paddingRight: 130,
            backgroundColor: "rgba(0,0,0,0.35)",
          }}
        >
          <div
            style={{
              transform: `scale(${interpolate(ctaPop, [0, 1], [0.72, 1])})`,
              opacity: ctaPop,
              backgroundColor: "rgba(12, 12, 16, 0.92)",
              border: "4px solid #FFD60A",
              borderRadius: 28,
              padding: "36px 48px",
              textAlign: "center",
              boxShadow: "0 20px 60px rgba(0,0,0,0.85)",
            }}
          >
            <div
              style={{
                fontSize: 34,
                fontWeight: 700,
                color: "#E4E4E7",
                letterSpacing: 2,
                marginBottom: 14,
              }}
            >
              GET THE LINK IN YOUR DM
            </div>
            <div
              style={{
                fontSize: 78,
                fontWeight: 900,
                color: "#FFD60A",
                letterSpacing: 1,
                lineHeight: 1.05,
              }}
            >
              COMMENT &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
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
        paddingBottom: 520,
        paddingLeft: 70,
        paddingRight: 140,
      }}
    >
      <div
        style={{
          transform: `translateY(${interpolate(pop, [0, 1], [28, 0])}px)`,
          opacity: pop,
          backgroundColor: "rgba(9, 9, 11, 0.86)",
          border: "2px solid rgba(255,255,255,0.22)",
          color: "#FFFFFF",
          fontSize: 40,
          fontWeight: 800,
          padding: "16px 30px",
          borderRadius: 18,
          textAlign: "center",
          boxShadow: "0 12px 32px rgba(0,0,0,0.7)",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};
