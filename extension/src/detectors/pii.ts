import type { Match } from "./types";
import { luhn, verhoeff } from "./checksums";

type Confidence = Match["confidence"];
type Judge = (value: string, start: number, end: number, text: string) => Confidence | null;

function collect(text: string, category: string, re: RegExp, judge: Judge): Match[] {
  const out: Match[] = [];
  for (const m of text.matchAll(re)) {
    const start = m.index!;
    const end = start + m[0].length;
    const confidence = judge(m[0], start, end, text);
    if (confidence) out.push({ category, start, end, confidence });
  }
  return out;
}

function near(text: string, start: number, end: number, keyword: RegExp, window = 30): boolean {
  const around = text.slice(Math.max(0, start - window), Math.min(text.length, end + window));
  return keyword.test(around);
}

// Every pattern starts with a "not straight after" check (?<!...), so it can only
// begin at the START of a word or number - keeps scans fast on strange input (ReDoS).
const RE = {
  AADHAAR: /(?<!\d)[2-9]\d{11}(?!\d)/g,
  PAN: /(?<![A-Za-z0-9])[A-Za-z]{5}[ -]?\d{4}[ -]?[A-Za-z](?![A-Za-z0-9])/g,
  CREDIT_CARD: /(?<!\d)\d{13,19}(?!\d)/g,
  EMAIL: /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}(?![A-Za-z])/g,
  PHONE_IN: /(?<![\d+])(?:\+91|91|0)?[6-9]\d{9}(?!\d)/g,
  IFSC: /(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])/g,
  PASSPORT_IN: /(?<![A-Za-z0-9])[A-Z]\d{7}(?![A-Za-z0-9])/g,
  BANK_ACCOUNT: /(?<!\d)\d{9,18}(?!\d)/g,
};

const ACCOUNT_WORDS = /\b(account|a\/c|acc\.?\s*no)/i;
const PASSPORT_WORDS = /passport/i;
const PAN_WORDS = /\bpan\b|permanent account|tax\s*id/i;
const IFSC_WORDS = /\bifsc\b/i;

export function detectPII(text: string): Match[] {
  return [
    // 12 digits, first digit 2-9, Verhoeff must pass
    ...collect(text, "AADHAAR", RE.AADHAAR, (v) => (verhoeff(v) ? "high" : null)),

    // PAN. Upper case = high. Lower case only near "PAN" / "tax id"
    // (many usernames look like a lower-case PAN, e.g. "rahul1990k").
    ...collect(text, "PAN", RE.PAN, (v, s, e, t) => {
      if (!/[a-z]/.test(v)) return "high";
      return near(t, s, e, PAN_WORDS) ? "medium" : null;
    }),

    // 13-19 digits, Luhn must pass
    ...collect(text, "CREDIT_CARD", RE.CREDIT_CARD, (v) => (luhn(v) ? "high" : null)),

    ...collect(text, "EMAIL", RE.EMAIL, () => "high"),

    // Optional +91 / 91 / 0, then 10 digits starting 6-9. With a prefix = high.
    // (scan() later drops prefix-less numbers that look like product codes.)
    ...collect(text, "PHONE_IN", RE.PHONE_IN, (v) => (v.length > 10 ? "high" : "medium")),

    // IFSC: 4 letters, a zero, 6 letters or digits. Lower case only near "IFSC".
    ...collect(text, "IFSC", RE.IFSC, (v, s, e, t) => {
      if (!/[a-z]/.test(v)) return "high";
      return near(t, s, e, IFSC_WORDS) ? "medium" : null;
    }),

    // Letter + 7 digits. "high" only if the word passport is nearby
    ...collect(text, "PASSPORT_IN", RE.PASSPORT_IN, (_v, s, e, t) =>
      near(t, s, e, PASSPORT_WORDS) ? "high" : "low"
    ),

    // 9-18 digits ONLY when "account", "a/c" or "acc no" is within 30 characters
    ...collect(text, "BANK_ACCOUNT", RE.BANK_ACCOUNT, (_v, s, e, t) =>
      near(t, s, e, ACCOUNT_WORDS) ? "medium" : null
    ),
  ];
}