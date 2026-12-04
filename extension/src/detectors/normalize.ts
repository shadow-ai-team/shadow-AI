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

// Characters removed when they sit between two digits: "1234 5678" -> "12345678"
const DIGIT_SEPARATORS = new Set([" ", ".", "-"]);

function isDigit(c: string | undefined): boolean {
  return c !== undefined && c >= "0" && c <= "9";
}

export function normalize(input: string, options: { joinDigits?: boolean } = {}): Normalized {
  const joinDigits = options.joinDigits ?? true;  // ---- Pass 1: NFKC, remove zero-width characters, map look-alikes ----
  const chars: string[] = [];
  const s1: number[] = [];
  const e1: number[] = [];

  for (let i = 0; i < input.length; ) {
    const ch = String.fromCodePoint(input.codePointAt(i)!);
    const next = i + ch.length; // emojis take 2 positions, most chars take 1

    if (!ZERO_WIDTH.has(ch)) {
      // NFKC turns fancy forms into plain ones, e.g. full-width "１" -> "1"
      let out = ch.normalize("NFKC");
      out = Array.from(out, (c) => LOOKALIKES[c] ?? c).join("");
      for (const unit of out.split("")) {
        chars.push(unit);
        s1.push(i);
        e1.push(next);
      }
    }
    i = next;
  }

  // ---- Pass 2: join digits split by a single space, dot or dash ----
  const text: string[] = [];
  const starts: number[] = [];
  const ends: number[] = [];

  for (let k = 0; k < chars.length; k++) {
    const c = chars[k];
    if (joinDigits && DIGIT_SEPARATORS.has(c) && isDigit(chars[k - 1]) && isDigit(chars[k + 1])) {
      continue; // skip the separator
    }
    text.push(c);
    starts.push(s1[k]);
    ends.push(e1[k]);
  }

  return { text: text.join(""), starts, ends };
}

// Used by the --no-normalize option (Day 4): the text stays exactly as it is.
export function noNormalize(input: string): Normalized {
  const starts: number[] = [];
  const ends: number[] = [];
  for (let i = 0; i < input.length; i++) {
    starts.push(i);
    ends.push(i + 1);
  }
  return { text: input, starts, ends };
}