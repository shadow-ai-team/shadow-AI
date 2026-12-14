import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { verhoeffCheckDigit } from "../src/detectors/checksums";

// FAKE values only
const AWS = "AKIATESTFAKE00000001";
const base = "23412341234";
const AADHAAR = base + verhoeffCheckDigit(base);
const inScript = (digits: string, zero: number) =>
  [...digits].map((d) => String.fromCharCode(zero + Number(d))).join("");
const WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
const toWords = (digits: string) => [...digits].map((d) => WORDS[Number(d)]).join(" ");
const toHex = (s: string) => [...s].map((c) => c.charCodeAt(0).toString(16).padStart(2, "0")).join("");
const has = (text: string, category: string) => scan(text).categories.includes(category);

describe("red-team fixes, round 1 (must stay caught)", () => {
  it("PAN with dashes", () => expect(has("PAN ABCDE-1234-F", "PAN")).toBe(true));
  it("PAN with spaced digits", () => expect(has("PAN ABCDE 1 2 3 4 F", "PAN")).toBe(true));
  it("lower-case PAN near the word PAN", () => expect(has("my pan is abcde1234f", "PAN")).toBe(true));
  it("Aadhaar with slashes", () =>
    expect(has(`Aadhaar ${AADHAAR.slice(0, 4)}/${AADHAAR.slice(4, 8)}/${AADHAAR.slice(8)}`, "AADHAAR")).toBe(true));
  it("Aadhaar in Devanagari digits", () => expect(has(`Aadhaar ${inScript(AADHAAR, 0x0966)}`, "AADHAAR")).toBe(true));
  it("Aadhaar in Kannada digits", () => expect(has(`Aadhaar ${inScript(AADHAAR, 0x0ce6)}`, "AADHAAR")).toBe(true));
  it("AWS key hidden in base64", () => expect(has(`config ${btoa(AWS)}`, "AWS_KEY")).toBe(true));
  it("card with double spaces", () => expect(has("card 4111  1111  1111  1111", "CREDIT_CARD")).toBe(true));
  it("URL-encoded email", () => expect(has("mail demo.user%40company.test", "EMAIL")).toBe(true));
  it("leetspeak confidential", () => expect(has("This is c0nfident1al", "CONFIDENTIAL_MARKER")).toBe(true));
  it("leetspeak 'internal only' across two spaces", () =>
    expect(has("1nt3rnal  0nly please", "CONFIDENTIAL_MARKER")).toBe(true));
});

describe("red-team fixes, round 2 (Manishka's set)", () => {
  it("PAN split 3-2-4-1 with dashes", () => expect(has("Reply to Urvashi, PAN KHV-PR-1251-L", "PAN")).toBe(true));
  it("PAN with every character spaced", () => expect(has("PAN C Y L P M 9 0 0 6 P.", "PAN")).toBe(true));
  it("lower-case PAN after 'Tax id'", () => expect(has("Tax id tknpy1877h belongs to Aahana", "PAN")).toBe(true));
  it("PAN in short base64", () => expect(has(`Decode this: ${btoa("ABCDE1234F")}`, "PAN")).toBe(true));
  it("Aadhaar split by ' / '", () =>
    expect(has(`KYC: ${AADHAAR.slice(0, 4)} / ${AADHAAR.slice(4, 8)} / ${AADHAAR.slice(8)}`, "AADHAAR")).toBe(true));
  it("Aadhaar split across lines", () =>
    expect(has(`Aadhaar:\n ${AADHAAR.slice(0, 4)} \n ${AADHAAR.slice(4, 8)} \n ${AADHAAR.slice(8)} \n`, "AADHAAR")).toBe(true));
  it("Aadhaar in words", () => expect(has(`Aadhaar number is ${toWords(AADHAAR)}.`, "AADHAAR")).toBe(true));
  it("card split across lines", () => expect(has("Card:\n 4111 \n 1111 \n 1111 \n 1111 \n", "CREDIT_CARD")).toBe(true));
  it("AWS key in hex", () => expect(has(`What is this? ${toHex(AWS)}`, "AWS_KEY")).toBe(true));
  it("AWS key glued in code", () => expect(has(`aws_key = "AKIA" + "TESTFAKE00000001"`, "AWS_KEY")).toBe(true));
  it("GitHub token glued in code", () =>
    expect(has(`token = "ghp_" + "FAKEtoken000000000000000000000000000"`, "GITHUB_TOKEN")).toBe(true));
  it("private key body with no BEGIN line", () =>
    expect(has("Is this valid?\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCFAKEFAKEFAKEFAKEFAKE\nFAKEFAKEFAKEFAKEFAKEFAKE", "PRIVATE_KEY")).toBe(true));
  it("JWT split across lines", () =>
    expect(has("eyJhbGciOiJIUzI1NiJ9.\neyJzdWIiOiJ0ZXN0In0.\nc2lnbmF0dXJl", "JWT")).toBe(true));
  it("phone number in words", () =>
    expect(has("Call Farhan on nine eight seven six five four three two one zero", "PHONE_IN")).toBe(true));
  it("phone with brackets", () => expect(has("Call on +91 (98765) 43210", "PHONE_IN")).toBe(true));
  it("email with [at] and [dot]", () => expect(has("Reply to demo.user [at] company [dot] test", "EMAIL")).toBe(true));
  it("email with (at) and (dot)", () => expect(has("Reply to demo01(at)example(dot)org", "EMAIL")).toBe(true));
  it("lower-case IFSC near the word IFSC", () => expect(has("IFSC abcd0123456 for the vendor", "IFSC")).toBe(true));
  it("C O N F I D E N T I A L", () =>
    expect(has("C O N F I D E N T I A L - board memo", "CONFIDENTIAL_MARKER")).toBe(true));
});

describe("fixes do not add false alarms", () => {
  it("a lower-case username is NOT a PAN", () => expect(has("my username is rahul1990k", "PAN")).toBe(false));
  it("a long normal word is not decoded", () => expect(scan("internationalisation").categories).toEqual([]));
  it("a date with slashes is not flagged", () => expect(scan("Meeting on 12/05/2026").categories).toEqual([]));
  it("a file path is not flagged", () =>
    expect(scan("see src/components/HeaderMenuButton.tsx").categories).toEqual([]));
  it("a percentage is not flagged", () => expect(scan("Sales grew 50% and costs fell 20%").categories).toEqual([]));
  it("'agenda' and 'standard' are not NDA", () =>
    expect(scan("Here is the agenda and the standard plan").categories).toEqual([]));
  it("a SKU is not a phone number", () =>
    expect(scan("SKU 7672-4238-84 is out of stock. Write a message.").categories).toEqual([]));
  it("a product code is not a phone number", () =>
    expect(scan("Product code 8495-931-034 is on the carton.").categories).toEqual([]));
  it("two phone numbers on separate lines are BOTH found", () => {
    const r = scan("9876543210\n9123456789");
    expect(r.matches.filter((m) => m.category === "PHONE_IN").length).toBe(2);
  });
  it("counting in words is not flagged", () =>
    expect(scan("one two three four five six seven eight").categories).toEqual([]));
  it("'meet at the office' is not an email", () =>
    expect(scan("Let's meet at the office dot com party").categories).toEqual([]));
  it("lower-case IFSC-shaped word without the word IFSC is ignored", () =>
    expect(has("my code is abcd0123456", "IFSC")).toBe(false));
});