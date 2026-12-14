// Finds data written out in words:
//  - numbers: "four three one four six zero ..." -> 431460...
//  - emails:  "name [at] company [dot] test" / "name(at)company(dot)org"
// Works on the ORIGINAL text, so positions need no mapping.

import type { Match } from "./types";
import { detectPII } from "./pii";

const DIGIT_WORDS: Record<string, string> = {
  zero: "0", oh: "0", nought: "0", one: "1", two: "2", three: "3", four: "4",
  five: "5", six: "6", seven: "7", eight: "8", nine: "9",
};
const WORD = "(?:zero|oh|nought|one|two|three|four|five|six|seven|eight|nine)";

// 8 or more number words in a row (phones have 10 digits, Aadhaar 12, cards 16)
const NUMBER_RUN = new RegExp(`(?<![A-Za-z])${WORD}(?:[\\s,.-]+${WORD}){7,}(?![A-Za-z])`, "gi");

// name [at] domain [dot] tld  - brackets or parentheses required, to avoid
// false alarms on ordinary sentences like "meet at the office"
const BRACKET_EMAIL =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}\s*[[(]\s*at\s*[\])]\s*[A-Za-z0-9-]{1,63}(?:\s*(?:[[(]\s*dot\s*[\])]|\.)\s*[A-Za-z0-9-]{1,63}){1,8}(?![A-Za-z0-9])/gi;

export function detectWords(text: string): Match[] {
  const out: Match[] = [];

  for (const m of text.matchAll(NUMBER_RUN)) {
    const digits = m[0]
      .split(/[\s,.-]+/)
      .map((w) => DIGIT_WORDS[w.toLowerCase()] ?? "")
      .join("");
    const categories = new Set(detectPII(digits).map((x) => x.category));
    for (const category of categories) {
      out.push({ category, start: m.index!, end: m.index! + m[0].length, confidence: "medium" });
    }
  }

  for (const m of text.matchAll(BRACKET_EMAIL)) {
    // Must contain a "dot" part to look like a real address
    if (!/[[(]\s*dot\s*[\])]|\./i.test(m[0])) continue;
    out.push({ category: "EMAIL", start: m.index!, end: m.index! + m[0].length, confidence: "medium" });
  }

  return out;
}