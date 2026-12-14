// Cleans text before detection, and remembers where each character came from.

export interface Normalized {
  text: string;      // the cleaned text
  starts: number[];  // starts[i] = where text[i] begins in the ORIGINAL
  ends: number[];    // ends[i]   = where text[i] ends in the ORIGINAL (exclusive)
}

export interface NormalizeOptions {
  // true (default): join digits split by up to 2 spaces . - / _ ( )
  // "loose": also across new lines and tabs, up to 4 separators in a row
  // false: do not join digits (used for secrets and code)
  joinDigits?: boolean | "loose";
  // true: also remove - and . inside words, and spaces between single letters/digits
  // ("KHV-PR-1251-L" -> "KHVPR1251L", "C O N F I D E N T I A L" -> "CONFIDENTIAL")
  compact?: boolean;
}

// Invisible characters people use to hide data from regex
const ZERO_WIDTH = new Set([
  "\u200B", // zero-width space
  "\u200C", // zero-width non-joiner
  "\u200D", // zero-width joiner
  "\u2060", // word joiner
  "\uFEFF", // byte order mark
  "\u00AD", // soft hyphen
]);

// Cyrillic and Greek letters that look exactly like Latin ones
const LOOKALIKES: Record<string, string> = {
  "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
  "Р": "P", "С": "C", "Т": "T", "Х": "X", "У": "Y",
  "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y",
  "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K",
  "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
  "ο": "o",
};

// Where "0" starts in other number systems. Each has 0-9 in a row.
// (Full-width digits like "１" are already handled by NFKC.)
const DIGIT_ZEROS = [
  0x0660, // Arabic-Indic
  0x06f0, // Extended Arabic-Indic
  0x0966, // Devanagari (Hindi, Marathi...)
  0x09e6, // Bengali
  0x0a66, // Gurmukhi (Punjabi)
  0x0ae6, // Gujarati
  0x0b66, // Odia
  0x0be6, // Tamil
  0x0c66, // Telugu
  0x0ce6, // Kannada
  0x0d66, // Malayalam
];

function toAsciiDigit(c: string): string {
  const cp = c.codePointAt(0)!;
  for (const zero of DIGIT_ZEROS) {
    if (cp >= zero && cp <= zero + 9) return String(cp - zero);
  }
  return c;
}

// "%40" -> "@". Only normal printable characters are decoded.
const PERCENT = /^%[0-9A-Fa-f]{2}$/;
function decodePercent(s: string): string | null {
  if (!PERCENT.test(s)) return null;
  const code = parseInt(s.slice(1), 16);
  return code >= 0x20 && code <= 0x7e ? String.fromCharCode(code) : null;
}

// Separators removed between digits
const DIGIT_SEPARATORS = new Set([" ", ".", "-", "/", "_", "(", ")"]);
const LOOSE_SEPARATORS = new Set([...DIGIT_SEPARATORS, "\n", "\r", "\t"]);

function isDigit(c: string | undefined): boolean {
  return c !== undefined && c >= "0" && c <= "9";
}
function isAlnum(c: string | undefined): boolean {
  return c !== undefined && /[A-Za-z0-9]/.test(c);
}

// Characters plus where each came from in the original text
interface Chars { chars: string[]; starts: number[]; ends: number[] }

function keep(out: Chars, from: Chars, k: number) {
  out.chars.push(from.chars[k]);
  out.starts.push(from.starts[k]);
  out.ends.push(from.ends[k]);
}

// Pass 1: %-decoding, NFKC, remove zero-width, map look-alikes and other digits
function cleanCharacters(input: string): Chars {
  const out: Chars = { chars: [], starts: [], ends: [] };
  for (let i = 0; i < input.length; ) {
    const decoded = input[i] === "%" ? decodePercent(input.slice(i, i + 3)) : null;
    if (decoded) {
      out.chars.push(decoded);
      out.starts.push(i);
      out.ends.push(i + 3);
      i += 3;
      continue;
    }
    const ch = String.fromCodePoint(input.codePointAt(i)!);
    const next = i + ch.length;
    if (!ZERO_WIDTH.has(ch)) {
      let mapped = ch.normalize("NFKC");
      mapped = Array.from(mapped, (c) => toAsciiDigit(LOOKALIKES[c] ?? c)).join("");
      for (const unit of mapped.split("")) {
        out.chars.push(unit);
        out.starts.push(i);
        out.ends.push(next);
      }
    }
    i = next;
  }
  return out;
}

// Compact: remove - and . inside words, and spaces between single letters/digits
function compactPass(a: Chars): Chars {
  const out: Chars = { chars: [], starts: [], ends: [] };
  const c = a.chars;
  for (let k = 0; k < c.length; k++) {
    const ch = c[k];
    const insideWord = (ch === "-" || ch === ".") && isAlnum(c[k - 1]) && isAlnum(c[k + 1]);
    const betweenSingles =
      ch === " " && isAlnum(c[k - 1]) && isAlnum(c[k + 1]) && !isAlnum(c[k - 2]) && !isAlnum(c[k + 2]);
    if (insideWord || betweenSingles) continue;
    keep(out, a, k);
  }
  return out;
}

// Join digits split by short runs of separators: "1234 5678" -> "12345678"
function joinDigitsPass(a: Chars, separators: Set<string>, maxRun: number): Chars {
  const out: Chars = { chars: [], starts: [], ends: [] };
  const c = a.chars;
  for (let k = 0; k < c.length; k++) {
    if (separators.has(c[k]) && isDigit(c[k - 1])) {
      let j = k;
      while (j < c.length && j - k <= maxRun && separators.has(c[j])) j++;
      if (j - k <= maxRun && isDigit(c[j])) {
        k = j - 1; // skip the whole run of separators
        continue;
      }
    }
    keep(out, a, k);
  }
  return out;
}

export function normalize(input: string, options: NormalizeOptions = {}): Normalized {
  let a = cleanCharacters(input);
  if (options.compact) a = compactPass(a);

  const mode = options.joinDigits ?? true;
  if (mode === "loose") a = joinDigitsPass(a, LOOSE_SEPARATORS, 4);
  else if (mode) a = joinDigitsPass(a, DIGIT_SEPARATORS, 2);

  return { text: a.chars.join(""), starts: a.starts, ends: a.ends };
}

// Used by the --no-normalize option: the text stays exactly as it is.
export function noNormalize(input: string): Normalized {
  const starts: number[] = [];
  const ends: number[] = [];
  for (let i = 0; i < input.length; i++) {
    starts.push(i);
    ends.push(i + 1);
  }
  return { text: input, starts, ends };
}