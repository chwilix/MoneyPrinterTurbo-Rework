import React from "react";
import {
  AbsoluteFill,
  Audio,
  CalculateMetadataFunction,
  Img,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { flip } from "@remotion/transitions/flip";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { resolveAsset } from "./lib/resolveAsset";
import { CaptionOverlay, WordCaption, SubtitleStyleType } from "./components/CaptionOverlay";
import {
  MotionGraphicOverlay,
  MotionGraphicData,
} from "./components/MotionGraphicOverlay";

const { fontFamily: montserratFont } = loadFont("normal", {
  weights: ["700", "800", "900"],
  subsets: ["latin", "latin-ext"],
});

export type KenBurnsEffect =
  | "zoom-in"
  | "zoom-out"
  | "pan-left"
  | "pan-right"
  | "static";

export type TransitionEffect =
  | "fade"
  | "crossfade"
  | "slide-left"
  | "slide-right"
  | "wipe"
  | "flip"
  | "none"
  | "cut";

export interface MPTSceneItem {
  src: string;
  durationInFrames: number;
  type?: "image" | "video";
  kenBurns?: KenBurnsEffect;
  filter?: string;
  fadeInFrames?: number;
  fadeOutFrames?: number;
  screenText?: string;
  motionGraphic?: MotionGraphicData | null;
  transition?: TransitionEffect;
  transitionDurationFrames?: number;
}

export interface MPTShortsProps extends Record<string, unknown> {
  scenes?: MPTSceneItem[];
  audioSrc?: string;
  voiceVolume?: number;
  bgmSrc?: string;
  bgmVolume?: number;
  captions?: WordCaption[];
  wordsPerPage?: number;
  fontSize?: number;
  highlightColor?: string;
  captionColor?: string;
  captionBackgroundColor?: string;
  captionPosition?: "bottom" | "center" | "top";
  bottomPadding?: number;
  subtitleStyle?: SubtitleStyleType;
  watermarkText?: string;
  watermarkPosition?: "top-right" | "top-left" | "bottom-right" | "bottom-left";
  watermarkOpacity?: number;
  aspect?: "9:16" | "16:9" | "1:1";
  durationInFrames?: number;
  enableScreenText?: boolean;
  enableMotionGraphics?: boolean;
}

const KEN_BURNS_CYCLE: KenBurnsEffect[] = [
  "zoom-in",
  "pan-left",
  "zoom-out",
  "pan-right",
];

const isVideoSource = (src: string, type?: string): boolean => {
  if (type === "video") return true;
  if (type === "image") return false;
  const lower = src.toLowerCase();
  return (
    lower.endsWith(".mp4") ||
    lower.endsWith(".mov") ||
    lower.endsWith(".webm") ||
    lower.endsWith(".mkv")
  );
};

const getTransitionPresentation = (type?: TransitionEffect): any => {
  switch (type) {
    case "slide-left":
      return slide({ direction: "from-right" });
    case "slide-right":
      return slide({ direction: "from-left" });
    case "wipe":
      return wipe();
    case "flip":
      return flip();
    case "fade":
    case "crossfade":
    default:
      return fade();
  }
};

const SceneImage: React.FC<{
  scene: MPTSceneItem;
  index: number;
}> = ({ scene, index }) => {
  const frame = useCurrentFrame();
  const duration = Math.max(1, scene.durationInFrames);

  if (!scene.src) {
    return (
      <AbsoluteFill
        style={{
          backgroundColor: "#05070A",
        }}
      />
    );
  }

  const effect =
    scene.kenBurns || KEN_BURNS_CYCLE[index % KEN_BURNS_CYCLE.length];

  const hasSeriesTransition =
    scene.transition &&
    scene.transition !== "none" &&
    scene.transition !== "cut";

  const fadeIn = hasSeriesTransition ? 0 : (scene.fadeInFrames ?? 0);
  const fadeOut = hasSeriesTransition ? 0 : (scene.fadeOutFrames ?? 0);
  const fadeOutStart = Math.max(0, duration - fadeOut);

  const opacityIn =
    fadeIn > 0
      ? interpolate(frame, [0, fadeIn], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;

  const opacityOut =
    fadeOut > 0
      ? interpolate(frame, [fadeOutStart, duration], [1, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;

  const opacity = Math.min(opacityIn, opacityOut);

  let scale = 1.0;
  let translateX = 0;

  switch (effect) {
    case "zoom-in":
      scale = interpolate(frame, [0, duration], [1.0, 1.15], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "zoom-out":
      scale = interpolate(frame, [0, duration], [1.15, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "pan-left":
      scale = 1.12;
      translateX = interpolate(frame, [0, duration], [25, -25], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "pan-right":
      scale = 1.12;
      translateX = interpolate(frame, [0, duration], [-25, 25], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "static":
    default:
      scale = 1.0;
      translateX = 0;
      break;
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#05070A",
        overflow: "hidden",
        opacity,
      }}
    >
      <Img
        src={resolveAsset(scene.src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${scale}) translateX(${translateX}px)`,
          filter:
            scene.filter || "contrast(1.05) saturate(1.06) brightness(0.97)",
        }}
      />
      {/* Subtle cinematic vignette for enhanced contrast and caption legibility */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,0.55) 100%)",
          pointerEvents: "none",
        }}
      />
      {/* Subtle bottom shadow overlay to guarantee caption readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, transparent 65%, rgba(0,0,0,0.7) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

const SceneVideo: React.FC<{
  scene: MPTSceneItem;
  index: number;
}> = ({ scene, index }) => {
  const frame = useCurrentFrame();
  const duration = Math.max(1, scene.durationInFrames);

  if (!scene.src) {
    return (
      <AbsoluteFill
        style={{
          backgroundColor: "#05070A",
        }}
      />
    );
  }

  const effect =
    scene.kenBurns || KEN_BURNS_CYCLE[index % KEN_BURNS_CYCLE.length];

  const hasSeriesTransition =
    scene.transition &&
    scene.transition !== "none" &&
    scene.transition !== "cut";

  const fadeIn = hasSeriesTransition ? 0 : (scene.fadeInFrames ?? 0);
  const fadeOut = hasSeriesTransition ? 0 : (scene.fadeOutFrames ?? 0);
  const fadeOutStart = Math.max(0, duration - fadeOut);

  const opacityIn =
    fadeIn > 0
      ? interpolate(frame, [0, fadeIn], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;

  const opacityOut =
    fadeOut > 0
      ? interpolate(frame, [fadeOutStart, duration], [1, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;

  const opacity = Math.min(opacityIn, opacityOut);

  // Subtle cinematic motion for video footage (subtle 1.0 -> 1.08 zoom or pan to keep motion natural and high retention)
  let scale = 1.0;
  let translateX = 0;

  switch (effect) {
    case "zoom-in":
      scale = interpolate(frame, [0, duration], [1.0, 1.08], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "zoom-out":
      scale = interpolate(frame, [0, duration], [1.08, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "pan-left":
      scale = 1.06;
      translateX = interpolate(frame, [0, duration], [15, -15], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "pan-right":
      scale = 1.06;
      translateX = interpolate(frame, [0, duration], [-15, 15], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      break;
    case "static":
    default:
      scale = 1.0;
      translateX = 0;
      break;
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#05070A",
        overflow: "hidden",
        opacity,
      }}
    >
      <OffthreadVideo
        muted
        src={resolveAsset(scene.src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${scale}) translateX(${translateX}px)`,
          filter: scene.filter || "contrast(1.04) brightness(0.98)",
        }}
      />
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(0,0,0,0) 50%, rgba(0,0,0,0.5) 100%)",
          pointerEvents: "none",
        }}
      />
      {/* Subtle bottom shadow overlay to guarantee caption readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, transparent 65%, rgba(0,0,0,0.7) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

const SceneTextOverlay: React.FC<{
  text: string;
  durationInFrames: number;
  highlightColor?: string;
}> = ({ text, durationInFrames, highlightColor = "#FFE500" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring animation
  const entrance = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 140 },
  });

  // Display for up to 3.5 seconds or scene duration
  const displayDuration = Math.min(durationInFrames, Math.round(3.5 * fps));
  const fadeOutStart = Math.max(0, displayDuration - 10);
  const fadeOut = interpolate(frame, [fadeOutStart, displayDuration], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const opacity = Math.min(entrance, fadeOut);
  const scale = interpolate(entrance, [0, 1], [0.85, 1.0]);
  const translateY = interpolate(entrance, [0, 1], [-25, 0]);

  if (frame >= displayDuration) {
    return null;
  }

  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-start",
        alignItems: "center",
        paddingTop: 160,
        pointerEvents: "none",
        opacity,
        transform: `translateY(${translateY}px) scale(${scale})`,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 12,
          padding: "14px 32px",
          borderRadius: 50,
          backgroundColor: "rgba(10, 15, 29, 0.82)",
          backdropFilter: "blur(16px)",
          border: `2px solid ${highlightColor}99`,
          boxShadow: `0 12px 36px rgba(0,0,0,0.65), 0 0 24px ${highlightColor}44`,
          maxWidth: "88%",
        }}
      >
        <span
          style={{
            display: "inline-block",
            width: 10,
            height: 10,
            borderRadius: "50%",
            backgroundColor: highlightColor,
            boxShadow: `0 0 10px ${highlightColor}`,
            flexShrink: 0,
          }}
        />
        <span
          style={{
            fontSize: 40,
            fontWeight: 900,
            fontFamily: montserratFont,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#FFFFFF",
            textAlign: "center",
            textShadow: "0 2px 8px rgba(0,0,0,0.8)",
          }}
        >
          {text}
        </span>
      </div>
    </AbsoluteFill>
  );
};

const Watermark: React.FC<{
  text: string;
  position?: "top-right" | "top-left" | "bottom-right" | "bottom-left";
  opacity?: number;
}> = ({ text, position = "top-right", opacity = 0.6 }) => {
  const isTop = position.startsWith("top");
  const isLeft = position.endsWith("left");

  const style: React.CSSProperties = {
    position: "absolute",
    top: isTop ? 48 : undefined,
    bottom: !isTop ? 48 : undefined,
    left: isLeft ? 48 : undefined,
    right: !isLeft ? 48 : undefined,
    color: "#FFFFFF",
    opacity,
    fontSize: 24,
    fontWeight: 700,
    letterSpacing: "0.08em",
    textTransform: "uppercase",
    padding: "8px 16px",
    borderRadius: 8,
    backgroundColor: "rgba(0, 0, 0, 0.4)",
    backdropFilter: "blur(6px)",
    textShadow: "0 2px 4px rgba(0,0,0,0.6)",
    pointerEvents: "none",
  };

  return <div style={style}>{text}</div>;
};

export const calculateMPTShortsMetadata: CalculateMetadataFunction<
  MPTShortsProps
> = async ({ props }) => {
  const scenes = props.scenes || [];
  const scenesDuration = scenes.reduce(
    (acc, scene) => acc + (scene.durationInFrames || 90),
    0
  );

  const durationInFrames =
    props.durationInFrames && props.durationInFrames > 0
      ? props.durationInFrames
      : scenesDuration > 0
      ? scenesDuration
      : 30 * 15;

  let width = 1080;
  let height = 1920;

  if (props.aspect === "16:9") {
    width = 1920;
    height = 1080;
  } else if (props.aspect === "1:1") {
    width = 1080;
    height = 1080;
  }

  return {
    durationInFrames,
    width,
    height,
    fps: 30,
  };
};

export const MPTShorts: React.FC<MPTShortsProps> = ({
  scenes = [],
  audioSrc,
  voiceVolume = 1.0,
  bgmSrc,
  bgmVolume = 0.2,
  captions = [],
  wordsPerPage = 4,
  fontSize = 52,
  highlightColor = "#FFE500",
  captionColor = "#FFFFFF",
  captionBackgroundColor = "rgba(0, 0, 0, 0.65)",
  captionPosition = "bottom",
  bottomPadding,
  subtitleStyle = "karaoke",
  watermarkText,
  watermarkPosition = "top-right",
  watermarkOpacity = 0.55,
  enableScreenText = true,
  enableMotionGraphics = true,
}) => {
  const { height } = useVideoConfig();

  const computedBottomPadding =
    bottomPadding !== undefined
      ? bottomPadding
      : height >= 1920
      ? 340
      : height >= 1080
      ? 180
      : 80;

  let currentFrameOffset = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000" }}>
      {/* 1. Visual Track: Image & Video Scenes with Ken Burns, Transitions & Overlays */}
      {scenes.length > 0 && (
        <TransitionSeries>
          {scenes.map((scene, idx) => {
            const duration = Math.max(1, scene.durationInFrames);
            const isVideo = isVideoSource(scene.src, scene.type);
            const isStandalone = Boolean(
              scene.motionGraphic && scene.motionGraphic.mode === "standalone"
            );
            const transitionType = scene.transition || "fade";
            const transFrames = scene.transitionDurationFrames ?? 12;

            return (
              <React.Fragment key={`frag-${idx}-${scene.src}`}>
                <TransitionSeries.Sequence durationInFrames={duration}>
                  {/* Background Media (Image or Video) when not in standalone mode */}
                  {!isStandalone &&
                    (isVideo ? (
                      <SceneVideo scene={scene} index={idx} />
                    ) : (
                      <SceneImage scene={scene} index={idx} />
                    ))}

                  {/* Motion Graphic Component (Stat Counter, Comparison Card, Progress Bar) */}
                  {enableMotionGraphics && scene.motionGraphic && (
                    <MotionGraphicOverlay
                      graphic={scene.motionGraphic}
                      durationInFrames={duration}
                      highlightColor={highlightColor}
                      captionPosition={captionPosition}
                      captionBottomPadding={computedBottomPadding}
                    />
                  )}

                  {/* Top Screen Text / Punchline */}
                  {enableScreenText && scene.screenText && (
                    <SceneTextOverlay
                      text={scene.screenText}
                      durationInFrames={duration}
                      highlightColor={highlightColor}
                    />
                  )}
                </TransitionSeries.Sequence>

                {idx < scenes.length - 1 &&
                  transitionType !== "none" &&
                  transitionType !== "cut" &&
                  transFrames > 0 && (
                    <TransitionSeries.Transition
                      presentation={getTransitionPresentation(transitionType)}
                      timing={linearTiming({ durationInFrames: transFrames })}
                    />
                  )}
              </React.Fragment>
            );
          })}
        </TransitionSeries>
      )}

      {/* 2. Audio Track: Voiceover */}
      {audioSrc && (
        <Audio
          src={resolveAsset(audioSrc)}
          volume={voiceVolume}
        />
      )}

      {/* 3. Audio Track: Background Music (BGM) */}
      {bgmSrc && (
        <Audio
          src={resolveAsset(bgmSrc)}
          volume={bgmVolume}
          loop
        />
      )}

      {/* 4. Animated Captions Overlay (Karaoke, MrBeast Pop, Hormozi Energy) */}
      {captions && captions.length > 0 && (
        <CaptionOverlay
          words={captions}
          wordsPerPage={wordsPerPage}
          fontSize={fontSize}
          color={captionColor}
          highlightColor={highlightColor}
          backgroundColor={captionBackgroundColor}
          position={captionPosition}
          bottomPadding={computedBottomPadding}
          styleType={subtitleStyle}
        />
      )}

      {/* 5. Watermark Badge */}
      {watermarkText && (
        <Watermark
          text={watermarkText}
          position={watermarkPosition}
          opacity={watermarkOpacity}
        />
      )}
    </AbsoluteFill>
  );
};
