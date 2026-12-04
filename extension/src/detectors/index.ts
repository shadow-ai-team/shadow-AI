import { normalize, noNormalize } from "./normalize";
import { detectPII } from "./pii";
import type { Match, DetectionResult } from "./types";

export type { Match, DetectionResult } from "./types";

export interface ScanOptions {
  normalize?: boolean; // default true; false is used by the CLI's --no-normalize
}

const RANK = { high: 3, medium: 2, low: 1 } as const;

// When two matches overlap, keep the more confident one (then the longer one).
function dedupe(matches: Match[]): Match[] {
  const sorted = [...matches].sort(
    (a, b) =>
      RANK[b.confidence] - RANK[a.confidence] ||
      (b.end - b.start) - (a.end - a.start) ||
      a.start - b.start
  );
  const kept: Match[] = [];
  for (const m of sorted) {
    const overlaps = kept.some((k) => m.start < k.end && k.start < m.end);
    if (!overlaps) kept.push(m);
  }
  return kept.sort((a, b) => a.start - b.start);
}

export function scan(text: string, options: ScanOptions = {}): DetectionResult {
  const t0 = performance.now();

  // 1. Clean the text (or not, for the before/after test)
  const norm = options.normalize === false ? noNormalize(text) : normalize(text);

  // 2. Run detectors on the clean text
  const found = detectPII(norm.text);
  // (Day 4 adds: ...detectSecrets(norm.text), ...detectOther(norm.text))

  // 3. Map positions back to the ORIGINAL text
  const mapped = found.map((m) => ({
    ...m,
    start: norm.starts[m.start],
    end: norm.ends[m.end - 1],
  }));

  // 4. Remove overlaps
  const matches = dedupe(mapped);
  const categories = [...new Set(matches.map((m) => m.category))].sort();

  return {
    categories,
    matches,
    score: 0, // Day 4
    ms: performance.now() - t0,
  };
}