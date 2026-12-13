import { normalize, noNormalize, type Normalized } from "./normalize";
import { detectPII } from "./pii";
import { detectSecrets } from "./secrets";
import { detectOther } from "./other";
import { detectEncoded } from "./encoded";
import { computeScore } from "./score";
import type { Match, DetectionResult } from "./types";

export type { Match, DetectionResult } from "./types";

export interface ScanOptions {
  normalize?: boolean; // default true; false = the CLI's --no-normalize
}

const RANK = { high: 3, medium: 2, low: 1 } as const;

// Categories that cover a whole block and should not compete in dedupe
const BLOCK_CATEGORIES = new Set(["SOURCE_CODE"]);

function dedupe(matches: Match[]): Match[] {
  const blocks = matches.filter((m) => BLOCK_CATEGORIES.has(m.category));
  const values = matches.filter((m) => !BLOCK_CATEGORIES.has(m.category));

  const sorted = [...values].sort(
    (a, b) =>
      RANK[b.confidence] - RANK[a.confidence] ||
      (b.end - b.start) - (a.end - a.start) ||
      a.start - b.start
  );
  const kept: Match[] = [];
  for (const m of sorted) {
    if (!kept.some((k) => m.start < k.end && k.start < m.end)) kept.push(m);
  }
  return [...kept, ...blocks].sort((a, b) => a.start - b.start);
}

// Turn positions in the cleaned text back into positions in the original
function mapBack(found: Match[], norm: Normalized): Match[] {
  return found.map((m) => ({
    ...m,
    start: norm.starts[m.start],
    end: norm.ends[m.end - 1],
  }));
}

export function scan(text: string, options: ScanOptions = {}): DetectionResult {
  const t0 = performance.now();
  const useNormalize = options.normalize !== false;

  // Clean text for PII (digits joined) and for secrets/code (digits NOT joined)
  const piiText = useNormalize ? normalize(text) : noNormalize(text);
  const rawText = useNormalize ? normalize(text, { joinDigits: false }) : piiText;

  const found = [
    // Base64 decoding is part of the "normalizer" defences, so --no-normalize turns it off.
    // It comes first so that, on the same span, its category wins over HIGH_ENTROPY_SECRET.
    ...(useNormalize ? mapBack(detectEncoded(rawText.text), rawText) : []),
    ...mapBack(detectPII(piiText.text), piiText),
    ...mapBack(detectSecrets(rawText.text), rawText),
    ...mapBack(detectOther(rawText.text), rawText),
  ];

  const matches = dedupe(found);
  const categories = [...new Set(matches.map((m) => m.category))].sort();

  return {
    categories,
    matches,
    score: computeScore(categories),
    ms: performance.now() - t0,
  };
}