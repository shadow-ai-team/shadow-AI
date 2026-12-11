import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { redactText, mask } from "../src/content/redact";

const all = () => true;
const AWS = "AKIATESTFAKE00000001"; // fake

function redact(text: string, should = all) {
  return redactText(text, scan(text).matches, should);
}

describe("redactText()", () => {
  it("replaces a PAN", () => {
    expect(redact("My PAN is ABCDE1234F").text).toBe("My PAN is [PAN_1]");
  });
  it("replaces a PAN and an AWS key (Day 5 done-check)", () => {
    expect(redact(`PAN ABCDE1234F key ${AWS}`).text).toBe("PAN [PAN_1] key [AWS_KEY_1]");
  });
  it("numbers different values of the same category", () => {
    expect(redact("ABCDE1234F and PQRST5678Z").text).toBe("[PAN_1] and [PAN_2]");
  });
  it("gives the same value the same placeholder", () => {
    expect(redact("ABCDE1234F then ABCDE1234F").text).toBe("[PAN_1] then [PAN_1]");
  });
  it("replaces a spaced card using ORIGINAL positions", () => {
    expect(redact("card 4111 1111 1111 1111 ok").text).toBe("card [CREDIT_CARD_1] ok");
  });
  it("only replaces the categories it is told to", () => {
    const onlyPan = (c: string) => c === "PAN";
    expect(redact("ABCDE1234F demo.user@company.test", onlyPan).text)
      .toBe("[PAN_1] demo.user@company.test");
  });
  it("remembers the real values for Day 7", () => {
    const r = redact("My PAN is ABCDE1234F");
    expect(r.placeholders.get("[PAN_1]")).toBe("ABCDE1234F");
  });
});

describe("mask()", () => {
  it("hides the middle", () => expect(mask("ABCDE1234F")).toBe("AB••••••4F"));
  it("hides short values fully", () => expect(mask("abc")).toBe("•••"));
  it("does not show long blocks", () => expect(mask("x".repeat(50))).toBe("(50 characters hidden)"));
});