import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D } from "@remotion/noise";

const isVideoExt = (name: string) => /\.(mp4|mov|webm|mkv)$/i.test(name);

export const Parallax25DScene: React.FC<{
  bgSrcName?: string;
  label?: string;
  accent?: string;
  secondary?: string;
  psxMode?: boolean;
}> = ({
  bgSrcName = "",
  label = "",
  accent = "#FFD60A",
  secondary = "#FF4D6D",
  psxMode = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 180 } });

  const driftX = noise2D("p25x", t * 0.35, 1.2) * 28;
  const driftY = noise2D("p25y", 3.4, t * 0.35) * 22;
  const dollyZ = interpolate(frame, [0, Math.max(30, durationInFrames)], [1.04, 1.18], {
    extrapolateRight: "clamp",
  });

  const skyGrad = psxMode
    ? "radial-gradient(circle at 50% 28%, #1e3a24 0%, #070b08 74%)"
    : "radial-gradient(circle at 50% 28%, #1e1b4b 0%, #070810 76%)";

  return (
    <AbsoluteFill style={{ background: skyGrad, overflow: "hidden", perspective: 950 }}>
      {/* Layer 1: Far Atmospheric Depth Grid */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${driftX * 0.35}px, ${driftY * 0.35}px, -240px) scale(1.28)`,
          opacity: 0.28,
          pointerEvents: "none",
        }}
      >
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          {Array.from({ length: 14 }).map((_, i) => (
            <line
              key={`h${i}`}
              x1="0"
              y1={120 * i}
              x2="1080"
              y2={120 * i}
              stroke={accent}
              strokeOpacity="0.32"
              strokeWidth="2"
            />
          ))}
          {Array.from({ length: 8 }).map((_, i) => (
            <line
              key={`v${i}`}
              x1={150 * i}
              y1="0"
              x2={150 * i}
              y2="1920"
              stroke={secondary}
              strokeOpacity="0.22"
              strokeWidth="2"
            />
          ))}
        </svg>
      </AbsoluteFill>

      {/* Layer 2: Mid-ground AI Visual / Open-License Backdrop with 2.5D Dolly */}
      {bgSrcName ? (
        <AbsoluteFill
          style={{
            transform: `translate3d(${driftX * 0.7}px, ${driftY * 0.7}px, -80px) scale(${dollyZ})`,
            opacity: interpolate(enter, [0, 1], [0.2, 0.94]),
          }}
        >
          {isVideoExt(bgSrcName) ? (
            <OffthreadVideo src={staticFile(bgSrcName)} style={{ width: "100%", height: "100%", objectFit: "cover" }} muted />
          ) : (
            <Img src={staticFile(bgSrcName)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      ) : null}

      {/* Depth Fog Gradient */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(6,7,14,0.68) 0%, rgba(6,7,14,0.10) 36%, rgba(6,7,14,0.18) 68%, rgba(6,7,14,0.88) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Layer 3: Mid-Foreground Architectural Silhouette Planes */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${driftX * 1.4}px, ${driftY * 1.2}px, 40px) scale(${interpolate(enter, [0, 1], [1.1, 1.0])})`,
          pointerEvents: "none",
        }}
      >
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          <polygon points="0,1920 0,1410 210,1470 280,1920" fill="#05060c" opacity="0.88" />
          <polygon points="1080,1920 1080,1370 840,1450 770,1920" fill="#05060c" opacity="0.88" />
        </svg>
      </AbsoluteFill>

      {/* Layer 4: Foreground Drifting Embers / Bokeh Dust */}
      <AbsoluteFill
        style={{
          transform: `translate3d(${driftX * 2.1}px, ${driftY * 1.8}px, 110px)`,
          pointerEvents: "none",
        }}
      >
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          {Array.from({ length: 18 }).map((_, idx) => {
            const x = ((idx * 197 + Math.round(t * 24)) % 1020) + 30;
            const y = 1920 - ((idx * 233 + Math.round(frame * (3.2 + (idx % 4)))) % 1920);
            const r = 3 + (idx % 5) * 2.2;
            return (
              <circle
                key={`e${idx}`}
                cx={x}
                cy={y}
                r={r}
                fill={idx % 2 === 0 ? accent : secondary}
                opacity={0.42}
              />
            );
          })}
        </svg>
      </AbsoluteFill>

      {label ? (
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 70, paddingRight: 120, alignItems: "center", pointerEvents: "none" }}>
          <div
            style={{
              backgroundColor: "rgba(9, 10, 18, 0.86)",
              border: `3px solid ${accent}`,
              borderRadius: 16,
              padding: "10px 24px",
              color: "#FFFFFF",
              fontSize: 32,
              fontWeight: 900,
              letterSpacing: 1,
              boxShadow: `0 0 28px ${accent}33`,
            }}
          >
            {label}
          </div>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
