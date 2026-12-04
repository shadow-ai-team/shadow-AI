import type { Match } from "./types";

type Confidence = Match["confidence"];

function collect(text: string, category: string, re: RegExp, confidence: Confidence): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(re)) {
    const start = m.index!;
    out.push({ category, start, end: start + m[0].length, confidence });
  }
  return out;
}

// Compiled once when the file loads
const RE = {
  // AKIA or ASIA + 16 upper-case letters or digits
  AWS_KEY: /(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])/g,
  // AIza + 35 characters
  GOOGLE_API_KEY: /(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/g,
  // sk- or sk-proj- followed by 20+ characters
  OPENAI_KEY: /(?<![A-Za-z0-9_-])sk-(?:proj-)?[A-Za-z0-9_-]{20,}/g,
  // ghp_, gho_, ghu_, ghs_, ghr_ + 36 characters, or github_pat_...
  GITHUB_TOKEN: /(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})(?![A-Za-z0-9_])/g,
  // three base64url parts separated by dots, first starts with eyJ
  JWT: /(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}/g,
  // the whole key block, from BEGIN to END (or to the end of the text if END is missing)
  PRIVATE_KEY: /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)/g,
  // candidate tokens for the entropy check: 20+ key-like characters in a row
  TOKEN: /[A-Za-z0-9+/=_-]{20,}/g,
};

// How random a string looks, in bits per character.
// All the same letter = 0. Every character different = high.
export function shannonEntropy(s: string): number {
  const counts = new Map<string, number>();
  for (const c of s) counts.set(c, (counts.get(c) ?? 0) + 1);
  let h = 0;
  for (const n of counts.values()) {
    const p = n / s.length;
    h -= p * Math.log2(p);
  }
  return h;
}

// How many kinds of character: upper-case, lower-case, digits, symbols
function charTypes(s: string): number {
  let types = 0;
  if (/[A-Z]/.test(s)) types++;
  if (/[a-z]/.test(s)) types++;
  if (/[0-9]/.test(s)) types++;
  if (/[^A-Za-z0-9]/.test(s)) types++;
  return types;
}

// Tune this later using Manishka's evaluation results
const ENTROPY_THRESHOLD = 4.0;

export function detectSecrets(text: string): Match[] {
  const entropy: Match[] = [];
  for (const m of text.matchAll(RE.TOKEN)) {
    const token = m[0];
    if (shannonEntropy(token) > ENTROPY_THRESHOLD && charTypes(token) >= 3) {
      const start = m.index!;
      entropy.push({ category: "HIGH_ENTROPY_SECRET", start, end: start + token.length, confidence: "medium" });
    }
  }

  return [
    ...collect(text, "AWS_KEY", RE.AWS_KEY, "high"),
    ...collect(text, "GOOGLE_API_KEY", RE.GOOGLE_API_KEY, "high"),
    ...collect(text, "OPENAI_KEY", RE.OPENAI_KEY, "high"),
    ...collect(text, "GITHUB_TOKEN", RE.GITHUB_TOKEN, "high"),
    ...collect(text, "JWT", RE.JWT, "high"),
    ...collect(text, "PRIVATE_KEY", RE.PRIVATE_KEY, "high"),
    // Entropy matches are "medium". If a known key is in the same place,
    // the "high" one wins in dedupe, so this only catches UNKNOWN keys.
    ...entropy,
  ];
}