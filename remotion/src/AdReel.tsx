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
import { AnimatedCharacter2D, EmotionState, SpriteSheetActor } from "./AnimatedCharacter2D";
import { Parallax25DScene } from "./Parallax25DScene";
import { ThreeScene, ThreeSceneVariant } from "./ThreeScene";
import { MotionVFXLayer, VFXMode } from "./MotionVFXLayer";

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface ContinuityShotSpec {
  clipFile: string;
  durationSec: number;
  shotType?: string;
}

export interface SceneSpec {
  stage: string;
  durationSec: number;
  visualMethod:
    | "continuity_sequence"
    | "parallax_25d"
    | "three_js_3d"
    | "three_js_cinematic"
    | "skeletal_2d_character"
    | "animated_character_2d"
    | "sprite_animation_2d"
    | "reaction_clip_mp4"
    | "reaction_actor"
    | "ai_generated_visual"
    | "ai_scene_frame"
    | "motion_vfx_editorial"
    | "kinetic_editorial"
    | "psx_horror_crt"
    | "real_footage_showcase"
    | "product_showcase";
  emotion?: EmotionState;
  label?: string;
  clipFile?: string;
  continuityClips?: ContinuityShotSpec[];
  spriteSheetFile?: string;
  threeVariant?: ThreeSceneVariant;
  vfxMode?: VFXMode;
  sfxFile?: string;
}

export interface AdReelProps {
  productClips: string[];
  reactionClips: string[];
  layoutStyle?: "storyboard_director" | "vector_burst" | "native_raw" | "fast_montage" | "story_hook" | "split_showcase" | "meme_interrupt" | "ps1_retro" | "story_gif_arc";
  scenes?: SceneSpec[];
  svgType?: "crash" | "ghosted" | "clock";
  captions: WordTiming[];
  hookLine?: string;
  ctaKeyword: string;
  urgencyText?: string;
  logoFiles?: string[];
  musicFile?: string;
  voiceFile?: string;
  sfxHook?: string;
  sfxReveal?: string;
  sfxCta?: string;
  durationSec: number;
  variantSeed?: number;
}

const PALETTES = [
  { accent: "#FFD60A", secondary: "#FF4D6D", bgTint: "#1a1400" },
  { accent: "#00F5D4", secondary: "#FFD60A", bgTint: "#001a16" },
  { accent: "#FF9F1C", secondary: "#00BBF9", bgTint: "#1a0f00" },
];

const isVideoExt = (name: string) => /\.(mp4|mov|webm|mkv)$/i.test(name);

const KenBurnsIllustration: React.FC<{ srcName: string; label?: string; accent: string }> = ({
  srcName,
  label = "",
  accent,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const zoom = interpolate(frame, [0, Math.max(30, durationInFrames)], [1.0, 1.16], { extrapolateRight: "clamp" });
  const panY = interpolate(frame, [0, Math.max(30, durationInFrames)], [12, -16], { extrapolateRight: "clamp" });
  const src = staticFile(srcName);

  return (
    <AbsoluteFill style={{ backgroundColor: "#08080e", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${zoom}) translateY(${panY}px)` }}>
        {isVideoExt(srcName) ? (
          <OffthreadVideo src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} muted />
        ) : (
          <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        )}
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          background: "linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.08) 40%, rgba(0,0,0,0.72) 100%)",
        }}
      />
      {label ? (
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 70, paddingRight: 120, alignItems: "center", pointerEvents: "none" }}>
          <div style={{ backgroundColor: "rgba(10,10,18,0.85)", border: `3px solid ${accent}`, borderRadius: 16, padding: "10px 22px", color: "#fff", fontSize: 32, fontWeight: 900, letterSpacing: 1 }}>
            {label}
          </div>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};

const MultiCutProductScene: React.FC<{
  clips: string[];
  startIdx?: number;
  cutSec?: number;
}> = ({ clips, startIdx = 0, cutSec = 1.5 }) => {
  const { fps, durationInFrames } = useVideoConfig();
  if (clips.length === 0) return null;
  const cutFrames = Math.max(24, Math.round(fps * cutSec));
  const cuts = Math.max(1, Math.ceil(durationInFrames / cutFrames));
  return (
    <AbsoluteFill>
      {Array.from({ length: cuts }).map((_, cIdx) => {
        const from = cIdx * cutFrames;
        const dur = Math.min(cutFrames, durationInFrames - from);
        if (dur <= 0) return null;
        const chosen = clips[(startIdx + cIdx) % clips.length];
        return (
          <Sequence key={`mc-${cIdx}`} from={from} durationInFrames={dur}>
            <ChaoticClipScene srcName={chosen} whipDir={cIdx % 2 === 0 ? 1 : -1} clearProduct />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

const MovingVectorBackdrop: React.FC<{ accent: string; secondary: string; seed: number }> = ({
  accent,
  secondary,
  seed,
}) => {
  const frame = useCurrentFrame();
  const rot = frame * 0.6 + seed * 35;
  const driftX = Math.sin(frame * 0.04) * 40;
  const driftY = Math.cos(frame * 0.03) * 40;

  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden" }}>
      {/* Rotating geometric grid */}
      <svg
        width="1400"
        height="2200"
        viewBox="0 0 1400 2200"
        style={{
          position: "absolute",
          left: -160 + driftX,
          top: -140 + driftY,
          opacity: 0.14,
          transform: `rotate(${rot * 0.15}deg)`,
        }}
      >
        {Array.from({ length: 12 }).map((_, i) => (
          <line
            key={`h${i}`}
            x1="0"
            y1={i * 190}
            x2="1400"
            y2={i * 190}
            stroke={accent}
            strokeWidth="3"
            strokeDasharray="18 24"
          />
        ))}
        {Array.from({ length: 8 }).map((_, i) => (
          <line
            key={`v${i}`}
            x1={i * 190}
            y1="0"
            x2={i * 190}
            y2="2200"
            stroke={secondary}
            strokeWidth="3"
            strokeDasharray="18 24"
          />
        ))}
      </svg>

      {/* Floating procedural particles (stars, crosses, circles) */}
      {Array.from({ length: 14 }).map((_, i) => {
        const px = ((i * 173 + seed * 97) % 980) + 50;
        const py = ((i * 251 + frame * (2.2 + (i % 4))) % 1920);
        const pRot = frame * (2 + (i % 3));
        const color = i % 2 === 0 ? accent : secondary;
        return (
          <svg
            key={`p${i}`}
            width="36"
            height="36"
            viewBox="0 0 36 36"
            style={{
              position: "absolute",
              left: px,
              top: py,
              opacity: 0.45,
              transform: `rotate(${pRot}deg)`,
            }}
          >
            {i % 3 === 0 ? (
              <path d="M18 3 L21 15 L33 18 L21 21 L18 33 L15 21 L3 18 L15 15 Z" fill={color} />
            ) : i % 3 === 1 ? (
              <path d="M8 8 L28 28 M28 8 L8 28" stroke={color} strokeWidth="5" strokeLinecap="round" />
            ) : (
              <circle cx="18" cy="18" r="8" fill="none" stroke={color} strokeWidth="4" />
            )}
          </svg>
        );
      })}
    </AbsoluteFill>
  );
};

const ChaoticClipScene: React.FC<{
  srcName: string;
  whipDir?: number;
  clearProduct?: boolean;
}> = ({ srcName, whipDir = 1, clearProduct = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const src = staticFile(srcName);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 220 } });
  const tx = interpolate(enter, [0, 1], [whipDir * 140, 0]);
  const scale = clearProduct ? 1.0 : interpolate(enter, [0, 1], [1.14, 1.0]);
  const flash = frame < 3 ? 0.35 : 0;
  const MediaEl = isVideoExt(srcName) ? OffthreadVideo : Img;

  return (
    <AbsoluteFill style={{ backgroundColor: "#09090b" }}>
      {/* Blurred ambient background fill so 1:1 / 16:9 clips never get zoomed-in or cropped */}
      <AbsoluteFill style={{ transform: "scale(1.14)", filter: "blur(28px) brightness(0.42)", overflow: "hidden" }}>
        <MediaEl src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} muted />
      </AbsoluteFill>
      {/* Full uncropped foreground clip (9:16 fills edge-to-edge; 1:1 / 16:9 stays 100% visible) */}
      <AbsoluteFill style={{ transform: `translateX(${tx}px) scale(${scale})` }}>
        <MediaEl src={src} style={{ width: "100%", height: "100%", objectFit: "contain" }} muted />
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          background: clearProduct
            ? "linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0) 24%, rgba(0,0,0,0) 74%, rgba(0,0,0,0.65) 100%)"
            : "linear-gradient(180deg, rgba(0,0,0,0.58) 0%, rgba(0,0,0,0.12) 30%, rgba(0,0,0,0.18) 70%, rgba(0,0,0,0.75) 100%)",
        }}
      />
      {flash > 0 ? <AbsoluteFill style={{ backgroundColor: "#ffffff", opacity: flash }} /> : null}
    </AbsoluteFill>
  );
};

const ComicBurstHook: React.FC<{ accent: string; secondary: string }> = ({ accent, secondary }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 10, stiffness: 240 } });
  const rot = frame * 1.8;
  const scribbleDash = interpolate(frame, [0, 18], [400, 0], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ pointerEvents: "none", justifyContent: "flex-start", alignItems: "center", paddingTop: 110 }}>
      <svg
        width="320"
        height="180"
        viewBox="0 0 320 180"
        style={{ transform: `scale(${pop}) rotate(${Math.sin(rot * 0.08) * 6}deg)`, opacity: 0.92 }}
      >
        <polygon
          points="160,8 190,56 248,26 232,82 302,94 240,126 266,172 200,148 160,176 120,148 54,172 80,126 18,94 88,82 72,26 130,56"
          fill={secondary}
          stroke="#000"
          strokeWidth="6"
        />
        <text x="160" y="106" textAnchor="middle" fill="#fff" fontSize="34" fontWeight="900">
          WAIT...
        </text>
      </svg>
      <svg width="460" height="34" viewBox="0 0 460 34" style={{ marginTop: -12 }}>
        <path
          d="M12 18 Q 120 4, 230 20 T 448 14"
          fill="none"
          stroke={accent}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray="400"
          strokeDashoffset={scribbleDash}
        />
      </svg>
    </AbsoluteFill>
  );
};

const DramaticRevealOverlay: React.FC<{
  kind: "crash" | "ghosted" | "clock";
  accent: string;
  secondary: string;
}> = ({ kind, accent, secondary }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 10, stiffness: 260 } });
  const shake = Math.sin(frame * 1.9) * 10;

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        backgroundColor: "rgba(9, 9, 11, 0.58)",
        paddingLeft: 60,
        paddingRight: 110,
      }}
    >
      <div
        style={{
          transform: `translateX(${shake}px) rotate(-3deg) scale(${interpolate(pop, [0, 1], [1.4, 1])})`,
          opacity: pop,
        }}
      >
        {kind === "crash" ? (
          <svg width="260" height="190" viewBox="0 0 260 190">
            <rect x="10" y="10" width="240" height="170" rx="22" fill="#18181b" stroke={secondary} strokeWidth="8" />
            <rect x="10" y="10" width="240" height="44" rx="16" fill={secondary} />
            <path d="M100 84 L160 144 M160 84 L100 144" stroke={secondary} strokeWidth="16" strokeLinecap="round" />
          </svg>
        ) : kind === "ghosted" ? (
          <svg width="260" height="170" viewBox="0 0 260 170">
            <rect x="12" y="12" width="236" height="146" rx="24" fill="#18181b" stroke={accent} strokeWidth="8" />
            <text x="130" y="104" textAnchor="middle" fill={accent} fontSize="72" fontWeight="900">
              $500+
            </text>
          </svg>
        ) : (
          <svg width="210" height="210" viewBox="0 0 210 210">
            <circle cx="105" cy="105" r="88" fill="#18181b" stroke={accent} strokeWidth="10" />
            <line x1="105" y1="105" x2="105" y2="42" stroke="#fff" strokeWidth="10" strokeLinecap="round" />
            <line x1="105" y1="105" x2="152" y2="128" stroke={secondary} strokeWidth="10" strokeLinecap="round" />
          </svg>
        )}
      </div>
    </AbsoluteFill>
  );
};

const WordSyncedCaptions: React.FC<{
  captions: WordTiming[];
  accent: string;
  secondary: string;
  stopAtSec: number;
}> = ({ captions, accent, secondary, stopAtSec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const curSec = frame / fps;
  if (curSec >= stopAtSec || captions.length === 0) return null;

  // Group into 3-word punch chunks
  const chunkSize = 3;
  let activeChunkIdx = -1;
  for (let i = 0; i < captions.length; i += chunkSize) {
    const ch = captions.slice(i, i + chunkSize);
    const start = ch[0].start;
    const end = ch[ch.length - 1].end + 0.12;
    if (curSec >= start && curSec <= end) {
      activeChunkIdx = i;
      break;
    }
  }
  if (activeChunkIdx < 0) return null;
  const chunk = captions.slice(activeChunkIdx, activeChunkIdx + chunkSize);
  const localFrame = Math.max(0, Math.round((curSec - chunk[0].start) * fps));
  const pop = spring({ frame: localFrame, fps, config: { damping: 12, stiffness: 260 } });
  const tilt = (activeChunkIdx % 2 === 0 ? -2.5 : 2.5) * interpolate(pop, [0, 1], [1.6, 1]);

  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: 470,
        paddingLeft: 70,
        paddingRight: 135,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          position: "relative",
          transform: `scale(${interpolate(pop, [0, 1], [1.28, 1])}) rotate(${tilt}deg)`,
          textAlign: "center",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: 32,
          rowGap: 14,
        }}
      >
        {chunk.map((w, idx) => {
          const isSpoken = curSec >= w.start && curSec <= w.end + 0.08;
          return (
            <span
              key={`${activeChunkIdx}-${idx}`}
              style={{
                position: "relative",
                fontSize: 64,
                fontWeight: 900,
                textTransform: "uppercase",
                color: isSpoken ? accent : "#FFFFFF",
                transform: isSpoken ? "translateY(-4px) scale(1.06)" : "scale(1)",
                padding: "0 4px",
                textShadow: `4px 4px 0 ${secondary}, 0 6px 20px rgba(0,0,0,0.98)`,
                letterSpacing: -0.5,
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export const AdReel: React.FC<AdReelProps> = ({
  productClips,
  reactionClips,
  layoutStyle = "vector_burst",
  scenes = [],
  svgType = "crash",
  captions,
  hookLine = "",
  ctaKeyword,
  urgencyText = "",
  logoFiles = [],
  musicFile,
  voiceFile,
  sfxHook = "",
  sfxReveal = "",
  sfxCta = "",
  variantSeed = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const pal = PALETTES[variantSeed % PALETTES.length];
  const pClips = productClips.length > 0 ? productClips : reactionClips;
  const rClips = reactionClips.length > 0 ? reactionClips : pClips;

  // Style Studio: Multi-method Storyboard Director (combines AnimatedCharacter2D, Three.js 3D, PSX CRT, Kinetic Editorial, Reaction GIFs, and Product Footage per beat)
  if (layoutStyle === "storyboard_director" && scenes.length > 0) {
    const totalSpecSec = Math.max(1, scenes.reduce((acc, s) => acc + (s.durationSec || 2.0), 0));
    let cursorFrame = 0;
    const timeline = scenes.map((sc, idx) => {
      const fCount = idx === scenes.length - 1
        ? Math.max(15, durationInFrames - cursorFrame)
        : Math.max(15, Math.round(((sc.durationSec || 2.0) / totalSpecSec) * durationInFrames));
      const from = cursorFrame;
      cursorFrame += fCount;
      return { ...sc, from, durFrames: fCount };
    });
    const ctaStart = Math.max(fps * 3, durationInFrames - Math.round(fps * 1.6));

    return (
      <AbsoluteFill style={{ backgroundColor: "#08080c", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.80} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}

        {timeline.map((sc, idx) => (
          <Sequence key={`sc-${idx}`} from={sc.from} durationInFrames={sc.durFrames}>
            {sc.sfxFile ? (
              <Sequence from={0} durationInFrames={Math.min(55, sc.durFrames)}>
                <Audio src={staticFile(sc.sfxFile)} volume={0.48} />
              </Sequence>
            ) : null}

            {sc.visualMethod === "continuity_sequence" && sc.continuityClips && sc.continuityClips.length > 0 ? (() => {
              const totalSubSec = Math.max(0.5, sc.continuityClips.reduce((acc, c) => acc + (c.durationSec || 1.5), 0));
              let subCur = 0;
              return (
                <AbsoluteFill style={{ backgroundColor: "#06070c" }}>
                  {sc.continuityClips.map((cc, ci) => {
                    const cFrames = ci === sc.continuityClips!.length - 1
                      ? Math.max(10, sc.durFrames - subCur)
                      : Math.max(10, Math.round(((cc.durationSec || 1.5) / totalSubSec) * sc.durFrames));
                    const cFrom = subCur;
                    subCur += cFrames;
                    const MediaEl = isVideoExt(cc.clipFile) ? OffthreadVideo : Img;
                    return (
                      <Sequence key={`cs-${idx}-${ci}`} from={cFrom} durationInFrames={cFrames}>
                        <AbsoluteFill>
                          <MediaEl src={staticFile(cc.clipFile)} style={{ width: "100%", height: "100%", objectFit: "cover" }} muted />
                        </AbsoluteFill>
                      </Sequence>
                    );
                  })}
                </AbsoluteFill>
              );
            })() : sc.visualMethod === "parallax_25d" ? (
              <Parallax25DScene
                bgSrcName={sc.clipFile || ""}
                label={sc.label || ""}
                accent={pal.accent}
                secondary={pal.secondary}
                psxMode={sc.vfxMode === "crt_horror"}
              />
            ) : sc.visualMethod === "sprite_animation_2d" ? (
              <SpriteSheetActor
                spriteSheetFile={sc.spriteSheetFile || "dev_chibi_sheet.png"}
                label={sc.label || ""}
                accent={pal.accent}
                secondary={pal.secondary}
              />
            ) : sc.visualMethod === "ai_scene_frame" || sc.visualMethod === "ai_generated_visual" ? (
              sc.clipFile ? (
                <Parallax25DScene
                  bgSrcName={sc.clipFile}
                  label={sc.label || ""}
                  accent={pal.accent}
                  secondary={pal.secondary}
                />
              ) : (
                <AnimatedCharacter2D emotion={sc.emotion || "confusion"} label={sc.label || ""} accent={pal.accent} secondary={pal.secondary} />
              )
            ) : sc.visualMethod === "animated_character_2d" || sc.visualMethod === "skeletal_2d_character" ? (
              <AnimatedCharacter2D
                emotion={sc.emotion || "confusion"}
                label={sc.label || ""}
                accent={pal.accent}
                secondary={pal.secondary}
                psxMode={sc.vfxMode === "crt_horror"}
              />
            ) : sc.visualMethod === "three_js_cinematic" || sc.visualMethod === "three_js_3d" ? (
              <ThreeScene
                accent={pal.accent}
                secondary={pal.secondary}
                psxMode={sc.stage === "hook" || sc.vfxMode === "crt_horror"}
                variant={sc.threeVariant || (sc.stage === "conflict" ? "glitch_clones" : "prop_turntable")}
              />
            ) : sc.visualMethod === "psx_horror_crt" ? (
              <AbsoluteFill>
                {sc.clipFile || pClips.length > 0 ? (
                  <ChaoticClipScene srcName={sc.clipFile || pClips[idx % pClips.length]} whipDir={0} clearProduct />
                ) : (
                  <ThreeScene accent="#9EF01A" secondary="#FF4D6D" psxMode variant="psx_alley" />
                )}
                <MotionVFXLayer mode="crt_horror" accent="#9EF01A" secondary="#FF4D6D" />
              </AbsoluteFill>
            ) : sc.visualMethod === "kinetic_editorial" || sc.visualMethod === "motion_vfx_editorial" ? (
              <AbsoluteFill>
                {pClips.length > 0 ? (
                  <ChaoticClipScene srcName={sc.clipFile || pClips[idx % pClips.length]} whipDir={1} clearProduct />
                ) : (
                  <ThreeScene accent={pal.accent} secondary={pal.secondary} variant={sc.threeVariant || "matrix_showcase"} />
                )}
                <MotionVFXLayer
                  mode={sc.vfxMode || "kinetic_mask"}
                  accent={pal.accent}
                  secondary={pal.secondary}
                  label={idx < timeline.length - 1 ? sc.label || "" : ""}
                />
              </AbsoluteFill>
            ) : sc.visualMethod === "reaction_actor" || sc.visualMethod === "reaction_clip_mp4" ? (
              sc.clipFile && rClips.includes(sc.clipFile) ? (
                <ChaoticClipScene srcName={sc.clipFile} whipDir={-1} />
              ) : reactionClips.length > 0 ? (
                <ChaoticClipScene srcName={reactionClips[idx % reactionClips.length]} whipDir={-1} />
              ) : (
                <SpriteSheetActor
                  spriteSheetFile={sc.spriteSheetFile || "dev_chibi_sheet.png"}
                  label={sc.label || ""}
                  accent={pal.accent}
                  secondary={pal.secondary}
                />
              )
            ) : (
              pClips.length > 0 ? (
                <MultiCutProductScene clips={pClips} startIdx={idx} cutSec={1.5} />
              ) : (
                <ThreeScene accent={pal.accent} secondary={pal.secondary} variant="prop_turntable" />
              )
            )}
            {sc.vfxMode && sc.vfxMode !== "clean" && sc.visualMethod !== "kinetic_editorial" && sc.visualMethod !== "motion_vfx_editorial" && sc.visualMethod !== "psx_horror_crt" ? (
              <MotionVFXLayer mode={sc.vfxMode} accent={pal.accent} secondary={pal.secondary} />
            ) : null}
          </Sequence>
        ))}

        {logoFiles.length > 0 ? (() => {
          const logoFrom =
            timeline.find((s) => s.visualMethod === "real_footage_showcase" || s.visualMethod === "product_showcase")?.from ??
            Math.round(ctaStart * 0.72);
          return (
            <Sequence from={logoFrom} durationInFrames={Math.max(15, durationInFrames - logoFrom)}>
              <AbsoluteFill style={{ justifyContent: "flex-start", alignItems: "center", paddingTop: 155, paddingLeft: 70, paddingRight: 130, pointerEvents: "none" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 22, backgroundColor: "rgba(255,255,255,0.92)", padding: "10px 24px", borderRadius: 999 }}>
                  {logoFiles.map((lf, i) => (
                    <Img key={i} src={staticFile(lf)} style={{ height: 38, width: "auto", objectFit: "contain" }} />
                  ))}
                </div>
              </AbsoluteFill>
            </Sequence>
          );
        })() : null}

        <WordSyncedCaptions captions={captions} accent={pal.accent} secondary="#000000" stopAtSec={ctaStart / fps} />

        <Sequence from={ctaStart} durationInFrames={Math.max(15, durationInFrames - ctaStart)}>
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.34)" }}>
            <div style={{ fontSize: 78, fontWeight: 900, color: "#FFFFFF", textAlign: "center", textShadow: "0 6px 24px rgba(0,0,0,0.98)" }}>
              Comment <span style={{ color: pal.accent }}>&ldquo;{ctaKeyword.toUpperCase()}&rdquo;</span>
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style A: fast_montage (7-9s ultra-short rapid cuts, music-first, minimal IG-native text)
  if (layoutStyle === "fast_montage") {
    const cutFrames = Math.max(20, Math.round(fps * 0.85));
    const count = Math.max(1, Math.ceil(durationInFrames / cutFrames));
    const ctaStart = Math.max(fps * 3, durationInFrames - Math.round(fps * 2.4));
    const revealFrame = Math.min(ctaStart - 15, Math.round(fps * 1.7));
    return (
      <AbsoluteFill style={{ backgroundColor: "#09090b", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={0.85} loop /> : null}
        {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.55} /></Sequence> : null}
        {sfxReveal && revealFrame > 0 ? <Sequence from={revealFrame} durationInFrames={Math.min(60, durationInFrames - revealFrame)}><Audio src={staticFile(sfxReveal)} volume={0.50} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.55} /></Sequence> : null}
        {Array.from({ length: count }).map((_, idx) => {
          const from = idx * cutFrames;
          const dur = Math.min(cutFrames, durationInFrames - from);
          if (dur <= 0 || pClips.length === 0) return null;
          return (
            <Sequence key={idx} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={pClips[idx % pClips.length]} whipDir={idx % 2 === 0 ? 1 : -1} clearProduct />
            </Sequence>
          );
        })}
        {hookLine ? (
          <Sequence from={0} durationInFrames={ctaStart}>
            <AbsoluteFill style={{ paddingTop: 210, paddingLeft: 70, paddingRight: 130, alignItems: "center" }}>
              <div style={{ fontSize: 44, fontWeight: 900, color: "#fff", textAlign: "center", textShadow: "0 4px 16px rgba(0,0,0,0.98)" }}>
                {hookLine}
              </div>
            </AbsoluteFill>
          </Sequence>
        ) : null}
        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.28)" }}>
            <div style={{ fontSize: 78, fontWeight: 900, color: "#FFD60A", textAlign: "center", textShadow: "0 6px 22px rgba(0,0,0,0.98)" }}>
              Comment &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style B: native_raw (organic IG Reel look — zero vector clutter, clean full-screen clips + word captions)
  if (layoutStyle === "native_raw" || layoutStyle === "story_hook") {
    const cutFrames = Math.max(28, Math.round(fps * 1.25));
    const count = Math.max(1, Math.ceil(durationInFrames / cutFrames));
    const ctaStart = Math.max(fps * 4, durationInFrames - Math.round(fps * 2.8));
    const revealFrame = Math.min(ctaStart - 15, Math.round(fps * 2.5));
    return (
      <AbsoluteFill style={{ backgroundColor: "#09090b", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.80} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
        {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.48} /></Sequence> : null}
        {sfxReveal && revealFrame > 0 ? <Sequence from={revealFrame} durationInFrames={Math.min(60, durationInFrames - revealFrame)}><Audio src={staticFile(sfxReveal)} volume={0.45} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.50} /></Sequence> : null}
        {Array.from({ length: count }).map((_, idx) => {
          const from = idx * cutFrames;
          const dur = Math.min(cutFrames, durationInFrames - from);
          if (dur <= 0 || pClips.length === 0) return null;
          return (
            <Sequence key={idx} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={pClips[idx % pClips.length]} whipDir={0} clearProduct />
            </Sequence>
          );
        })}
        {layoutStyle === "story_hook" && hookLine ? (
          <Sequence from={0} durationInFrames={ctaStart}>
            <AbsoluteFill style={{ paddingTop: 190, paddingLeft: 75, paddingRight: 135, alignItems: "center" }}>
              <div style={{ fontSize: 40, fontWeight: 800, color: "#fff", textAlign: "center", textShadow: "0 4px 16px rgba(0,0,0,0.98)" }}>
                {hookLine}
              </div>
            </AbsoluteFill>
          </Sequence>
        ) : null}
        <WordSyncedCaptions captions={captions} accent="#FFD60A" secondary="#000000" stopAtSec={ctaStart / fps} />
        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.28)" }}>
            <div style={{ fontSize: 76, fontWeight: 900, color: "#FFFFFF", textAlign: "center", textShadow: "0 6px 24px rgba(0,0,0,0.98)" }}>
              Comment <span style={{ color: "#FFD60A" }}>&ldquo;{ctaKeyword.toUpperCase()}&rdquo;</span>
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style B2: split_showcase (2026 IG clean dark header + crisp framed 3D showcase + audio bars)
  if (layoutStyle === "split_showcase") {
    const cutFrames = Math.max(24, Math.round(fps * 1.15));
    const count = Math.max(1, Math.ceil(durationInFrames / cutFrames));
    const ctaStart = Math.max(fps * 3, durationInFrames - Math.round(fps * 2.6));
    const revealFrame = Math.min(ctaStart - 15, Math.round(fps * 2.0));
    return (
      <AbsoluteFill style={{ backgroundColor: "#0a0a0c", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.18 : 0.82} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
        {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.50} /></Sequence> : null}
        {sfxReveal && revealFrame > 0 ? <Sequence from={revealFrame} durationInFrames={Math.min(60, durationInFrames - revealFrame)}><Audio src={staticFile(sfxReveal)} volume={0.48} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.52} /></Sequence> : null}
        {Array.from({ length: count }).map((_, idx) => {
          const from = idx * cutFrames;
          const dur = Math.min(cutFrames, durationInFrames - from);
          if (dur <= 0 || pClips.length === 0) return null;
          return (
            <Sequence key={idx} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={pClips[idx % pClips.length]} whipDir={idx % 2 === 0 ? 1 : -1} clearProduct />
            </Sequence>
          );
        })}
        {/* Top IG-native headline card */}
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 70, paddingRight: 130, alignItems: "center", pointerEvents: "none" }}>
          <div style={{ backgroundColor: "rgba(15,15,20,0.86)", border: `2px solid ${pal.accent}`, borderRadius: 20, padding: "14px 24px", textAlign: "center" }}>
            <div style={{ fontSize: 38, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15 }}>
              {hookLine || ctaKeyword.toUpperCase()}
            </div>
            <div style={{ display: "flex", justifyContent: "center", gap: 6, marginTop: 10, height: 18, alignItems: "flex-end" }}>
              {Array.from({ length: 12 }).map((_, bi) => {
                const h = 4 + Math.abs(Math.sin(frame * 0.35 + bi * 0.9)) * 14;
                return <div key={bi} style={{ width: 5, height: h, borderRadius: 3, backgroundColor: pal.accent }} />;
              })}
            </div>
          </div>
        </AbsoluteFill>
        <WordSyncedCaptions captions={captions} accent={pal.accent} secondary="#000000" stopAtSec={ctaStart / fps} />
        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.34)" }}>
            <div style={{ fontSize: 78, fontWeight: 900, color: "#FFFFFF", textAlign: "center", textShadow: "0 6px 24px rgba(0,0,0,0.98)" }}>
              Comment <span style={{ color: pal.accent }}>&ldquo;{ctaKeyword.toUpperCase()}&rdquo;</span>
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style B3: meme_interrupt (1.2s product hook -> 1.8s meme reaction interrupt -> crisp 3D showcase + CTA)
  if (layoutStyle === "meme_interrupt") {
    const tMeme = Math.round(fps * 1.2);
    const tShow = Math.round(fps * 3.0);
    const ctaStart = Math.max(tShow + fps * 2, durationInFrames - Math.round(fps * 2.6));
    const showCount = Math.max(1, Math.ceil((ctaStart - tShow) / Math.round(fps * 1.15)));
    const showStep = Math.floor((ctaStart - tShow) / showCount);
    return (
      <AbsoluteFill style={{ backgroundColor: "#09090b", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.80} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
        {sfxHook ? <Sequence from={tMeme} durationInFrames={Math.min(60, durationInFrames - tMeme)}><Audio src={staticFile(sfxHook)} volume={0.58} /></Sequence> : null}
        {sfxReveal ? <Sequence from={tShow} durationInFrames={Math.min(60, durationInFrames - tShow)}><Audio src={staticFile(sfxReveal)} volume={0.52} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.55} /></Sequence> : null}
        <Sequence from={0} durationInFrames={tMeme}>
          {pClips.length > 0 ? <ChaoticClipScene srcName={pClips[0]} whipDir={1} clearProduct /> : null}
        </Sequence>
        <Sequence from={tMeme} durationInFrames={tShow - tMeme}>
          {rClips.length > 0 ? <ChaoticClipScene srcName={rClips[0]} whipDir={-1} /> : null}
        </Sequence>
        {Array.from({ length: showCount }).map((_, idx) => {
          const from = tShow + idx * showStep;
          const dur = idx === showCount - 1 ? ctaStart - from : showStep;
          if (dur <= 0 || pClips.length === 0) return null;
          return (
            <Sequence key={idx} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={pClips[(1 + idx) % pClips.length]} whipDir={0} clearProduct />
            </Sequence>
          );
        })}
        <WordSyncedCaptions captions={captions} accent={pal.accent} secondary={pal.secondary} stopAtSec={ctaStart / fps} />
        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          {pClips.length > 0 ? <ChaoticClipScene srcName={pClips[(1 + showCount) % pClips.length]} whipDir={1} clearProduct /> : null}
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.32)" }}>
            <div style={{ fontSize: 80, fontWeight: 900, color: pal.accent, textAlign: "center", textShadow: `4px 4px 0 ${pal.secondary}, 0 6px 24px rgba(0,0,0,0.98)` }}>
              COMMENT &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style E: story_gif_arc (3-beat animated GIF story that builds indirect demand -> 3D product solution -> CTA)
  if (layoutStyle === "story_gif_arc") {
    const ctaStart = Math.max(fps * 4, durationInFrames - Math.round(fps * 2.6));
    const solStart = Math.round(ctaStart * 0.56);
    const beatFrames = Math.max(24, Math.floor(solStart / 3));
    const solCount = Math.max(1, Math.ceil((ctaStart - solStart) / Math.round(fps * 1.15)));
    const solStep = Math.floor((ctaStart - solStart) / solCount);
    return (
      <AbsoluteFill style={{ backgroundColor: "#09090b", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.80} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
        {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.45} /></Sequence> : null}
        {sfxReveal ? <Sequence from={solStart} durationInFrames={Math.min(60, durationInFrames - solStart)}><Audio src={staticFile(sfxReveal)} volume={0.52} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.52} /></Sequence> : null}

        {/* Beats 1-3: Context-matched animated GIFs telling the relatable dev story */}
        {[0, 1, 2].map((bi) => {
          const from = bi * beatFrames;
          const dur = bi === 2 ? solStart - from : beatFrames;
          if (dur <= 0) return null;
          const srcName = rClips[bi % rClips.length];
          return (
            <Sequence key={`g${bi}`} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={srcName} whipDir={bi % 2 === 0 ? 1 : -1} />
            </Sequence>
          );
        })}

        {/* Beat 4: Full-screen 3D product clips as the solution */}
        {Array.from({ length: solCount }).map((_, idx) => {
          const from = solStart + idx * solStep;
          const dur = idx === solCount - 1 ? ctaStart - from : solStep;
          if (dur <= 0 || pClips.length === 0) return null;
          return (
            <Sequence key={`p${idx}`} from={from} durationInFrames={dur}>
              <ChaoticClipScene srcName={pClips[idx % pClips.length]} whipDir={0} clearProduct />
            </Sequence>
          );
        })}

        <WordSyncedCaptions captions={captions} accent={pal.accent} secondary="#000000" stopAtSec={ctaStart / fps} />

        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          {pClips.length > 0 ? <ChaoticClipScene srcName={pClips[solCount % pClips.length]} whipDir={1} clearProduct /> : null}
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.34)" }}>
            <div style={{ fontSize: 78, fontWeight: 900, color: "#FFFFFF", textAlign: "center", textShadow: "0 6px 24px rgba(0,0,0,0.98)" }}>
              Comment <span style={{ color: pal.accent }}>&ldquo;{ctaKeyword.toUpperCase()}&rdquo;</span>
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style D: ps1_retro (authentic PSX / CRT scanline + NTSC camcorder HUD for kasuga.itch.io)
  if (layoutStyle === "ps1_retro") {
    const cutFrames = Math.max(24, Math.round(fps * 1.15));
    const count = Math.max(1, Math.ceil(durationInFrames / cutFrames));
    const ctaStart = Math.max(fps * 3, durationInFrames - Math.round(fps * 2.6));
    const revealFrame = Math.min(ctaStart - 15, Math.round(fps * 1.8));
    const blinkOn = Math.floor(frame / 15) % 2 === 0;
    return (
      <AbsoluteFill style={{ backgroundColor: "#050507", fontFamily: "Montserrat, Inter, system-ui, sans-serif" }}>
        {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.82} loop /> : null}
        {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
        {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.50} /></Sequence> : null}
        {sfxReveal && revealFrame > 0 ? <Sequence from={revealFrame} durationInFrames={Math.min(60, durationInFrames - revealFrame)}><Audio src={staticFile(sfxReveal)} volume={0.48} /></Sequence> : null}
        {sfxCta ? <Sequence from={ctaStart} durationInFrames={Math.min(60, durationInFrames - ctaStart)}><Audio src={staticFile(sfxCta)} volume={0.52} /></Sequence> : null}

        <AbsoluteFill style={{ filter: "contrast(1.08) saturate(1.12)" }}>
          {Array.from({ length: count }).map((_, idx) => {
            const from = idx * cutFrames;
            const dur = Math.min(cutFrames, durationInFrames - from);
            if (dur <= 0 || pClips.length === 0) return null;
            const useReaction = idx === 1 && reactionClips.length > 0;
            return (
              <Sequence key={idx} from={from} durationInFrames={dur}>
                <ChaoticClipScene
                  srcName={useReaction ? reactionClips[0] : pClips[idx % pClips.length]}
                  whipDir={0}
                  clearProduct={!useReaction}
                />
              </Sequence>
            );
          })}
        </AbsoluteFill>

        {/* Subtle CRT scanlines + vignette */}
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            backgroundImage: "repeating-linear-gradient(to bottom, rgba(0,0,0,0) 0px, rgba(0,0,0,0) 3px, rgba(0,0,0,0.22) 4px)",
          }}
        />
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            background: "radial-gradient(circle, rgba(0,0,0,0) 58%, rgba(0,0,0,0.62) 100%)",
          }}
        />

        {/* Retro NTSC / PSX camcorder HUD */}
        <AbsoluteFill style={{ paddingTop: 155, paddingLeft: 75, paddingRight: 135, pointerEvents: "none" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontFamily: "monospace", fontSize: 28, fontWeight: 800, color: "#9EF01A", textShadow: "0 2px 8px rgba(0,0,0,0.95)" }}>
            <span>{blinkOn ? "● PLAY" : "  PLAY"}</span>
            <span>PSX // NTSC</span>
          </div>
        </AbsoluteFill>

        <WordSyncedCaptions captions={captions} accent="#FFE66D" secondary="#000000" stopAtSec={ctaStart / fps} />

        <Sequence from={ctaStart} durationInFrames={durationInFrames - ctaStart}>
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingLeft: 70, paddingRight: 130, backgroundColor: "rgba(0,0,0,0.36)" }}>
            <div style={{ fontFamily: "monospace", fontSize: 70, fontWeight: 900, color: "#FFE66D", textAlign: "center", textShadow: "0 6px 24px rgba(0,0,0,0.98)" }}>
              &gt; COMMENT &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
            </div>
          </AbsoluteFill>
        </Sequence>
      </AbsoluteFill>
    );
  }

  // Style C: vector_burst (maximalist high-energy vector motion graphics)
  const t1 = Math.round(fps * 1.5);
  const t2 = Math.round(fps * 4.0);
  const t3 = Math.round(fps * 6.0);
  const t4 = Math.max(t3 + fps * 2, durationInFrames - Math.round(fps * 3.4));
  const stopCaptionSec = t4 / fps;

  const ctaPop = spring({ frame: Math.max(0, frame - t4), fps, config: { damping: 11, stiffness: 220 } });
  const arrowBounce = Math.sin(frame * 0.25) * 14;

  const midClipsCount = Math.max(1, Math.ceil((t4 - t3) / Math.round(fps * 1.25)));
  const midStep = Math.floor((t4 - t3) / midClipsCount);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: pal.bgTint,
        fontFamily: "Montserrat, Inter, system-ui, sans-serif",
      }}
    >
      {/* Audio */}
      {musicFile ? <Audio src={staticFile(musicFile)} volume={voiceFile ? 0.16 : 0.78} loop /> : null}
      {voiceFile ? <Audio src={staticFile(voiceFile)} volume={1.0} /> : null}
      {sfxHook ? <Sequence from={0} durationInFrames={Math.min(60, durationInFrames)}><Audio src={staticFile(sfxHook)} volume={0.52} /></Sequence> : null}
      {sfxReveal ? <Sequence from={t3} durationInFrames={Math.min(60, durationInFrames - t3)}><Audio src={staticFile(sfxReveal)} volume={0.50} /></Sequence> : null}
      {sfxCta ? <Sequence from={t4} durationInFrames={Math.min(60, durationInFrames - t4)}><Audio src={staticFile(sfxCta)} volume={0.55} /></Sequence> : null}

      {/* Beat 1 (0 - 1.5s): Clean Opening 3D Hook */}
      <Sequence from={0} durationInFrames={t1}>
        {pClips.length > 0 ? <ChaoticClipScene srcName={pClips[0]} whipDir={1} clearProduct /> : null}
      </Sequence>

      {/* Beat 2 (1.5s - 4.0s): Reaction Clip or Second 3D Angle */}
      <Sequence from={t1} durationInFrames={t2 - t1}>
        {rClips.length > 0 ? (
          <ChaoticClipScene
            srcName={reactionClips.length > 0 ? rClips[0] : pClips[1 % pClips.length]}
            whipDir={-1}
            clearProduct={reactionClips.length === 0}
          />
        ) : null}
      </Sequence>

      {/* Beat 3 (4.0s - 6.0s): Clean 3D Showcase Cut */}
      <Sequence from={t2} durationInFrames={t3 - t2}>
        {pClips.length > 0 ? <ChaoticClipScene srcName={pClips[2 % pClips.length]} whipDir={1} clearProduct /> : null}
      </Sequence>

      {/* Beat 4 (6.0s - 10.5s): Clear Full-Screen 3D Product Showcase */}
      {Array.from({ length: midClipsCount }).map((_, idx) => {
        const from = t3 + idx * midStep;
        const dur = idx === midClipsCount - 1 ? t4 - from : midStep;
        if (dur <= 0 || pClips.length === 0) return null;
        return (
          <Sequence key={idx} from={from} durationInFrames={dur}>
            <ChaoticClipScene
              srcName={pClips[(3 + idx) % pClips.length]}
              whipDir={idx % 2 === 0 ? -1 : 1}
              clearProduct
            />
          </Sequence>
        );
      })}

      {/* Blender + Unity compatibility pill (anime ads only, Beats 4-5) */}
      {logoFiles.length > 0 ? (
        <Sequence from={t3} durationInFrames={durationInFrames - t3}>
          <AbsoluteFill
            style={{
              justifyContent: "flex-start",
              alignItems: "center",
              paddingTop: 155,
              paddingLeft: 70,
              paddingRight: 130,
              pointerEvents: "none",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 24,
                backgroundColor: "rgba(255, 255, 255, 0.94)",
                padding: "12px 26px",
                borderRadius: 999,
                boxShadow: "0 10px 30px rgba(0,0,0,0.65)",
              }}
            >
              {logoFiles.map((lf, idx) => (
                <Img
                  key={idx}
                  src={staticFile(lf)}
                  style={{ height: 42, width: "auto", objectFit: "contain" }}
                />
              ))}
            </div>
          </AbsoluteFill>
        </Sequence>
      ) : null}

      {/* Word-Synchronized Kinetic Captions */}
      <WordSyncedCaptions
        captions={captions}
        accent={pal.accent}
        secondary={pal.secondary}
        stopAtSec={stopCaptionSec}
      />

      {/* Beat 5 (Final 3.4s): Clear Product Showcase + Explosive CTA + Arrows */}
      <Sequence from={t4} durationInFrames={durationInFrames - t4}>
        {pClips.length > 0 ? (
          <ChaoticClipScene
            srcName={pClips[(3 + midClipsCount) % pClips.length]}
            whipDir={1}
            clearProduct
          />
        ) : null}
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "center",
            paddingLeft: 70,
            paddingRight: 130,
            backgroundColor: "rgba(0,0,0,0.34)",
          }}
        >
          <div
            style={{
              transform: `scale(${interpolate(ctaPop, [0, 1], [1.35, 1])}) rotate(-2deg)`,
              opacity: ctaPop,
              textAlign: "center",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
            }}
          >
            <div
              style={{
                fontSize: 36,
                fontWeight: 900,
                color: pal.secondary,
                letterSpacing: 2,
                textShadow: "0 4px 16px rgba(0,0,0,0.98)",
                marginBottom: 8,
              }}
            >
              {urgencyText}
            </div>
            <div
              style={{
                fontSize: 84,
                fontWeight: 900,
                color: pal.accent,
                lineHeight: 1.02,
                textShadow: `5px 5px 0 ${pal.secondary}, 0 8px 26px rgba(0,0,0,0.98)`,
                marginBottom: 14,
              }}
            >
              COMMENT &ldquo;{ctaKeyword.toUpperCase()}&rdquo;
            </div>
            <svg width="70" height="70" viewBox="0 0 70 70" style={{ transform: `translateY(${arrowBounce}px)` }}>
              <path
                d="M35 10 L35 54 M16 38 L35 58 L54 38"
                fill="none"
                stroke="#FFFFFF"
                strokeWidth="9"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};
