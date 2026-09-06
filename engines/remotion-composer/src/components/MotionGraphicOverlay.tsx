import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";

const { fontFamily: montserratFont } = loadFont("normal", {
  weights: ["700", "800", "900"],
  subsets: ["latin", "latin-ext"],
});

export interface MotionGraphicData {
  type: "stat" | "comparison" | "progress";
  mode?: "overlay" | "standalone";
  position?: "top" | "center" | "bottom" | "auto";
  title?: string;
  // Stat fields
  stat_value?: string;
  stat_label?: string;
  // Comparison fields
  comparison_left_label?: string;
  comparison_left_val?: string;
  comparison_right_label?: string;
  comparison_right_val?: string;
  // Progress fields
  progress_value?: number;
  progress_label?: string;
}

interface MotionGraphicOverlayProps {
  graphic: MotionGraphicData;
  durationInFrames: number;
  highlightColor?: string;
  captionPosition?: "bottom" | "center" | "top";
  captionBottomPadding?: number;
}

export const MotionGraphicOverlay: React.FC<MotionGraphicOverlayProps> = ({
  graphic,
  durationInFrames,
  highlightColor = "#FFE500",
  captionPosition = "bottom",
  captionBottomPadding = 340,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const isStandalone = graphic.mode === "standalone";

  // For overlays, keep display concise (~3.2 to 3.8 seconds max) and finish
  // fading out 12 frames before the shot/scene cut so it never ghosts on transitions.
  const maxDisplayFrames = isStandalone
    ? durationInFrames
    : Math.min(durationInFrames, Math.round(fps * 3.6));

  // Exit timeline: guarantee at least 30 frames of visibility if duration permits
  const exitEnd = Math.max(24, Math.min(maxDisplayFrames, durationInFrames - 10));
  const exitStart = Math.max(12, exitEnd - 14);

  // Entrance spring animation
  const entrance = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  // Fade out before scene end
  const fadeOut = interpolate(frame, [exitStart, exitEnd], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const opacity = Math.min(entrance, fadeOut);

  // Scale down subtly on exit, scale up on entrance
  const scale =
    frame > exitStart
      ? interpolate(frame, [exitStart, exitEnd], [1.0, 0.94], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : interpolate(entrance, [0, 1], [0.88, 1.0]);

  const translateY = interpolate(entrance, [0, 1], [30, 0]);

  // Completely unmount/hide once exit completes to prevent any lingering transparent ghosting
  if (frame >= exitEnd || opacity <= 0.005) {
    return null;
  }

  // Compute positioning to prevent blocking key focal elements (hands, seeds, flowers, faces)
  // and strictly prevent colliding with subtitles or top badges.
  const rawPosition = graphic.position || "auto";
  // Auto defaults to 'top' so the central 50% of the screen remains completely visible
  const effectivePosition = rawPosition === "auto" ? "top" : rawPosition;

  let justifyContent: "flex-start" | "center" | "flex-end" = "center";
  let paddingTop = 80;
  let paddingBottom = 260;

  if (effectivePosition === "top") {
    justifyContent = "flex-start";
    // If captions are at the top, leave room for top captions; otherwise sit neatly below punchline badge
    paddingTop = captionPosition === "top" ? 340 : 250;
    paddingBottom = 40;
  } else if (effectivePosition === "bottom") {
    justifyContent = "flex-end";
    paddingTop = 40;
    // If captions are at the bottom, MUST sit safely above the subtitle zone!
    // Subtitles at bottom have captionBottomPadding (default 340 in 1920p) + ~180px text box.
    // So paddingBottom must be at least 620px to leave clean breathing room above subtitles.
    paddingBottom =
      captionPosition === "bottom"
        ? Math.max(620, (captionBottomPadding ?? 340) + 260)
        : 340;
  } else {
    justifyContent = "center";
    paddingTop = 80;
    paddingBottom = 260;
  }

  // Common wrapper styles
  return (
    <AbsoluteFill
      style={{
        justifyContent,
        alignItems: "center",
        paddingLeft: 48,
        paddingRight: 48,
        paddingTop,
        paddingBottom,
        pointerEvents: "none",
        zIndex: 15,
      }}
    >
      {/* Standalone backdrop gradient if standalone mode */}
      {isStandalone && (
        <AbsoluteFill
          style={{
            background:
              "radial-gradient(ellipse at 50% 40%, rgba(30, 41, 59, 0.95) 0%, rgba(10, 15, 29, 0.98) 100%)",
            zIndex: -1,
          }}
        />
      )}

      <div
        style={{
          width: "100%",
          maxWidth: 920,
          opacity,
          transform: `translateY(${translateY}px) scale(${scale})`,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          fontFamily: montserratFont,
        }}
      >
        {/* ============================================================== */}
        {/* TYPE 1: STAT / COUNTER (Sayı / İstatistik / Sayaç)              */}
        {/* ============================================================== */}
        {graphic.type === "stat" && (
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              padding: isStandalone ? "48px 56px" : "32px 48px",
              borderRadius: 32,
              backgroundColor: isStandalone
                ? "rgba(15, 23, 42, 0.85)"
                : "rgba(10, 15, 29, 0.82)",
              backdropFilter: "blur(20px)",
              border: `2px solid ${highlightColor}66`,
              boxShadow: `0 20px 50px rgba(0,0,0,0.7), 0 0 30px ${highlightColor}22`,
              textAlign: "center",
              maxWidth: "92%",
            }}
          >
            {graphic.title && (
              <span
                style={{
                  fontSize: 22,
                  fontWeight: 800,
                  letterSpacing: "0.14em",
                  textTransform: "uppercase",
                  color: highlightColor,
                  marginBottom: 12,
                }}
              >
                {graphic.title}
              </span>
            )}

            <div
              style={{
                fontSize: isStandalone ? 92 : 82,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.05,
                textShadow: `0 0 30px ${highlightColor}88, 0 4px 16px rgba(0,0,0,0.9)`,
                letterSpacing: "-0.02em",
              }}
            >
              {graphic.stat_value || "100%"}
            </div>

            {graphic.stat_label && (
              <div
                style={{
                  fontSize: 26,
                  fontWeight: 700,
                  color: "#E2E8F0",
                  marginTop: 14,
                  lineHeight: 1.3,
                  textShadow: "0 2px 8px rgba(0,0,0,0.8)",
                }}
              >
                {graphic.stat_label}
              </div>
            )}
          </div>
        )}

        {/* ============================================================== */}
        {/* TYPE 2: COMPARISON (Öncesi / Sonrası - Kıyaslama)                */}
        {/* ============================================================== */}
        {graphic.type === "comparison" && (
          <div
            style={{
              width: "100%",
              display: "flex",
              flexDirection: "column",
              gap: 16,
              padding: isStandalone ? "40px 48px" : "28px 36px",
              borderRadius: 32,
              backgroundColor: isStandalone
                ? "rgba(15, 23, 42, 0.88)"
                : "rgba(10, 15, 29, 0.84)",
              backdropFilter: "blur(20px)",
              border: "2px solid rgba(255, 255, 255, 0.15)",
              boxShadow: "0 20px 50px rgba(0,0,0,0.7)",
            }}
          >
            {graphic.title && (
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 800,
                  letterSpacing: "0.12em",
                  textTransform: "uppercase",
                  color: highlightColor,
                  textAlign: "center",
                  marginBottom: 4,
                }}
              >
                {graphic.title}
              </div>
            )}

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "1fr auto 1fr",
                alignItems: "center",
                gap: 16,
              }}
            >
              {/* Left Box (e.g. ÖNCESİ) */}
              <div
                style={{
                  padding: "20px 24px",
                  borderRadius: 20,
                  backgroundColor: "rgba(239, 68, 68, 0.15)",
                  border: "1.5px solid rgba(239, 68, 68, 0.4)",
                  textAlign: "center",
                }}
              >
                <div
                  style={{
                    fontSize: 18,
                    fontWeight: 900,
                    letterSpacing: "0.1em",
                    color: "#FCA5A5",
                    textTransform: "uppercase",
                  }}
                >
                  {graphic.comparison_left_label || "ÖNCESİ"}
                </div>
                <div
                  style={{
                    fontSize: 24,
                    fontWeight: 800,
                    color: "#FFFFFF",
                    marginTop: 6,
                    lineHeight: 1.2,
                  }}
                >
                  {graphic.comparison_left_val || "Eski Durum"}
                </div>
              </div>

              {/* Center VS Badge */}
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: "50%",
                  backgroundColor: highlightColor,
                  color: "#000000",
                  fontWeight: 900,
                  fontSize: 16,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  boxShadow: `0 0 16px ${highlightColor}aa`,
                  flexShrink: 0,
                }}
              >
                VS
              </div>

              {/* Right Box (e.g. SONRASI) */}
              <div
                style={{
                  padding: "20px 24px",
                  borderRadius: 20,
                  backgroundColor: "rgba(16, 185, 129, 0.15)",
                  border: "1.5px solid rgba(16, 185, 129, 0.4)",
                  textAlign: "center",
                }}
              >
                <div
                  style={{
                    fontSize: 18,
                    fontWeight: 900,
                    letterSpacing: "0.1em",
                    color: "#6EE7B7",
                    textTransform: "uppercase",
                  }}
                >
                  {graphic.comparison_right_label || "SONRASI"}
                </div>
                <div
                  style={{
                    fontSize: 24,
                    fontWeight: 800,
                    color: "#FFFFFF",
                    marginTop: 6,
                    lineHeight: 1.2,
                  }}
                >
                  {graphic.comparison_right_val || "Yenilenmiş"}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ============================================================== */}
        {/* TYPE 3: PROGRESS (İlerleme Çubuğu & Aşama)                     */}
        {/* ============================================================== */}
        {graphic.type === "progress" && (() => {
          const targetValue = Math.min(100, Math.max(0, graphic.progress_value ?? 75));
          // Strictly monotonic cubic ease-out: starts after entrance (frame 6), fills smoothly over ~1.1s
          const animDuration = Math.round(fps * 1.1);
          const rawProgress = interpolate(frame, [6, 6 + animDuration], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: (t) => 1 - Math.pow(1 - t, 3),
          });
          // Strictly monotonic clamped percentage: never overshoots targetValue, never drops backward
          const currentPercent = Math.min(targetValue, Math.max(0, Math.round(rawProgress * targetValue)));
          const currentWidth = Math.min(targetValue, Math.max(0, rawProgress * targetValue));

          return (
            <div
              style={{
                width: "100%",
                display: "flex",
                flexDirection: "column",
                padding: isStandalone ? "36px 44px" : "26px 36px",
                borderRadius: 28,
                backgroundColor: isStandalone
                  ? "rgba(15, 23, 42, 0.88)"
                  : "rgba(10, 15, 29, 0.84)",
                backdropFilter: "blur(20px)",
                border: `2px solid ${highlightColor}55`,
                boxShadow: `0 20px 50px rgba(0,0,0,0.7), 0 0 24px ${highlightColor}22`,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 16,
                }}
              >
                <span
                  style={{
                    fontSize: 24,
                    fontWeight: 800,
                    color: "#FFFFFF",
                    textShadow: "0 2px 6px rgba(0,0,0,0.8)",
                  }}
                >
                  {graphic.progress_label || graphic.title || "İlerleme"}
                </span>
                <span
                  style={{
                    fontSize: 28,
                    fontWeight: 900,
                    color: highlightColor,
                    textShadow: `0 0 16px ${highlightColor}88`,
                  }}
                >
                  %{currentPercent}
                </span>
              </div>

              {/* Track */}
              <div
                style={{
                  width: "100%",
                  height: 20,
                  borderRadius: 10,
                  backgroundColor: "rgba(255, 255, 255, 0.12)",
                  overflow: "hidden",
                  position: "relative",
                }}
              >
                {/* Fill bar */}
                <div
                  style={{
                    height: "100%",
                    width: `${currentWidth}%`,
                    borderRadius: 10,
                    background: `linear-gradient(90deg, #06B6D4 0%, ${highlightColor} 100%)`,
                    boxShadow: `0 0 14px ${highlightColor}`,
                  }}
                />
              </div>
            </div>
          );
        })()}
      </div>
    </AbsoluteFill>
  );
};
