import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";
import { decide, redactsCategory, type Policy } from "../src/policy/index";
import policyFile from "../config/policy.json";

const policy = policyFile as unknown as Policy;
const AWS = "AKIATESTFAKE00000001"; // fake

describe("decide()", () => {
  it("allows clean text", () => {
    expect(decide(scan("hello"), "approved", policy)).toBe("allow");
  });
  it("redacts a PAN", () => {
    expect(decide(scan("PAN ABCDE1234F"), "approved", policy)).toBe("redact");
  });
  it("warns for an email", () => {
    expect(decide(scan("demo.user@company.test"), "approved", policy)).toBe("warn");
  });
  it("picks the most severe: PAN + email = redact", () => {
    expect(decide(scan("ABCDE1234F demo.user@company.test"), "approved", policy)).toBe("redact");
  });
  it("blocks an AWS key", () => {
    expect(decide(scan(`key ${AWS}`), "approved", policy)).toBe("block");
  });
  it("blocks anything sensitive on an unapproved tool", () => {
    expect(decide(scan("demo.user@company.test"), "unapproved", policy)).toBe("block");
  });
  it("does not add the extra block for an unknown tool", () => {
    expect(decide(scan("demo.user@company.test"), "unknown", policy)).toBe("warn");
  });
});

describe("redactsCategory()", () => {
  it("redacts PAN and AWS_KEY but not EMAIL on an approved tool", () => {
    expect(redactsCategory("PAN", "approved", policy)).toBe(true);
    expect(redactsCategory("AWS_KEY", "approved", policy)).toBe(true);
    expect(redactsCategory("EMAIL", "approved", policy)).toBe(false);
  });
  it("redacts everything on an unapproved tool", () => {
    expect(redactsCategory("EMAIL", "unapproved", policy)).toBe(true);
  });
});