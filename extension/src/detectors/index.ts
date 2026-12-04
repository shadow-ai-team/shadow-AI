// Contract C3 - do not change these shapes without the team agreeing.

export interface Match {
  category: string;      // one of the C2 names, e.g. "PAN"
  start: number;         // index in the ORIGINAL text
  end: number;           // exclusive
  confidence: "high" | "medium" | "low";
}

export interface DetectionResult {
  categories: string[];  // unique, sorted
  matches: Match[];
  score: number;         // 0..1
  ms: number;            // scan time in milliseconds
}

export function scan(text: string): DetectionResult {
  const t0 = performance.now();
  // Detectors get added here on Day 3 and Day 4.
  return {
    categories: [],
    matches: [],
    score: 0,
    ms: performance.now() - t0,
  };
}