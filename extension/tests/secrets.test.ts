import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { shannonEntropy } from "../src/detectors/secrets";

// FAKE values in the right shape - never use real keys
const FAKE = {
  AWS: "AKIATESTFAKE00000001",
  GOOGLE: "AIzaFAKEkeyForTesting_only-000000000000",
  OPENAI: "sk-FAKEtestKEY1234567890abcd",
  GITHUB: "ghp_FAKEtoken000000000000000000000000000",
  JWT: "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.c2lnbmF0dXJl",
  PRIVATE: "-----BEGIN RSA PRIVATE KEY-----\nFAKEFAKEFAKE\n-----END RSA PRIVATE KEY-----",
  RANDOM: "Xk9QzT2mVb7RwLp4Nc8Hy",
};

describe("known key formats", () => {
  it("AWS", () => expect(scan(`key ${FAKE.AWS}`).categories).toEqual(["AWS_KEY"]));
  it("Google", () => expect(scan(`key ${FAKE.GOOGLE}`).categories).toEqual(["GOOGLE_API_KEY"]));
  it("OpenAI", () => expect(scan(`key ${FAKE.OPENAI}`).categories).toEqual(["OPENAI_KEY"]));
  it("GitHub", () => expect(scan(`token ${FAKE.GITHUB}`).categories).toEqual(["GITHUB_TOKEN"]));
  it("JWT", () => expect(scan(`auth ${FAKE.JWT}`).categories).toEqual(["JWT"]));
  it("private key block", () => expect(scan(FAKE.PRIVATE).categories).toEqual(["PRIVATE_KEY"]));
  it("AKIA that is too short is ignored", () => expect(scan("AKIA1234").categories).toEqual([]));
});

describe("entropy", () => {
  it("random-looking string is flagged", () => {
    expect(scan(`secret ${FAKE.RANDOM}`).categories).toEqual(["HIGH_ENTROPY_SECRET"]);
  });
  it("a long normal word is not flagged", () => {
    expect(scan("internationalisation").categories).toEqual([]);
  });
  it("entropy of one repeated letter is 0", () => {
    expect(shannonEntropy("aaaa")).toBe(0);
  });
});

describe("source code and confidential words", () => {
  it("finds 3 lines of code", () => {
    const code = "function add(a, b) {\n  return a + b;\n}";
    expect(scan(code).categories).toEqual(["SOURCE_CODE"]);
  });
  it("does not flag one line with a semicolon", () => {
    expect(scan("I came; I saw.").categories).toEqual([]);
  });
  it("keeps SOURCE_CODE when a key is inside the code", () => {
    const code = `const k = "${FAKE.AWS}";\nfunction f() {\n  return k;\n}`;
    expect(scan(code).categories).toEqual(["AWS_KEY", "SOURCE_CODE"]);
  });
  it("finds confidential words", () => {
    expect(scan("This is CONFIDENTIAL, internal only").categories).toEqual(["CONFIDENTIAL_MARKER"]);
  });
  it("does not flag 'agenda' as NDA", () => {
    expect(scan("Here is the agenda").categories).toEqual([]);
  });
});

describe("score", () => {
  it("is 0 for clean text", () => {
    expect(scan("hello there").score).toBe(0);
  });
  it("PAN + AWS key = 0.97", () => {
    expect(scan(`PAN ABCDE1234F key ${FAKE.AWS}`).score).toBe(0.97);
  });
});

describe("speed", () => {
  it("scans 5,000 characters in under 100 ms", () => {
    const chunk = `Customer note: PAN ABCDE1234F, phone 9876543210, key ${FAKE.AWS}. `;
    const text = chunk.repeat(Math.ceil(5000 / chunk.length)).slice(0, 5000);
    scan(text); // warm-up run
    const r = scan(text);
    console.log(`5,000 chars scanned in ${r.ms.toFixed(1)} ms`);
    expect(r.ms).toBeLessThan(100);
  });
});