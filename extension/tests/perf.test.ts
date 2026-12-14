import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";

const AWS = "AKIATESTFAKE00000001"; // fake

function makeText(size: number): string {
  const chunk =
    `Meeting notes: the customer called about order 48213. PAN ABCDE1234F, phone 9876543210, key ${AWS}. ` +
    "We agreed to follow up next week with the revised quote and delivery plan.\n";
  return chunk.repeat(Math.ceil(size / chunk.length)).slice(0, size);
}

// Best of 3 runs (after a warm-up), so a busy laptop does not fail the test
function timed(text: string): number {
  scan(text); // warm-up
  let best = Infinity;
  for (let i = 0; i < 3; i++) best = Math.min(best, scan(text).ms);
  return best;
}

describe("speed", () => {
  it("scans 5,000 characters in under 100 ms", () => {
    const ms = timed(makeText(5000));
    console.log(`5,000 chars: ${ms.toFixed(1)} ms`);
    expect(ms).toBeLessThan(100);
  });

  it("scans 50,000 characters in under 500 ms", () => {
    const ms = timed(makeText(50000));
    console.log(`50,000 chars: ${ms.toFixed(1)} ms`);
    expect(ms).toBeLessThan(500);
  });
});

// Attack shapes: huge, strange input designed to make regexes slow (ReDoS)
describe("does not freeze on attack-shaped input (50,000 chars)", () => {
  const attacks: Record<string, string> = {
    "one long word": "A".repeat(50000),
    "lower-case word": "a".repeat(50000),
    "one long number": "1".repeat(50000),
    "many @ signs": "a@".repeat(25000),
    "dots and letters": "a.".repeat(25000),
    "spaced digits": "1 ".repeat(25000),
    "many semicolons": "x;\n".repeat(16000),
  };

  for (const [name, text] of Object.entries(attacks)) {
    it(name, () => {
      const ms = timed(text);
      console.log(`${name}: ${ms.toFixed(1)} ms`);
      expect(ms).toBeLessThan(500);
    });
  }
});