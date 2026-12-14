import type { Match } from "./types";

// Signs that a line is code (JavaScript/TypeScript, C, Java AND Python)
const CODE_LINE = new RegExp(
  [
    String.raw`;\s*$`,                       // statement ending with ;
    String.raw`[{}]`,                        // braces
    String.raw`\bdef\s`,                     // Python function
    String.raw`\bfunction\b`,                // JavaScript function
    String.raw`^\s*import\s`,                // import x
    String.raw`^\s*from\s+\S+\s+import\s`,   // from x import y
    String.raw`\bclass\s`,
    "=>",
    "#include",
    String.raw`^\s*return\b`,                // return ...
    // Python block lines: lower-case keyword ... ending with ":"  ("if x:", "for a in b:")
    String.raw`^\s*(?:def|class|if|elif|else|for|while|try|except|finally|with)\b.*:\s*$`,
    // Assignments: "base = order.total", "x += 2"  (not "==")
    String.raw`^\s*[A-Za-z_][\w.\[\]'"]*\s*[-+*/%]?=\s*[^=\s]`,
  ].join("|")
);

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

// "This is NOT confidential", "no longer confidential", "non-confidential"
const NEGATION_BEFORE = /\b(?:not|isn'?t|no\s+longer|nothing|non)[\s-]+(?:\w+\s+)?$/i;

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

  const isCode = (l: { start: number; end: number }) => CODE_LINE.test(text.slice(l.start, l.end));

  // Find the first 3 code lines from the top, then STOP (fast on huge pastes)
  let count = 0;
  let first = -1;
  for (let i = 0; i < lines.length && count < 3; i++) {
    if (isCode(lines[i])) {
      if (first < 0) first = i;
      count++;
    }
  }
  if (count < 3) return [];

  // The block ends at the last code line: search from the bottom up
  let last = lines.length - 1;
  while (last > first && !isCode(lines[last])) last--;

  return [{
    category: "SOURCE_CODE",
    start: lines[first].start,
    end: lines[last].end,
    confidence: "medium",
  }];
}

export function detectConfidential(text: string): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(CONFIDENTIAL)) {
    const start = m.index!;
    const end = start + m[0].length;
    const before = text.slice(Math.max(0, start - 25), start);
    if (NEGATION_BEFORE.test(before)) continue;  // "not confidential"
    if (text[end] === "?") continue;             // "Keep it confidential? Ha, ..."
    out.push({ category: "CONFIDENTIAL_MARKER", start, end, confidence: "medium" });
  }
  return out;
}

export function detectOther(text: string): Match[] {
  return [...detectSourceCode(text), ...detectConfidential(text)];
}