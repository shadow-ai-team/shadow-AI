// Finds sensitive data hidden inside base64-encoded text.
// Example: "QUtJQVRFU1RGQUtFMDAwMDAwMDE=" decodes to an AWS key.

import type { Match } from "./types";
import { normalize } from "./normalize";
import { detectPII } from "./pii";
import { detectSecrets } from "./secrets";

// 16+ base64 characters (standard or URL-safe), with optional "=" padding
const BASE64 = /(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/_-]{16,}={0,2}(?![A-Za-z0-9+/=_-])/g;

// Skip huge blobs (like embedded images) so scans stay fast
const MAX_LENGTH = 10000;

function decodeBase64(s: string): string | null {
  try {
    const standard = s.replace(/-/g, "+").replace(/_/g, "/");
    const padded = standard + "=".repeat((4 - (standard.length % 4)) % 4);
    const out = atob(padded);
    // Only keep it if it decodes to readable text (most random words decode to junk)
    let readable = 0;
    for (let i = 0; i < out.length; i++) {
      const c = out.charCodeAt(i);
      if ((c >= 32 && c < 127) || c === 9 || c === 10 || c === 13) readable++;
    }
    return out.length > 0 && readable / out.length > 0.9 ? out : null;
  } catch {
    return null; // not valid base64
  }
}

export function detectEncoded(text: string): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(BASE64)) {
    if (m[0].length > MAX_LENGTH) continue;
    const decoded = decodeBase64(m[0]);
    if (!decoded) continue;

    // Scan the decoded text (one level deep only). Secrets first: they are more severe.
    const inner = [...detectSecrets(decoded), ...detectPII(normalize(decoded).text)];
    const categories = [...new Set(inner.map((x) => x.category))];

    // Point at the whole encoded string in the original text
    for (const category of categories) {
      out.push({ category, start: m.index!, end: m.index! + m[0].length, confidence: "medium" });
    }
  }
  return out;
}