// Contract C3 - do not change without the team agreeing.

export interface Match {
  category: string;      // one of the C2 names, e.g. "PAN"
  start: number;         // index in the ORIGINAL text
  end: number;           // exclusive
  confidence: "high" | "medium" | "low";
}

export interface DetectionResult {
  categories: string[];  // unique, sorted
  matches: Match[];
  score: number;         // 0..1 (scoring is added on Day 4)
  ms: number;            // scan time in milliseconds
}