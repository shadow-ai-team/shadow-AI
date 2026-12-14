// Tests for the service worker's pure functions (Jhanavi).
import { describe, expect, it } from "vitest";
import { findTool, isTrackable, looksLikeAiTool, toolStatus } from "../src/background/catalog";
import { isoNow, newNonce, signRequest } from "../src/background/crypto";

describe("catalog matching", () => {
  it("matches exact domains and subdomains", () => {
    expect(findTool("chatgpt.com")?.name).toBe("ChatGPT");
    expect(findTool("chat.mistral.ai")?.name).toBe("Le Chat");
    expect(findTool("www.perplexity.ai")?.name).toBe("Perplexity");
  });
  it("does not match look-alike domains", () => {
    expect(findTool("notchatgpt.com")).toBeUndefined();
    expect(findTool("chatgpt.com.evil.example")).toBeUndefined();
  });
  it("gives the status from the catalog", () => {
    expect(toolStatus("claude.ai")).toBe("approved");
    expect(toolStatus("poe.com")).toBe("unapproved");
    expect(toolStatus("random-site.example")).toBe("unknown");
  });
  it("lets the admin's approved list override the catalog", () => {
    expect(toolStatus("poe.com", ["poe.com"])).toBe("approved");
    expect(toolStatus("claude.ai", ["poe.com"])).toBe("unapproved");
  });
});

describe("unknown AI tool heuristic", () => {
  it("flags AI-looking domains", () => {
    expect(looksLikeAiTool("myaichat.example")).toBe(true);
    expect(looksLikeAiTool("superwriter.ai")).toBe(true);
    expect(looksLikeAiTool("freegpt-tools.example")).toBe(true);
  });
  it("flags AI-looking titles", () => {
    expect(looksLikeAiTool("tools.example", "Free GPT playground")).toBe(true);
    expect(looksLikeAiTool("tools.example", "AI assistant for your docs")).toBe(true);
  });
  it("ignores normal sites", () => {
    expect(looksLikeAiTool("thaifood.example", "Best Thai food in Bengaluru")).toBe(false);
    expect(looksLikeAiTool("botanical-garden.example", "Opening hours")).toBe(false);
    expect(looksLikeAiTool("news.example", "AI regulation news")).toBe(false);
  });
  it("skips browser pages and our own backend", () => {
    expect(isTrackable("chrome://extensions")).toBe(false);
    expect(isTrackable("http://localhost:8000/docs")).toBe(false);
    expect(isTrackable("https://chatgpt.com/")).toBe(true);
  });
});

describe("signing", () => {
  it("matches the Python backend's test vector exactly", async () => {
    const key = "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff";
    const sig = await signRequest(key, "2026-12-08T10:15:00Z", '{"type":"visit"}');
    // Same value is asserted in backend/tests/test_security.py
    expect(sig).toBe("6165254eeb82e789c2df7f0c6938cdaae65745ea8abb1fa1681dd520f442a5de");
  });
  it("makes 32-hex-character nonces that do not repeat", () => {
    const a = newNonce(), b = newNonce();
    expect(a).toMatch(/^[0-9a-f]{32}$/);
    expect(a).not.toBe(b);
  });
  it("formats time without milliseconds", () => {
    expect(isoNow(new Date("2026-12-08T10:15:00.123Z"))).toBe("2026-12-08T10:15:00Z");
  });
});

import { aiExtensions } from "../src/background/catalog";

describe("AI browser extension inventory (Day 6)", () => {
  const installed = [
    { id: "self", name: "Shadow AI Guard", description: "AI guard", enabled: true },
    { id: "a", name: "ChatGPT Sidebar", description: "", enabled: true },
    { id: "b", name: "Writer", description: "Write faster with AI", enabled: true },
    { id: "c", name: "uBlock Origin", description: "An efficient blocker", enabled: true },
    { id: "d", name: "Copilot Helper", description: "", enabled: false },
    { id: "e", name: "Gemini Theme", description: "", enabled: true, type: "theme" },
    { id: "f", name: "Thai Recipes", description: "Cook Thai food", enabled: true },
  ];
  it("keeps only enabled AI extensions, not ourselves, themes or look-alike words", () => {
    expect(aiExtensions(installed, "self")).toEqual([
      { id: "a", name: "ChatGPT Sidebar" },
      { id: "b", name: "Writer" },
    ]);
  });
  it("reports only id and name", () => {
    expect(Object.keys(aiExtensions(installed, "self")[0])).toEqual(["id", "name"]);
  });
});
