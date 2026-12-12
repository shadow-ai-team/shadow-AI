import type { Match } from "./types";

// Signs that a line is code
const CODE_LINE = /;\s*$|[{}]|\bdef\s|\bfunction\b|^\s*import\s|\bclass\s|=>|#include/;

const CONFIDENTIAL = /\b(confidential|internal only|do not distribute|proprietary|nda)\b/gi;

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