import {
  AbsoluteFill,
  Sequence,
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

// Word-level caption for TikTok-style highlight display
export interface WordCaption {
  word: string;
  startMs: number;
  endMs: number;
  // Force a page break after this word (e.g. sentence or scene boundaries).
  // Useful for CJK captions where pages should align with clause boundaries.
  pageBreakAfter?: boolean;
}

type CaptionOverlayProps = {
  words: WordCaption[];
  // How many words to show at once in a "page"
  wordsPerPage?: number;
  fontSize?: number;
  color?: string;
  highlightColor?: string;
  backgroundColor?: string;
  fontFamily?: string;
  // Separator rendered between words. Space-delimited languages want the
  // default " "; CJK languages (no inter-word spacing) should pass "".
  wordSeparator?: string;
  position?: "bottom" | "center" | "top";
  bottomPadding?: number;
};

interface CaptionPage {
  words: WordCaption[];
  startMs: number;
  endMs: number;
}

function buildPages(words: WordCaption[], wordsPerPage: number): CaptionPage[] {
  const pages: CaptionPage[] = [];
  let pageWords: WordCaption[] = [];
  const flush = () => {
    if (pageWords.length === 0) return;
    pages.push({
      words: pageWords,
      startMs: pageWords[0].startMs,
      endMs: pageWords[pageWords.length - 1].endMs,
    });
    pageWords = [];
  };

  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    pageWords.push(w);

    // Strict sentence or clause boundary check: punctuation or explicit flag
    const isPunctuationEnd = /[.!?…:;]$/.test(w.word.trim());
    const isBreak = Boolean(w.pageBreakAfter || isPunctuationEnd);

    // Natural speech pause between sentences or clauses (> 450ms)
    const nextWord = words[i + 1];
    const isLongPause = nextWord ? nextWord.startMs - w.endMs > 450 : false;

    if (pageWords.length >= wordsPerPage || isBreak || isLongPause) {
      flush();
    }
  }
  flush();
  return pages;
}

const PageRenderer: React.FC<{
  page: CaptionPage;
  fontSize: number;
  color: string;
  highlightColor: string;
  backgroundColor: string;
  fontFamily: string;
  wordSeparator: string;
  position?: "bottom" | "center" | "top";
  bottomPadding?: number;
}> = ({
  page,
  fontSize,
  color,
  highlightColor,
  backgroundColor,
  fontFamily,
  wordSeparator,
  position = "bottom",
  bottomPadding = 80,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const currentMs = page.startMs + (frame / fps) * 1000;

  // Spring entrance
  const entrance = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 120 },
  });

  const justify =
    position === "center"
      ? "center"
      : position === "top"
      ? "flex-start"
      : "flex-end";

  const paddingBottom = position === "bottom" ? bottomPadding : 0;
  const paddingTop = position === "top" ? 140 : 0;

  return (
    <AbsoluteFill
      style={{
        justifyContent: justify,
        alignItems: "center",
        paddingBottom,
        paddingTop,
        paddingLeft: 40,
        paddingRight: 40,
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: "20px",
          rowGap: "2px",
          opacity: entrance,
          transform: `translateY(${interpolate(entrance, [0, 1], [20, 0])}px)`,
          backgroundColor,
          borderRadius: 16,
          padding: "10px 24px",
          maxWidth: "88%",
          boxShadow: "0 8px 32px rgba(0,0,0,0.65)",
        }}
      >
        {page.words.map((w, i) => {
          const isActive = w.startMs <= currentMs && w.endMs > currentMs;
          const isPast = w.endMs <= currentMs;
          return (
            <span
              key={`${w.startMs}-${i}`}
              style={{
                display: "inline-block",
                fontSize,
                fontWeight: 800,
                fontFamily: fontFamily || montserratFont,
                lineHeight: 1.08,
                padding: "1px 6px",
                transformOrigin: "center center",
                color: isActive ? highlightColor : isPast ? color : `${color}99`,
                transform: isActive ? "scale(1.08)" : "scale(1.0)",
                textShadow: isActive
                  ? `0 0 24px ${highlightColor}88, 0 2px 6px rgba(0,0,0,0.8)`
                  : "0 2px 4px rgba(0,0,0,0.6)",
                transition: "none",
              }}
            >
              {w.word.trim()}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export const CaptionOverlay: React.FC<CaptionOverlayProps> = ({
  words,
  wordsPerPage = 6,
  fontSize = 42,
  color = "#F8FAFC",
  highlightColor = "#22D3EE",
  backgroundColor = "rgba(15, 23, 42, 0.75)",
  fontFamily = montserratFont,
  wordSeparator = " ",
  position = "bottom",
  bottomPadding = 80,
}) => {
  const { fps } = useVideoConfig();
  const pages = buildPages(words, wordsPerPage);

  return (
    <AbsoluteFill>
      {pages.map((page, i) => {
        const fromFrame = Math.round((page.startMs / 1000) * fps);
        const nextStart = pages[i + 1]?.startMs ?? page.endMs + 500;
        const duration = Math.max(
          1,
          Math.round(((nextStart - page.startMs) / 1000) * fps)
        );

        return (
          <Sequence key={i} from={fromFrame} durationInFrames={duration}>
            <PageRenderer
              page={page}
              fontSize={fontSize}
              color={color}
              highlightColor={highlightColor}
              backgroundColor={backgroundColor}
              fontFamily={fontFamily}
              wordSeparator={wordSeparator}
              position={position}
              bottomPadding={bottomPadding}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
