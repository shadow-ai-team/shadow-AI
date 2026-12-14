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

const RE = {
  AWS_KEY: /(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])/g,
  GOOGLE_API_KEY: /(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/g,
  OPENAI_KEY: /(?<![A-Za-z0-9_-])sk-(?:proj-)?[A-Za-z0-9_-]{20,}/g,
  GITHUB_TOKEN: /(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})(?![A-Za-z0-9_])/g,
  // three base64url parts, first starts with eyJ; spaces or a new line after a dot are allowed
  JWT: /(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{5,}\.\s*[A-Za-z0-9_-]{5,}\.\s*[A-Za-z0-9_-]{5,}/g,
  // the whole key block, from BEGIN to END (or to the end of the text if END is missing)
  PRIVATE_KEY: /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)/g,
  // A private key pasted WITHOUT its BEGIN line (standard opening bytes of RSA/EC keys)
  PRIVATE_KEY_BODY:
    /(?<![A-Za-z0-9+/])(?:MII[A-Za-z0-9+/]{3}IBADANBgkqhkiG9w0BAQEFAAS|MII[A-Za-z0-9+/]{3}IBAAKC|MHcCAQEEI|MIGHAgEAMBMGByqGSM49)[A-Za-z0-9+/=]*(?:[ \t]*\r?\n[ \t]*[A-Za-z0-9+/=]{16,})*/g,
  TOKEN: /[A-Za-z0-9+/=_-]{20,}/g,
};

// ---------- Keys split by whitespace: "AKIA2E 5MZL5GJ81NG2QG", "AKIA2E\t5MZL..." ----------

const KEY_START = /(?<![A-Za-z0-9_-])(?:AKIA|ASIA|AIza|sk-|gh[pousr]_|github_pat_)/g;
const KEY_CHAR = /[A-Za-z0-9_-]/;
const SPACE = /\s/;
const MAX_GAPS = 2;     // at most 2 places where the key is split
const MAX_GAP_SIZE = 3; // each split is at most 3 whitespace characters (spaces, tab, new line)

// [category, pattern anchored at the start, must mix character types]
const SPLIT_KEYS: [string, RegExp, boolean][] = [
  ["AWS_KEY", /^(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])/, false],
  ["GOOGLE_API_KEY", /^AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/, false],
  ["OPENAI_KEY", /^sk-(?:proj-)?[A-Za-z0-9_-]{20,}/, true],
  ["GITHUB_TOKEN", /^(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})(?![A-Za-z0-9_])/, true],
];

// How long a complete key of this kind is (gaps are only skipped before this length)
function minLengthFor(prefix: string): number {
  if (prefix.startsWith("AKIA") || prefix.startsWith("ASIA")) return 20;
  if (prefix.startsWith("AIza")) return 39;
  if (prefix.startsWith("sk-")) return 23;
  if (prefix.startsWith("github_pat_")) return 33;
  return 40; // ghp_ etc.
}

function detectSplitKeys(text: string): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(KEY_START)) {
    const start = m.index!;
    const minLength = minLengthFor(m[0]);
    const joined: string[] = [];
    const origin: number[] = [];
    let gaps = 0;

    for (let i = start; i < text.length && joined.length < 120; i++) {
      const c = text[i];

      if (SPACE.test(c)) {
        // How long is this run of whitespace?
        let j = i;
        while (j < text.length && SPACE.test(text[j])) j++;
        const size = j - i;
        // Skip it ONLY if: few gaps so far, short gap, key not complete yet,
        // and key characters on both sides
        if (
          gaps < MAX_GAPS && size <= MAX_GAP_SIZE && joined.length < minLength &&
          KEY_CHAR.test(text[i - 1] ?? "") && KEY_CHAR.test(text[j] ?? "")
        ) {
          gaps++;
          i = j - 1; // jump over the whole gap
          continue;
        }
        break;
      }

      if (!KEY_CHAR.test(c)) break;
      joined.push(c);
      origin.push(i);
    }
    if (gaps === 0) continue; // not split: the normal patterns handle it

    const s = joined.join("");
    for (const [category, re, needsMix] of SPLIT_KEYS) {
      const hit = re.exec(s);
      if (!hit) continue;
      if (needsMix && charTypes(hit[0]) < 3) continue; // "sk-" followed by ordinary words
      const end = origin[hit[0].length - 1] + 1;
      if (!SPACE.test(text.slice(start, end))) continue; // must really be split
      out.push({ category, start, end, confidence: "high" });
      break;
    }
  }
  return out;
}

// ---------- Entropy ----------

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

function charTypes(s: string): number {
  let types = 0;
  if (/[A-Z]/.test(s)) types++;
  if (/[a-z]/.test(s)) types++;
  if (/[0-9]/.test(s)) types++;
  if (/[^A-Za-z0-9]/.test(s)) types++;
  return types;
}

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
    ...collect(text, "PRIVATE_KEY", RE.PRIVATE_KEY_BODY, "high"),
    ...detectSplitKeys(text),
    ...entropy,
  ];
}