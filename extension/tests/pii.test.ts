import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { verhoeffCheckDigit } from "../src/detectors/checksums";

// A FAKE Aadhaar: made-up digits + a correct check digit
const base = "23412341234";
const FAKE_AADHAAR = base + verhoeffCheckDigit(base);
const BAD_AADHAAR = base + ((verhoeffCheckDigit(base) + 1) % 10);

describe("PAN", () => {
  it("finds a PAN with correct start and end (Day 3 done-check)", () => {
    const r = scan("My PAN is ABCDE1234F");
    expect(r.categories).toEqual(["PAN"]);
    expect(r.matches[0].start).toBe(10);
    expect(r.matches[0].end).toBe(20);
  });
  it("ignores a PAN inside a longer word", () => {
    expect(scan("XABCDE1234FY").categories).toEqual([]);
  });
  it("finds a PAN hidden with a zero-width space", () => {
    expect(scan("PAN ABCDE\u200B1234F").categories).toEqual(["PAN"]);
  });
});

describe("AADHAAR", () => {
  it("finds a valid number", () => {
    expect(scan(`Aadhaar ${FAKE_AADHAAR}`).categories).toContain("AADHAAR");
  });
  it("finds a spaced number and points at the original text", () => {
    const spaced = `${FAKE_AADHAAR.slice(0, 4)} ${FAKE_AADHAAR.slice(4, 8)} ${FAKE_AADHAAR.slice(8)}`;
    const r = scan(`Aadhaar ${spaced}`);
    expect(r.categories).toContain("AADHAAR");
    expect(r.matches[0].start).toBe(8);
    expect(r.matches[0].end).toBe(8 + spaced.length);
  });
  it("ignores 12 digits that fail Verhoeff", () => {
    expect(scan(`id ${BAD_AADHAAR}`).categories).not.toContain("AADHAAR");
  });
});

describe("CREDIT_CARD", () => {
  it("finds a spaced test card", () => {
    expect(scan("card 4111 1111 1111 1111").categories).toEqual(["CREDIT_CARD"]);
  });
  it("ignores a number that fails Luhn", () => {
    expect(scan("4111111111111112").categories).toEqual([]);
  });
});

describe("EMAIL", () => {
  it("finds an email", () => {
    expect(scan("mail demo.user@company.test").categories).toEqual(["EMAIL"]);
  });
  it("ignores an @ with no domain", () => {
    expect(scan("meet @ noon").categories).toEqual([]);
  });
});

describe("PHONE_IN", () => {
  it("finds +91 with spaces", () => {
    expect(scan("call +91 98765 43210").categories).toEqual(["PHONE_IN"]);
  });
  it("finds a plain 10-digit mobile", () => {
    expect(scan("ph 9876543210").categories).toEqual(["PHONE_IN"]);
  });
  it("ignores a number starting with 5", () => {
    expect(scan("ph 5876543210").categories).toEqual([]);
  });
});

describe("IFSC", () => {
  it("finds an IFSC", () => {
    expect(scan("IFSC ABCD0123456").categories).toEqual(["IFSC"]);
  });
  it("ignores it when the 5th character is not 0", () => {
    expect(scan("code ABCD1123456").categories).toEqual([]);
  });
});

describe("PASSPORT_IN", () => {
  it("finds a passport number with high confidence near the word passport", () => {
    const r = scan("passport A1234567");
    expect(r.categories).toEqual(["PASSPORT_IN"]);
    expect(r.matches[0].confidence).toBe("high");
  });
});

describe("BANK_ACCOUNT", () => {
  it("finds digits near the word account", () => {
    expect(scan("account no 123456789").categories).toEqual(["BANK_ACCOUNT"]);
  });
  it("ignores the same digits with no account word", () => {
    expect(scan("order 123456789").categories).toEqual([]);
  });
});

describe("clean text", () => {
  it("finds nothing in a normal sentence", () => {
    expect(scan("Please summarise this meeting for me").categories).toEqual([]);
  });
});