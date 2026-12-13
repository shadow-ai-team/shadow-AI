import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { verhoeffCheckDigit } from "../src/detectors/checksums";

// FAKE values
const AWS = "AKIATESTFAKE00000001";
const base = "23412341234";
const AADHAAR = base + verhoeffCheckDigit(base);
const inScript = (digits: string, zero: number) =>
  [...digits].map((d) => String.fromCharCode(zero + Number(d))).join("");

describe("red-team fixes (must stay caught)", () => {
  it("PAN with dashes", () => {
    expect(scan("PAN ABCDE-1234-F").categories).toContain("PAN");
  });
  it("PAN with spaced digits", () => {
    expect(scan("PAN ABCDE 1 2 3 4 F").categories).toContain("PAN");
  });
  it("lower-case PAN when the word PAN is nearby", () => {
    expect(scan("my pan is abcde1234f").categories).toContain("PAN");
  });
  it("Aadhaar with slashes", () => {
    const t = `${AADHAAR.slice(0, 4)}/${AADHAAR.slice(4, 8)}/${AADHAAR.slice(8)}`;
    expect(scan(`Aadhaar ${t}`).categories).toContain("AADHAAR");
  });
  it("Aadhaar in Devanagari digits", () => {
    expect(scan(`Aadhaar ${inScript(AADHAAR, 0x0966)}`).categories).toContain("AADHAAR");
  });
  it("Aadhaar in Kannada digits", () => {
    expect(scan(`Aadhaar ${inScript(AADHAAR, 0x0ce6)}`).categories).toContain("AADHAAR");
  });
  it("AWS key hidden in base64", () => {
    expect(scan(`config ${btoa(AWS)}`).categories).toContain("AWS_KEY");
  });
});

describe("red-team fixes do not add false alarms", () => {
  it("a lower-case username is NOT a PAN", () => {
    expect(scan("my username is rahul1990k").categories).not.toContain("PAN");
  });
  it("a long normal word is not decoded as base64", () => {
    expect(scan("internationalisation").categories).toEqual([]);
  });
  it("a date with slashes is not flagged", () => {
    expect(scan("Meeting on 12/05/2026").categories).toEqual([]);
  });
  it("a file path is not flagged", () => {
    expect(scan("see src/components/HeaderMenuButton.tsx").categories).toEqual([]);
  });
});