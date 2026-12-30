import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D } from "@remotion/noise";
import gsap from "gsap";

export type EmotionState =
  | "confusion"
  | "frustration"
  | "realization"
  | "relief"
  | "excitement"
  | "suspense"
  | "proud";

export const AnimatedCharacter2D: React.FC<{
  emotion?: EmotionState;
  label?: string;
  accent?: string;
  secondary?: string;
  psxMode?: boolean;
}> = ({
  emotion = "confusion",
  label = "",
  accent = "#FFD60A",
  secondary = "#FF4D6D",
  psxMode = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({ frame, fps, config: { damping: 12, stiffness: 210 } });
  const eased = gsap.parseEase("power3.out")(Math.min(1, frame / Math.max(1, fps * 0.45)));
  const breathY = Math.sin(frame * 0.14) * 8;
  const jitterX = emotion === "frustration" ? noise2D("skel-jx", frame * 0.45, 0.2) * 14 : 0;
  const jitterY = emotion === "frustration" ? noise2D("skel-jy", 1.1, frame * 0.45) * 9 : 0;
  const leftShoulderDeg =
    emotion === "frustration" ? -115 + Math.sin(frame * 0.5) * 12
    : emotion === "proud" || emotion === "relief" ? -130 + Math.sin(frame * 0.3) * 14
    : -25 + Math.sin(frame * 0.85) * 18;
  const rightShoulderDeg =
    emotion === "frustration" ? 115 - Math.sin(frame * 0.5) * 12
    : emotion === "proud" || emotion === "relief" ? 130 - Math.sin(frame * 0.3) * 14
    : 25 + Math.cos(frame * 0.85) * 18;
  const headTilt =
    emotion === "confusion"
      ? -10 + Math.sin(frame * 0.1) * 4
      : emotion === "proud"
      ? 5
      : emotion === "frustration"
      ? Math.sin(frame * 1.1) * 5
      : 0;
  const blink = frame % 58 >= 54 ? 0.15 : 1.0;
  const glowScale = interpolate(enter, [0, 1], [0.78, 1.0]);
  const parallaxBg = interpolate(frame, [0, 90], [0, -28], { extrapolateRight: "clamp" });

  const bgGradient = psxMode
    ? "radial-gradient(circle at 50% 42%, #192618 0%, #070b08 72%)"
    : "radial-gradient(circle at 50% 42%, #1b1834 0%, #09090f 75%)";

  return (
    <AbsoluteFill style={{ background: bgGradient, overflow: "hidden" }}>
      {/* Parallax 2D Studio Desk / Monitor Backdrop */}
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{
          position: "absolute",
          inset: 0,
          transform: `translateY(${parallaxBg}px)`,
          opacity: 0.72,
        }}
      >
        <rect x="90" y="340" width="900" height="540" rx="28" fill="#111322" stroke={accent} strokeOpacity="0.28" strokeWidth="4" />
        <rect x="125" y="380" width="830" height="440" rx="14" fill="#080912" />
        {/* Stylized 3D grid lines on dev monitor */}
        {Array.from({ length: 7 }).map((_, i) => (
          <line
            key={`m${i}`}
            x1="125"
            y1={430 + i * 56}
            x2="955"
            y2={430 + i * 56}
            stroke={accent}
            strokeOpacity="0.16"
            strokeWidth="2"
          />
        ))}
        {/* Desk surface */}
        <rect x="0" y="1380" width="1080" height="540" fill="#0e0f17" />
        <line x1="0" y1="1380" x2="1080" y2="1380" stroke={accent} strokeOpacity="0.35" strokeWidth="3" />
      </svg>

      {/* Main Rigged 2D SVG Character Actor */}
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          transform: `translate(${jitterX}px, ${breathY + jitterY}px) scale(${glowScale * (0.94 + eased * 0.06)})`,
        }}
      >
        <svg width="680" height="860" viewBox="0 0 680 860">
          {/* Rim Glow */}
          <circle cx="340" cy="400" r="240" fill={accent} opacity="0.11" />

          {/* Hoodie / Torso */}
          <path
            d="M170 760 C175 565, 225 505, 340 505 C455 505, 505 565, 510 760 Z"
            fill="#1e2238"
            stroke={accent}
            strokeWidth="5"
          />
          <path d="M295 510 L340 580 L385 510" fill="none" stroke="#ffffff" strokeOpacity="0.35" strokeWidth="5" strokeLinecap="round" />

          {/* Articulated Left Arm Skeleton (Upper Arm -> Forearm -> Hand) */}
          <g transform={`translate(215, 555) rotate(${leftShoulderDeg})`}>
            <rect x="-18" y="0" width="36" height="105" rx="18" fill="#1e2238" stroke={accent} strokeWidth="4" />
            <g transform={`translate(0, 95) rotate(${emotion === "frustration" ? -35 : 22})`}>
              <rect x="-15" y="0" width="30" height="90" rx="15" fill="#272c48" stroke={accent} strokeWidth="4" />
              <circle cx="0" cy="95" r="20" fill="#fde2cc" stroke="#1e1b2e" strokeWidth="4" />
            </g>
          </g>

          {/* Articulated Right Arm Skeleton (Upper Arm -> Forearm -> Coffee / Fist Prop) */}
          <g transform={`translate(465, 555) rotate(${rightShoulderDeg})`}>
            <rect x="-18" y="0" width="36" height="105" rx="18" fill="#1e2238" stroke={accent} strokeWidth="4" />
            <g transform={`translate(0, 95) rotate(${emotion === "frustration" ? 35 : -24})`}>
              <rect x="-15" y="0" width="30" height="90" rx="15" fill="#272c48" stroke={accent} strokeWidth="4" />
              <circle cx="0" cy="95" r="20" fill="#fde2cc" stroke="#1e1b2e" strokeWidth="4" />
              <rect x="-16" y="88" width="32" height="34" rx="5" fill="#e2e8f0" stroke="#0f172a" strokeWidth="3" />
            </g>
          </g>

          {/* Head Group */}
          <g transform={`translate(340, 340) rotate(${headTilt}) translate(-340, -340)`}>
            {/* Stylized Anime/Creator Hair Back */}
            <path
              d="M195 315 C185 185, 250 115, 340 115 C430 115, 495 185, 485 315 L455 390 L225 390 Z"
              fill="#141626"
              stroke={accent}
              strokeWidth="4"
            />
            {/* Face Base */}
            <rect x="225" y="195" width="230" height="255" rx="95" fill="#fde2cc" stroke="#1e1b2e" strokeWidth="5" />
            {/* Front Bangs */}
            <path
              d="M210 245 C245 155, 435 155, 470 245 C425 215, 385 245, 340 210 C295 245, 255 215, 210 245 Z"
              fill="#141626"
            />

            {/* Eyebrows */}
            {emotion === "frustration" ? (
              <>
                <line x1="262" y1="276" x2="312" y2="294" stroke="#141626" strokeWidth="8" strokeLinecap="round" />
                <line x1="418" y1="276" x2="368" y2="294" stroke="#141626" strokeWidth="8" strokeLinecap="round" />
              </>
            ) : emotion === "confusion" ? (
              <>
                <line x1="262" y1="286" x2="312" y2="274" stroke="#141626" strokeWidth="8" strokeLinecap="round" />
                <line x1="368" y1="292" x2="418" y2="292" stroke="#141626" strokeWidth="8" strokeLinecap="round" />
              </>
            ) : (
              <>
                <line x1="264" y1="280" x2="310" y2="274" stroke="#141626" strokeWidth="7" strokeLinecap="round" />
                <line x1="370" y1="274" x2="416" y2="280" stroke="#141626" strokeWidth="7" strokeLinecap="round" />
              </>
            )}

            {/* Eyes */}
            <g transform={`translate(0, 322) scale(1, ${blink}) translate(0, -322)`}>
              <ellipse cx="288" cy="322" rx="22" ry={emotion === "realization" || emotion === "excitement" ? 26 : 19} fill="#11121c" />
              <ellipse cx="392" cy="322" rx="22" ry={emotion === "realization" || emotion === "excitement" ? 26 : 19} fill="#11121c" />
              <circle cx="295" cy="314" r="6" fill="#ffffff" />
              <circle cx="399" cy="314" r="6" fill="#ffffff" />
            </g>

            {/* Mouth States */}
            {emotion === "frustration" ? (
              <path d="M298 398 Q340 370 382 398 Q340 422 298 398 Z" fill="#8b1e3f" stroke="#141626" strokeWidth="4" />
            ) : emotion === "relief" || emotion === "excitement" || emotion === "proud" ? (
              <path d="M295 384 Q340 424 385 384" fill="none" stroke="#141626" strokeWidth="7" strokeLinecap="round" />
            ) : emotion === "realization" ? (
              <ellipse cx="340" cy="396" rx="16" ry="20" fill="#141626" />
            ) : (
              <path d="M306 392 Q325 382 344 394 T378 392" fill="none" stroke="#141626" strokeWidth="7" strokeLinecap="round" />
            )}

            {/* Floating Emotion Props */}
            {emotion === "confusion" ? (
              <text x="485" y="195" fontSize="84" fontWeight="900" fill={accent} style={{ opacity: 0.8 + 0.2 * Math.sin(frame * 0.25) }}>
                ?
              </text>
            ) : null}
            {emotion === "frustration" ? (
              <path
                d="M475 185 L495 155 M495 185 L515 155"
                stroke={secondary}
                strokeWidth="10"
                strokeLinecap="round"
              />
            ) : null}
            {emotion === "realization" || emotion === "excitement" ? (
              <path d="M510 140 L520 175 L555 185 L520 195 L510 230 L500 195 L465 185 L500 175 Z" fill={accent} />
            ) : null}
          </g>
        </svg>
      </AbsoluteFill>

      {label ? (
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 70, paddingRight: 130, alignItems: "center", pointerEvents: "none" }}>
          <div
            style={{
              backgroundColor: "rgba(10,10,16,0.78)",
              border: `2px solid ${accent}`,
              borderRadius: 16,
              padding: "10px 20px",
              color: "#ffffff",
              fontSize: 30,
              fontWeight: 800,
              textAlign: "center",
            }}
          >
            {label}
          </div>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};

export const SpriteSheetActor: React.FC<{
  spriteSheetFile: string;
  label?: string;
  accent?: string;
  secondary?: string;
  frameCount?: number;
}> = ({
  spriteSheetFile,
  label = "",
  accent = "#FFD60A",
  secondary = "#FF4D6D",
  frameCount = 4,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const stepFps = 7;
  const spriteIdx = Math.floor((frame / fps) * stepFps) % frameCount;
  const bobX = Math.sin(frame * 0.12) * 32;
  const scaleBounce = 1.0 + Math.abs(Math.sin(frame * 0.28)) * 0.06;

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 48%, #16182c 0%, #07080d 78%)",
        justifyContent: "center",
        alignItems: "center",
        overflow: "hidden",
      }}
    >
      {/* Retro Pixel Grid Stage */}
      <svg width="1080" height="1920" viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, opacity: 0.26 }}>
        <rect x="110" y="540" width="860" height="840" rx="26" fill="#0b0c16" stroke={accent} strokeWidth="5" strokeDasharray="16 12" />
        <line x1="140" y1="1180" x2="940" y2="1180" stroke={secondary} strokeWidth="6" />
      </svg>

      {/* Stepped Frame-by-Frame Sprite Animator */}
      <div
        style={{
          width: 460,
          height: 460,
          overflow: "hidden",
          position: "relative",
          transform: `translateX(${bobX}px) scale(${scaleBounce})`,
          imageRendering: "pixelated",
        }}
      >
        <Img
          src={staticFile(spriteSheetFile)}
          style={{
            height: 460,
            width: 460 * frameCount,
            maxWidth: "none",
            transform: `translateX(${-spriteIdx * 460}px)`,
            imageRendering: "pixelated",
          }}
        />
      </div>

      {label ? (
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 70, paddingRight: 130, alignItems: "center", pointerEvents: "none" }}>
          <div style={{ backgroundColor: "rgba(9,10,16,0.86)", border: `3px solid ${accent}`, borderRadius: 16, padding: "10px 24px", color: "#fff", fontSize: 32, fontWeight: 900 }}>
            {label}
          </div>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
