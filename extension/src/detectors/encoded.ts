// Finds sensitive data hidden by encoding:
//  - base64:  "QUtJQVRFU1RGQUtFMDAwMDAwMDE="  -> an AWS key
//  - hex:     "414b4941..."                    -> an AWS key
//  - pieces:  "AKIA" + "TESTFAKE00000001"      -> an AWS key (string concatenation in code)

import type { Match } from "./types";
import { normalize } from "./normalize";
import { detectPII } from "./pii";
import { detectSecrets } from "./secrets";

const BASE64 = /(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/_-]{12,}={0,2}(?![A-Za-z0-9+/=_-])/g;
const HEX = /(?<![0-9A-Za-z])(?:[0-9A-Fa-f]{2}){8,}(?![0-9A-Za-z])/g;
// Two or more quoted strings joined with +   e.g.  "AKIA" + "T5VC..."
const CONCAT = /(["'`])[^"'`\n]{0,200}\1(?:\s*\+\s*(["'`])[^"'`\n]{0,200}\2)+/g;
const PIECE = /(["'`])([^"'`\n]{0,200})\1/g;

// Skip huge blobs (like embedded images) so scans stay fast
const MAX_LENGTH = 10000;

// Only use decoded text if it is readable (random words decode to junk)
function readable(s: string): boolean {
  if (s.length === 0) return false;
  let ok = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if ((c >= 32 && c < 127) || c === 9 || c === 10 || c === 13) ok++;
  }
  return ok / s.length > 0.9;
}

function decodeBase64(s: string): string | null {
  try {
    const standard = s.replace(/-/g, "+").replace(/_/g, "/");
    const padded = standard + "=".repeat((4 - (standard.length % 4)) % 4);
    const out = atob(padded);
    return readable(out) ? out : null;
  } catch {
    return null;
  }
}

function decodeHex(s: string): string | null {
  let out = "";
  for (let i = 0; i < s.length; i += 2) out += String.fromCharCode(parseInt(s.slice(i, i + 2), 16));
  return readable(out) ? out : null;
}

// Which categories are inside this decoded text? (one level deep only)
function categoriesIn(decoded: string): string[] {
  const inner = [...detectSecrets(decoded), ...detectPII(normalize(decoded).text)];
  let categories = [...new Set(inner.map((x) => x.category))];
  // If a real key type was found, "high entropy" adds nothing
  if (categories.length > 1) categories = categories.filter((c) => c !== "HIGH_ENTROPY_SECRET");
  return categories;
}

function report(out: Match[], categories: string[], start: number, end: number, confidence: Match["confidence"]) {
  for (const category of categories) out.push({ category, start, end, confidence });
}

export function detectEncoded(text: string): Match[] {
  const out: Match[] = [];

  // Pieces of a string joined in code: "AKIA" + "..." -> "AKIA..."
  for (const m of text.matchAll(CONCAT)) {
    const joined = [...m[0].matchAll(PIECE)].map((p) => p[2]).join("");
    report(out, categoriesIn(joined), m.index!, m.index! + m[0].length, "high");
  }

  for (const m of text.matchAll(BASE64)) {
    if (m[0].length > MAX_LENGTH) continue;
    const decoded = decodeBase64(m[0]);
    if (decoded) report(out, categoriesIn(decoded), m.index!, m.index! + m[0].length, "medium");
  }

  for (const m of text.matchAll(HEX)) {
    if (m[0].length > MAX_LENGTH) continue;
    const decoded = decodeHex(m[0]);
    if (decoded) report(out, categoriesIn(decoded), m.index!, m.index! + m[0].length, "medium");
  }

  return out;
}