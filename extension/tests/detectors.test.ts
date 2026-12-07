import { describe, it, expect } from "vitest";
import { scan } from "../src/detectors/index";

describe("scan()", () => {
  it("returns the C3 shape", () => {
    const r = scan("hello world");
    expect(r.categories).toEqual([]);
    expect(r.matches).toEqual([]);
    expect(r.score).toBe(0);
    expect(typeof r.ms).toBe("number");
  });
});