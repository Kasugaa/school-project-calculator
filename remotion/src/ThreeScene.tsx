import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";

export type ThreeSceneVariant = "glitch_clones" | "psx_alley" | "prop_turntable" | "matrix_showcase";

const GlitchClonesDiorama: React.FC<{ accent: string; secondary: string; t: number }> = ({ accent, secondary, t }) => {
  const glitchStart = 0.55;
  return (
    <group>
      <ambientLight intensity={0.6} />
      <pointLight position={[Math.sin(t * 1.4) * 4, 4.2, 3.5]} intensity={2.6} color={accent} />
      <pointLight position={[-3.5, 1.5, 2.5]} intensity={1.8} color={secondary} />

      {/* Crowd of 12 identical grey clone mannequins that clip/explode downward */}
      {Array.from({ length: 12 }).map((_, idx) => {
        const col = (idx % 4) - 1.5;
        const row = Math.floor(idx / 4) - 1.0;
        const jitter = t > glitchStart ? Math.sin(t * 18 + idx * 1.9) * 0.25 : 0;
        const sinkY = t > glitchStart ? -Math.pow(t - glitchStart, 1.4) * (1.2 + (idx % 3) * 0.8) : 0;
        const tilt = t > glitchStart ? (idx % 2 === 0 ? 1 : -1) * (t - glitchStart) * 2.4 : 0;
        return (
          <group
            key={`clone-${idx}`}
            position={[col * 1.35 + jitter, -0.45 + sinkY, row * 1.45]}
            rotation={[tilt * 0.6, t * 0.5 + idx, tilt]}
          >
            {/* Torso */}
            <mesh position={[0, 0.45, 0]}>
              <capsuleGeometry args={[0.24, 0.55, 4, 8]} />
              <meshStandardMaterial color={t > glitchStart && idx % 3 === 0 ? secondary : "#71717a"} flatShading />
            </mesh>
            {/* Blank grey mannequin head */}
            <mesh position={[0, 1.15, 0]}>
              <sphereGeometry args={[0.23, 8, 8]} />
              <meshStandardMaterial color="#a1a1aa" flatShading />
            </mesh>
          </group>
        );
      })}
      <gridHelper args={[24, 24, t > glitchStart ? secondary : accent, "#27272a"]} position={[0, -1.2, 0]} />
    </group>
  );
};

const PsxAlleyDiorama: React.FC<{ accent: string; secondary: string; t: number }> = ({ accent, secondary, t }) => {
  const flicker = Math.sin(t * 24) > -0.2 ? 2.8 : 0.4;
  return (
    <group position={[0, -0.6, t * 1.4]}>
      <ambientLight intensity={0.28} />
      <pointLight position={[0, 3.2, -t * 1.4 + 2]} intensity={flicker} color={accent} />
      <pointLight position={[0, 2.0, -3.5]} intensity={1.8} color={secondary} />

      {/* 6 Low-Poly Derelict Alley Blocks + Neon Window Slits */}
      {[-3, -1, 1].map((zPos, i) => (
        <React.Fragment key={`b-${i}`}>
          <group position={[-2.6, 1.4, zPos * 2.2]}>
            <mesh>
              <boxGeometry args={[2.0, 4.4 + (i % 2), 2.2]} />
              <meshStandardMaterial color="#18181b" flatShading />
            </mesh>
            <mesh position={[1.02, 0.4, 0]}>
              <boxGeometry args={[0.05, 0.6, 0.9]} />
              <meshBasicMaterial color={i % 2 === 0 ? secondary : accent} />
            </mesh>
          </group>
          <group position={[2.6, 1.6, zPos * 2.2 - 0.6]}>
            <mesh>
              <boxGeometry args={[2.0, 4.8 - (i % 2), 2.2]} />
              <meshStandardMaterial color="#141923" flatShading />
            </mesh>
            <mesh position={[-1.02, -0.2, 0]}>
              <boxGeometry args={[0.05, 0.5, 0.8]} />
              <meshBasicMaterial color={accent} />
            </mesh>
          </group>
        </React.Fragment>
      ))}
      <gridHelper args={[32, 32, accent, "#18241d"]} position={[0, -1.0, -2]} />
    </group>
  );
};

const ProceduralStage: React.FC<{
  accent: string;
  secondary: string;
  psxMode: boolean;
  variant: ThreeSceneVariant;
}> = ({ accent, secondary, psxMode, variant }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  if (variant === "glitch_clones") {
    return <GlitchClonesDiorama accent={accent} secondary={secondary} t={t} />;
  }
  if (variant === "psx_alley" || (psxMode && variant === "matrix_showcase")) {
    return <PsxAlleyDiorama accent={accent} secondary={secondary} t={t} />;
  }

  const camX = Math.sin(t * 0.9) * 4.2;
  const camZ = Math.cos(t * 0.9) * 4.2;

  return (
    <group>
      <ambientLight intensity={psxMode ? 0.45 : 0.78} />
      <pointLight position={[camX, 3.2, camZ]} intensity={2.4} color={accent} />
      <pointLight position={[-3.5, -1.5, 2.5]} intensity={1.6} color={secondary} />

      <group rotation={[t * 0.6, t * 0.95, Math.sin(t) * 0.2]} position={[0, Math.sin(t * 1.8) * 0.25, 0]}>
        <mesh>
          <torusKnotGeometry args={[1.0, 0.32, 64, 10]} />
          <meshStandardMaterial color={accent} roughness={0.3} metalness={0.55} flatShading />
        </mesh>
        <mesh scale={[1.25, 1.25, 1.25]}>
          <icosahedronGeometry args={[1.35, 0]} />
          <meshBasicMaterial color="#ffffff" wireframe transparent opacity={0.3} />
        </mesh>
      </group>

      {Array.from({ length: 6 }).map((_, idx) => {
        const ang = t * 1.2 + (idx * Math.PI * 2) / 6;
        const rad = 2.65 + Math.sin(t * 2 + idx) * 0.25;
        return (
          <mesh
            key={idx}
            position={[Math.cos(ang) * rad, Math.sin(t * 1.6 + idx) * 0.7, Math.sin(ang) * rad]}
            rotation={[t + idx, t * 0.7, 0]}
          >
            <boxGeometry args={[0.42, 0.42, 0.42]} />
            <meshStandardMaterial color={idx % 2 === 0 ? secondary : "#e4e4e7"} flatShading />
          </mesh>
        );
      })}
      <gridHelper args={[24, 24, accent, "#27272a"]} position={[0, -2.1, 0]} />
    </group>
  );
};

export const ThreeScene: React.FC<{
  accent?: string;
  secondary?: string;
  psxMode?: boolean;
  variant?: ThreeSceneVariant;
}> = ({ accent = "#FFD60A", secondary = "#FF4D6D", psxMode = false, variant = "prop_turntable" }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: psxMode ? "#06080a" : "#0b0b12" }}>
      <ThreeCanvas width={width} height={height} camera={{ position: [0, 1.15, 6.4], fov: 48 }}>
        <ProceduralStage accent={accent} secondary={secondary} psxMode={psxMode} variant={variant} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
