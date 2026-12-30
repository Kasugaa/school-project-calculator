import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";

const ProceduralStage: React.FC<{
  accent: string;
  secondary: string;
  psxMode: boolean;
}> = ({ accent, secondary, psxMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const camX = Math.sin(t * 0.85) * 4.2;
  const camZ = Math.cos(t * 0.85) * 4.2;

  return (
    <group>
      <ambientLight intensity={psxMode ? 0.45 : 0.75} />
      <pointLight position={[camX, 3.2, camZ]} intensity={2.4} color={accent} />
      <pointLight position={[-3.5, -1.5, 2.5]} intensity={1.4} color={secondary} />

      {/* Hero Stylized 3D Wireframe + Solid Artifact Cluster */}
      <group rotation={[t * 0.6, t * 0.9, Math.sin(t) * 0.2]} position={[0, Math.sin(t * 1.8) * 0.25, 0]}>
        <mesh>
          <icosahedronGeometry args={[1.35, psxMode ? 0 : 1]} />
          <meshStandardMaterial color={accent} roughness={0.35} metalness={0.45} flatShading />
        </mesh>
        <mesh scale={[1.22, 1.22, 1.22]}>
          <icosahedronGeometry args={[1.35, 0]} />
          <meshBasicMaterial color="#ffffff" wireframe transparent opacity={0.35} />
        </mesh>
      </group>

      {/* Orbiting Stylized Cubes (represent 3D asset packs / modular blocks) */}
      {Array.from({ length: 6 }).map((_, idx) => {
        const ang = t * 1.1 + (idx * Math.PI * 2) / 6;
        const rad = 2.6 + Math.sin(t * 2 + idx) * 0.25;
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

      {/* Floor wireframe horizon grid */}
      <gridHelper args={[24, 24, accent, "#27272a"]} position={[0, -2.1, 0]} />
    </group>
  );
};

export const ThreeScene: React.FC<{
  accent?: string;
  secondary?: string;
  psxMode?: boolean;
}> = ({ accent = "#FFD60A", secondary = "#FF4D6D", psxMode = false }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: psxMode ? "#06080a" : "#0b0b12" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ position: [0, 0.9, 6.2], fov: 48 }}
      >
        <ProceduralStage accent={accent} secondary={secondary} psxMode={psxMode} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
