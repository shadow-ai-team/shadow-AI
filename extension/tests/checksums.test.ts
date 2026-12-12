import { describe, it, expect } from "vitest";
import { luhn, verhoeff, verhoeffCheckDigit } from "../src/detectors/checksums";

describe("luhn()", () => {
  it("accepts the standard test card number", () => {
    expect(luhn("4111111111111111")).toBe(true);
  });
  it("rejects a wrong last digit", () => {
    expect(luhn("4111111111111112")).toBe(false);
  });
  it("rejects non-digits", () => {
    expect(luhn("4111a11111111111")).toBe(false);
  });
});

describe("verhoeff()", () => {
  it("makes the known check digit (236 -> 3)", () => {
    expect(verhoeffCheckDigit("236")).toBe(3);
  });
  it("accepts a correct number", () => {
    expect(verhoeff("2363")).toBe(true);
  });
  it("rejects a wrong last digit", () => {
    expect(verhoeff("2364")).toBe(false);
  });
});