import { describe, it, expect } from "vitest";
import { normalize } from "../src/detectors/normalize";

describe("normalize()", () => {
  it("removes zero-width characters and keeps positions", () => {
    const n = normalize("AB\u200BC");
    expect(n.text).toBe("ABC");
    expect(n.starts).toEqual([0, 1, 3]); // C was at position 3
  });

  it("joins digits split by space, dot or dash", () => {
    expect(normalize("1 2-3.4").text).toBe("1234");
  });

  it("does not join letters", () => {
    expect(normalize("a b").text).toBe("a b");
  });

  it("only joins single separators between digits", () => {
    const n = normalize("x 1 2");
    expect(n.text).toBe("x 12");
    expect(n.starts).toEqual([0, 1, 2, 4]);
  });

  it("turns full-width digits into normal digits (NFKC)", () => {
    expect(normalize("１２３").text).toBe("123");
  });

  it("maps Cyrillic look-alike letters to Latin", () => {
    expect(normalize("САТ").text).toBe("CAT"); // these are Cyrillic letters
  });
});