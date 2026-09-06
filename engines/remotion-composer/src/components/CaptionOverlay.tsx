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
  // Step 1: Group words into sentence/clause segments based on strict boundaries
  const segments: WordCaption[][] = [];
  let currentSeg: WordCaption[] = [];

  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    currentSeg.push(w);

    // Strict sentence or clause boundary check: punctuation (. ! ? … : ;) or explicit flag
    const isPunctuationEnd = /[.!?…:;]$/.test(w.word.trim());
    const isBreak = Boolean(w.pageBreakAfter || isPunctuationEnd);

    // Check if next word begins a new sentence (Capital letter in unicode)
    const nextWord = words[i + 1];
    const isNextSentenceStart = nextWord
      ? /^\p{Lu}/u.test(nextWord.word.trim()) &&
        (nextWord.startMs - w.endMs > 80 || isPunctuationEnd || Boolean(w.pageBreakAfter))
      : false;

    // Natural speech pause between sentences or clauses (> 250ms)
    const isLongPause = nextWord ? nextWord.startMs - w.endMs > 250 : false;

    if (isBreak || isNextSentenceStart || isLongPause || i === words.length - 1) {
      if (currentSeg.length > 0) {
        segments.push(currentSeg);
        currentSeg = [];
      }
    }
  }

  // Step 2: For each sentence segment, chunk into balanced pages without single-word orphans
  const pages: CaptionPage[] = [];
  for (const seg of segments) {
    const n = seg.length;
    if (n === 0) continue;

    // If small enough (up to wordsPerPage + 1 words), keep as a single clean page
    // (e.g. 5 words comfortably fit in 2 lines with 88% width and prevent orphan word flicker).
    if (n <= wordsPerPage + 1) {
      pages.push({
        words: seg,
        startMs: seg[0].startMs,
        endMs: seg[seg.length - 1].endMs,
      });
      continue;
    }

    // Determine number of balanced chunks so no chunk has fewer than 2 words
    const numChunks = Math.ceil(n / wordsPerPage);
    const baseSize = Math.floor(n / numChunks);
    const remainder = n % numChunks;

    let offset = 0;
    for (let c = 0; c < numChunks; c++) {
      const chunkSize = baseSize + (c < remainder ? 1 : 0);
      const chunkWords = seg.slice(offset, offset + chunkSize);
      offset += chunkSize;
      if (chunkWords.length > 0) {
        pages.push({
          words: chunkWords,
          startMs: chunkWords[0].startMs,
          endMs: chunkWords[chunkWords.length - 1].endMs,
        });
      }
    }
  }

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
        const nextStart = pages[i + 1]?.startMs ?? page.endMs + 280;
        // Cap lingering hold time to prevent subtitles from persisting across scene transitions
        const maxHoldMs = Math.min(nextStart, page.endMs + 280);
        const duration = Math.max(
          1,
          Math.round(((maxHoldMs - page.startMs) / 1000) * fps)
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
