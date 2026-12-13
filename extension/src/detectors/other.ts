import type { Match } from "./types";

// Signs that a line is code
const CODE_LINE = /;\s*$|[{}]|\bdef\s|\bfunction\b|^\s*import\s|\bclass\s|=>|#include/;

// Confidential marker phrases
const PHRASES = ["confidential", "internal only", "do not distribute", "proprietary", "nda"];

// Leetspeak swaps people use to dodge word filters ("c0nfident1al")
const LEET: Record<string, string> = {
  a: "a4@",
  e: "e3",
  i: "i1!|",
  l: "l1|",
  o: "o0",
  s: "s5$",
  t: "t7+",
};

// "nda" -> "n" + "d" + "[a4@]"; spaces between words may be one or more spaces
function leetPattern(phrase: string): string {
  return phrase
    .split(" ")
    .map((word) =>
      [...word]
        .map((ch) => (LEET[ch] ? `[${LEET[ch].replace(/[\\\]^-]/g, "\\$&")}]` : ch))
        .join("")
    )
    .join("\\s+");
}

// Must stand alone as a word, so "agenda" is not "nda"
const CONFIDENTIAL = new RegExp(
  `(?<![A-Za-z0-9])(?:${PHRASES.map(leetPattern).join("|")})(?![A-Za-z0-9])`,
  "gi"
);

export function detectSourceCode(text: string): Match[] {
  // Split into lines, remembering where each line starts and ends
  const lines: { start: number; end: number }[] = [];
  let start = 0;
  for (let i = 0; i <= text.length; i++) {
    if (i === text.length || text[i] === "\n") {
      lines.push({ start, end: i });
      start = i + 1;
    }
  }

  const codeLines = lines.filter((l) => CODE_LINE.test(text.slice(l.start, l.end)));
  if (codeLines.length < 3) return [];

  return [{
    category: "SOURCE_CODE",
    start: codeLines[0].start,
    end: codeLines[codeLines.length - 1].end,
    confidence: "medium",
  }];
}

export function detectConfidential(text: string): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(CONFIDENTIAL)) {
    const start = m.index!;
    out.push({ category: "CONFIDENTIAL_MARKER", start, end: start + m[0].length, confidence: "medium" });
  }
  return out;
}

export function detectOther(text: string): Match[] {
  return [...detectSourceCode(text), ...detectConfidential(text)];
}