import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";

// FAKE values only
const has = (text: string, category: string) => scan(text).categories.includes(category);

describe("dev-set fixes (Day 9)", () => {
  it("GitHub token inside a git URL is a token, not an email", () => {
    const r = scan("git clone https://ghp_FAKEtoken000000000000000000000000000@github.com/org/repo");
    expect(r.categories).toContain("GITHUB_TOKEN");
    expect(r.categories).not.toContain("EMAIL");
  });

  it("Python code is source code", () => {
    const code = [
      "Refactor this:",
      "def price_quote(order, customer):",
      "    base = order.total",
      '    if customer.tier == "gold":',
      "        base = base * 0.9",
      "    return round(base, 2)",
    ].join("\n");
    expect(has(code, "SOURCE_CODE")).toBe(true);
  });

  it("'not confidential' is not a marker", () =>
    expect(scan("This is not confidential, just an FYI: lunch is at 1 pm.").categories).toEqual([]));
  it("'confidential?' as a joke question is not a marker", () =>
    expect(scan("Keep it confidential? Ha, it is only the Friday quiz answers.").categories).toEqual([]));
  it("a real marker is still found", () => expect(has("This memo is confidential.", "CONFIDENTIAL_MARKER")).toBe(true));

  it("AWS key split by a space", () => expect(has("The key is AKIATEST FAKE00000001", "AWS_KEY")).toBe(true));
  it("AWS key split by two spaces", () => expect(has("The key is AKIATEST  FAKE00000001", "AWS_KEY")).toBe(true));
  it("AWS key split by a tab", () => expect(has("The key is AKIATEST\tFAKE00000001", "AWS_KEY")).toBe(true));
  it("AWS key split by a new line", () => expect(has("The key is AKIATEST\nFAKE00000001", "AWS_KEY")).toBe(true));
  it("Google key split by a space", () =>
    expect(has("Maps key: AIzaFAKEkeyFor Testing_only-000000000000", "GOOGLE_API_KEY")).toBe(true));
  it("OpenAI key split by a space", () =>
    expect(has("OPENAI_API_KEY=sk-FAKEtest KEY1234567890abcd", "OPENAI_KEY")).toBe(true));
});

describe("dev-set fixes do not add false alarms", () => {
  it("a normal key followed by words is redacted WITHOUT the words", () => {
    const text = "key AKIATESTFAKE00000001 for the bucket";
    const m = scan(text).matches.find((x) => x.category === "AWS_KEY")!;
    expect(text.slice(m.start, m.end)).toBe("AKIATESTFAKE00000001");
  });
  it("'sk-' followed by ordinary words is not a key", () =>
    expect(has("Use the sk- prefix for keys and so on in general", "OPENAI_KEY")).toBe(false));
  it("a meeting agenda with colons is not code", () =>
    expect(has("Agenda:\nTeam update:\nQ&A:\nWrap up:", "SOURCE_CODE")).toBe(false));
  it("a sentence with one '=' is not code", () =>
    expect(has("Total = 5 items.\nPlease check.\nThanks", "SOURCE_CODE")).toBe(false));
});