import type { Match } from "../detectors/index";

export interface Redacted {
  text: string;                      // the text with placeholders
  placeholders: Map<string, string>; // "[PAN_1]" -> real value (Day 7; memory only!)
  count: number;                     // how many values were replaced
}

export function redactText(
  text: string,
  matches: Match[],
  shouldRedact: (category: string) => boolean
): Redacted {
  // Pick the matches to replace, in reading order, skipping any overlap
  const chosen: Match[] = [];
  let lastEnd = -1;
  for (const m of [...matches].sort((a, b) => a.start - b.start)) {
    if (!shouldRedact(m.category) || m.start < lastEnd) continue;
    chosen.push(m);
    lastEnd = m.end;
  }

  // Give each one a placeholder; the same value gets the same placeholder
  const counters = new Map<string, number>();
  const byValue = new Map<string, string>();
  const placeholders = new Map<string, string>();
  const labels = chosen.map((m) => {
    const value = text.slice(m.start, m.end);
    const key = `${m.category}|${value}`;
    let label = byValue.get(key);
    if (!label) {
      const n = (counters.get(m.category) ?? 0) + 1;
      counters.set(m.category, n);
      label = `[${m.category}_${n}]`;
      byValue.set(key, label);
      placeholders.set(label, value);
    }
    return label;
  });

  // Replace from the END backwards, so earlier positions stay correct
  let out = text;
  for (let i = chosen.length - 1; i >= 0; i--) {
    out = out.slice(0, chosen[i].start) + labels[i] + out.slice(chosen[i].end);
  }
  return { text: out, placeholders, count: chosen.length };
}

// Safe preview for the warning box: "ABCDE1234F" -> "AB••••••4F"
export function mask(value: string): string {
  const v = value.trim();
  if (v.includes("\n") || v.length > 40) return `(${v.length} characters hidden)`;
  if (v.length <= 4) return "•".repeat(v.length);
  return v.slice(0, 2) + "•".repeat(Math.min(v.length - 4, 8)) + v.slice(-2);
}