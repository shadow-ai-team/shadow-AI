import { normalize, noNormalize, type Normalized } from "./normalize";
import { detectPII } from "./pii";
import { detectSecrets } from "./secrets";
import { detectOther, detectConfidential } from "./other";
import { detectEncoded } from "./encoded";
import { detectWords } from "./words";
import { computeScore } from "./score";
import type { Match, DetectionResult } from "./types";

export type { Match, DetectionResult } from "./types";

export interface ScanOptions {
  normalize?: boolean; // default true; false = the CLI's --no-normalize
}

const RANK = { high: 3, medium: 2, low: 1 } as const;

// Categories that cover a whole block and should not compete in dedupe
const BLOCK_CATEGORIES = new Set(["SOURCE_CODE"]);

// How dangerous a category is (its scoring weight): a secret (0.9) beats an email (0.3)
const weight = (category: string) => computeScore([category]);

// When matches overlap keep ONE: most confident, then most dangerous, then longest
function dedupe(matches: Match[]): Match[] {
  const blocks = matches.filter((m) => BLOCK_CATEGORIES.has(m.category));
  const values = matches.filter((m) => !BLOCK_CATEGORIES.has(m.category));

  const sorted = [...values].sort(
    (a, b) =>
      RANK[b.confidence] - RANK[a.confidence] ||
      weight(b.category) - weight(a.category) ||
      (b.end - b.start) - (a.end - a.start) ||
      a.start - b.start
  );
  const kept: Match[] = [];
  for (const m of sorted) {
    if (!kept.some((k) => m.start < k.end && k.start < m.end)) kept.push(m);
  }
  return [...kept, ...blocks].sort((a, b) => a.start - b.start);
}

// Turn positions in a cleaned text back into positions in the original
function mapBack(found: Match[], norm: Normalized): Match[] {
  return found.map((m) => ({
    ...m,
    start: norm.starts[m.start],
    end: norm.ends[m.end - 1],
  }));
}

// A phone number WITHOUT +91 that was written with separators (e.g. "7672-4238-84")
// is often a product code. Keep it only if it looks or sounds like a phone number.
const PHONE_WORDS = /\b(call|phone|mobile|mob|cell|contact|whats\s?app|ph|tel|telephone|sms|dial|reach)\b/i;

function keepPhone(m: Match, text: string): boolean {
  if (m.category !== "PHONE_IN" || m.confidence === "high") return true;
  const original = text.slice(m.start, m.end);
  if (/^\d{10}$/.test(original)) return true;          // written as one number
  if (/^\d{5}[ -]\d{5}$/.test(original)) return true;  // usual "98765 43210" grouping
  const around = text.slice(Math.max(0, m.start - 30), Math.min(text.length, m.end + 30));
  return PHONE_WORDS.test(around);
}

export function scan(text: string, options: ScanOptions = {}): DetectionResult {
  const t0 = performance.now();
  let found: Match[];

  if (options.normalize === false) {
    // Before/after test: no cleaning and no extra decoding at all
    const plain = noNormalize(text);
    found = [...detectPII(plain.text), ...detectSecrets(plain.text), ...detectOther(plain.text)];
  } else {
    const pii = normalize(text);                              // digits joined
    const loose = normalize(text, { joinDigits: "loose" });   // also across new lines
    const compact = normalize(text, { compact: true });       // "KHV-PR-1251-L", "C O N F..."
    const raw = normalize(text, { joinDigits: false });       // for secrets and code

    found = [
      ...mapBack(detectEncoded(raw.text), raw),
      ...detectWords(text),
      ...mapBack(detectPII(pii.text), pii),
      ...mapBack(detectPII(loose.text), loose),
      ...mapBack(detectPII(compact.text), compact),
      ...mapBack(detectSecrets(raw.text), raw),
      ...mapBack(detectOther(raw.text), raw),
      ...mapBack(detectConfidential(compact.text), compact),
    ];
  }

  const matches = dedupe(found.filter((m) => keepPhone(m, text)));
  const categories = [...new Set(matches.map((m) => m.category))].sort();

  return {
    categories,
    matches,
    score: computeScore(categories),
    ms: performance.now() - t0,
  };
}