import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D } from "@remotion/noise";
import { Star, Triangle } from "@remotion/shapes";

export type VFXMode = "speed_lines" | "chromatic_glitch" | "crt_horror" | "kinetic_mask" | "clean";

export const MotionVFXLayer: React.FC<{
  mode?: VFXMode;
  accent?: string;
  secondary?: string;
  label?: string;
}> = ({
  mode = "kinetic_mask",
  accent = "#FFD60A",
  secondary = "#FF4D6D",
  label = "",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const enter = spring({ frame, fps, config: { damping: 12, stiffness: 220 } });

  if (mode === "clean") return null;

  const glitchShift = noise2D("vfx-gx", t * 14, 0.5) * (mode === "chromatic_glitch" ? 18 : 6);
  const scanJitterY = noise2D("vfx-gy", 1.7, t * 16) * 8;

  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden" }}>
      {/* Anime Impact Radial Speed Lines */}
      {mode === "speed_lines" ? (
        <svg
          width="1080"
          height="1920"
          viewBox="0 0 1080 1920"
          style={{
            position: "absolute",
            inset: 0,
            opacity: 0.48,
            transform: `rotate(${(frame * 1.3) % 360}deg) scale(1.25)`,
          }}
        >
          {Array.from({ length: 28 }).map((_, i) => {
            const ang = (i * Math.PI * 2) / 28;
            const r1 = 310 + (i % 3) * 45 + Math.sin(frame * 0.4 + i) * 28;
            const r2 = 1050;
            return (
              <line
                key={`sl-${i}`}
                x1={540 + Math.cos(ang) * r1}
                y1={960 + Math.sin(ang) * r1}
                x2={540 + Math.cos(ang) * r2}
                y2={960 + Math.sin(ang) * r2}
                stroke={i % 3 === 0 ? accent : "#FFFFFF"}
                strokeWidth={2 + (i % 3) * 2}
                strokeOpacity="0.65"
              />
            );
          })}
        </svg>
      ) : null}

      {/* RGB Chromatic Glitch Split Bars */}
      {mode === "chromatic_glitch" ? (
        <AbsoluteFill style={{ opacity: 0.55 }}>
          <div
            style={{
              position: "absolute",
              top: `${320 + scanJitterY * 14}px`,
              left: 0,
              right: 0,
              height: 22,
              backgroundColor: secondary,
              mixBlendMode: "screen",
              transform: `translateX(${glitchShift}px)`,
            }}
          />
          <div
            style={{
              position: "absolute",
              top: `${1140 - scanJitterY * 11}px`,
              left: 0,
              right: 0,
              height: 16,
              backgroundColor: "#00F5D4",
              mixBlendMode: "screen",
              transform: `translateX(${-glitchShift}px)`,
            }}
          />
        </AbsoluteFill>
      ) : null}

      {/* Retro CRT Scanlines + Phosphor Vignette */}
      {mode === "crt_horror" ? (
        <AbsoluteFill
          style={{
            backgroundImage:
              "repeating-linear-gradient(to bottom, rgba(0,0,0,0) 0px, rgba(0,0,0,0) 3px, rgba(0,0,0,0.34) 4px)",
            boxShadow: "inset 0 0 180px rgba(0,0,0,0.85)",
          }}
        />
      ) : null}

      {/* Remotion Shapes Kinetic Corner Accents + Editorial Slate */}
      {mode === "kinetic_mask" ? (
        <AbsoluteFill>
          <div
            style={{
              position: "absolute",
              top: 160,
              left: 65,
              opacity: 0.85,
              transform: `scale(${enter}) rotate(${frame * 2.2}deg)`,
            }}
          >
            <Star points={4} innerRadius={12} outerRadius={34} fill={accent} />
          </div>
          <div
            style={{
              position: "absolute",
              bottom: 340,
              right: 110,
              opacity: 0.72,
              transform: `scale(${enter}) rotate(${-frame * 1.6}deg)`,
            }}
          >
            <Triangle length={48} direction="up" fill={secondary} />
          </div>
          {label ? (
            <AbsoluteFill
              style={{
                paddingTop: 210,
                paddingLeft: 70,
                paddingRight: 130,
                alignItems: "center",
              }}
            >
              <div
                style={{
                  transform: `translateY(${interpolate(enter, [0, 1], [-40, 0])}px) scale(${enter})`,
                  backgroundColor: "rgba(9, 10, 18, 0.88)",
                  border: `3px solid ${accent}`,
                  borderRadius: 18,
                  padding: "12px 26px",
                  color: "#FFFFFF",
                  fontSize: 34,
                  fontWeight: 900,
                  textAlign: "center",
                  letterSpacing: 1,
                }}
              >
                {label}
              </div>
            </AbsoluteFill>
          ) : null}
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
