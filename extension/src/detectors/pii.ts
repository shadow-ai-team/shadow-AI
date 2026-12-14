import type { Match } from "./types";
import { luhn, verhoeff } from "./checksums";

type Confidence = Match["confidence"];
// Returns a confidence level, or null to say "not a real match, skip it"
type Judge = (value: string, start: number, end: number, text: string) => Confidence | null;

// Runs one regex over the text and keeps the matches the judge accepts.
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

// True if a keyword appears within `window` characters of the match.
function near(text: string, start: number, end: number, keyword: RegExp, window = 30): boolean {
  const around = text.slice(Math.max(0, start - window), Math.min(text.length, end + window));
  return keyword.test(around);
}

// Compiled once when the file loads.
// Every pattern starts with a "not straight after" check (?<!...), so it can only
// begin at the START of a word or number. This keeps scans fast even on huge,
// strange input (protection against ReDoS - regex denial of service).
const RE = {
  AADHAAR: /(?<!\d)[2-9]\d{11}(?!\d)/g,
  // 5 letters, 4 digits, 1 letter; one optional space or dash between the parts
  PAN: /(?<![A-Za-z0-9])[A-Za-z]{5}[ -]?\d{4}[ -]?[A-Za-z](?![A-Za-z0-9])/g,
  CREDIT_CARD: /(?<!\d)\d{13,19}(?!\d)/g,
  // Local part 1-64 chars (email standard), domain parts up to 63, ending like ".com"
  EMAIL: /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}(?![A-Za-z])/g,
  PHONE_IN: /(?<![\d+])(?:\+91|91|0)?[6-9]\d{9}(?!\d)/g,
  IFSC: /(?<![A-Za-z0-9])[A-Z]{4}0[A-Z0-9]{6}(?![A-Za-z0-9])/g,
  PASSPORT_IN: /(?<![A-Za-z0-9])[A-Z]\d{7}(?![A-Za-z0-9])/g,
  BANK_ACCOUNT: /(?<!\d)\d{9,18}(?!\d)/g,
};

// Keywords (no "g" flag, so .test() is safe to reuse)
const ACCOUNT_WORDS = /\b(account|a\/c|acc\.?\s*no)/i;
const PASSPORT_WORDS = /passport/i;
const PAN_WORDS = /\bpan\b|permanent account/i;

export function detectPII(text: string): Match[] {
  return [
    // 12 digits, first digit 2-9, Verhoeff must pass
    ...collect(text, "AADHAAR", RE.AADHAAR, (v) => (verhoeff(v) ? "high" : null)),

    // PAN. Upper case = high. Lower case only counts if the word "PAN" is nearby,
    // because many usernames look like a lower-case PAN (e.g. "rahul1990k").
    ...collect(text, "PAN", RE.PAN, (v, s, e, t) => {
      if (!/[a-z]/.test(v)) return "high";
      return near(t, s, e, PAN_WORDS) ? "medium" : null;
    }),

    // 13-19 digits, Luhn must pass
    ...collect(text, "CREDIT_CARD", RE.CREDIT_CARD, (v) => (luhn(v) ? "high" : null)),

    ...collect(text, "EMAIL", RE.EMAIL, () => "high"),

    // Optional +91 / 91 / 0, then 10 digits starting 6-9.
    // With a prefix we are surer it is a phone number.
    ...collect(text, "PHONE_IN", RE.PHONE_IN, (v) => (v.length > 10 ? "high" : "medium")),

    // 4 letters, a zero, 6 letters or digits
    ...collect(text, "IFSC", RE.IFSC, () => "high"),

    // Letter + 7 digits. Common shape, so "high" only if the word passport is nearby
    ...collect(text, "PASSPORT_IN", RE.PASSPORT_IN, (_v, s, e, t) =>
      near(t, s, e, PASSPORT_WORDS) ? "high" : "low"
    ),

    // 9-18 digits ONLY when "account", "a/c" or "acc no" is within 30 characters
    ...collect(text, "BANK_ACCOUNT", RE.BANK_ACCOUNT, (_v, s, e, t) =>
      near(t, s, e, ACCOUNT_WORDS) ? "medium" : null
    ),
  ];
}