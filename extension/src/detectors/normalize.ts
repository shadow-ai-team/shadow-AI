// Cleans text before detection, and remembers where each character came from.

export interface Normalized {
  text: string;      // the cleaned text
  starts: number[];  // starts[i] = where text[i] begins in the ORIGINAL
  ends: number[];    // ends[i]   = where text[i] ends in the ORIGINAL (exclusive)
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

// "५" -> "5", anything else unchanged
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

// Characters removed when they sit between two digits: "1234 5678" -> "12345678"
const DIGIT_SEPARATORS = new Set([" ", ".", "-", "/", "_"]);
// Up to this many separators in a row are removed ("4111  1111" -> "41111111")
const MAX_SEPARATOR_RUN = 2;

function isDigit(c: string | undefined): boolean {
  return c !== undefined && c >= "0" && c <= "9";
}

export function normalize(input: string, options: { joinDigits?: boolean } = {}): Normalized {
  const joinDigits = options.joinDigits ?? true;

  // ---- Pass 1: %-decoding, NFKC, remove zero-width, map look-alikes and other digits ----
  const chars: string[] = [];
  const s1: number[] = [];
  const e1: number[] = [];

  for (let i = 0; i < input.length; ) {
    // URL-encoded character, e.g. "%40" -> "@" (points back to all 3 original characters)
    const decoded = input[i] === "%" ? decodePercent(input.slice(i, i + 3)) : null;
    if (decoded) {
      chars.push(decoded);
      s1.push(i);
      e1.push(i + 3);
      i += 3;
      continue;
    }

    const ch = String.fromCodePoint(input.codePointAt(i)!);
    const next = i + ch.length; // emojis take 2 positions, most chars take 1

    if (!ZERO_WIDTH.has(ch)) {
      // NFKC turns fancy forms into plain ones, e.g. full-width "１" -> "1"
      let out = ch.normalize("NFKC");
      out = Array.from(out, (c) => toAsciiDigit(LOOKALIKES[c] ?? c)).join("");
      for (const unit of out.split("")) {
        chars.push(unit);
        s1.push(i);
        e1.push(next);
      }
    }
    i = next;
  }

  // ---- Pass 2: join digits split by up to 2 spaces, dots, dashes, slashes or underscores ----
  const text: string[] = [];
  const starts: number[] = [];
  const ends: number[] = [];

  for (let k = 0; k < chars.length; k++) {
    if (joinDigits && DIGIT_SEPARATORS.has(chars[k]) && isDigit(chars[k - 1])) {
      // How many separators in a row start here? (stop counting after 3)
      let j = k;
      while (j < chars.length && j - k <= MAX_SEPARATOR_RUN && DIGIT_SEPARATORS.has(chars[j])) j++;
      if (j - k <= MAX_SEPARATOR_RUN && isDigit(chars[j])) {
        k = j - 1; // skip the whole run of separators
        continue;
      }
    }
    text.push(chars[k]);
    starts.push(s1[k]);
    ends.push(e1[k]);
  }

  return { text: text.join(""), starts, ends };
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