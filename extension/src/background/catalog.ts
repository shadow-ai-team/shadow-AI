// AI catalog lookups (contract C5). Pure functions, no chrome.* calls, so they are easy to test.
import catalogJson from "../../../data/ai_catalog.json";

export type CatalogEntry = {
  domain: string; name: string; vendor: string; category: string;
  hosting_country: string; status: "approved" | "unapproved";
  trains_on_data: string; retention: string; risk: number | null;
};
export type ToolStatus = "approved" | "unapproved" | "unknown";

const CATALOG = catalogJson as CatalogEntry[];
const BY_DOMAIN = new Map(CATALOG.map((e) => [e.domain.toLowerCase(), e]));

/** "chat.mistral.ai" -> tries "chat.mistral.ai", then "mistral.ai". */
export function findTool(hostname: string): CatalogEntry | undefined {
  const parts = hostname.toLowerCase().replace(/\.$/, "").split(".");
  for (let i = 0; i < parts.length - 1; i++) {
    const hit = BY_DOMAIN.get(parts.slice(i).join("."));
    if (hit) return hit;
  }
  return undefined;
}

/** The admin's approved list (options page, storage key "approved_tools") wins over the catalog. */
export function toolStatus(hostname: string, approvedOverride?: string[]): ToolStatus {
  const entry = findTool(hostname);
  if (approvedOverride && approvedOverride.length > 0) {
    const key = entry ? entry.domain : hostname.toLowerCase();
    if (approvedOverride.includes(key)) return "approved";
    return entry ? "unapproved" : "unknown";
  }
  return entry ? entry.status : "unknown";
}

// Words that suggest an unknown site is an AI tool.
const EXACT_LABELS = ["ai", "bot"];                                   // "foo.ai", "bot.example"
const CONTAINED = ["gpt", "llm", "chat", "copilot", "assistant"];     // "myaichat.example"
const STRONG_TITLE = ["gpt", "chatgpt", "llm"];
const AI_TITLE_PAIRS = ["chat", "chatbot", "assistant", "copilot", "agent"];

/** Unknown-tool heuristic, stage 1: AI words in the domain or the page title.
 *  It only flags "needs review" for a human; it never blocks anything. */
export function looksLikeAiTool(hostname: string, title = ""): boolean {
  const labels = hostname.toLowerCase().split(/[.\-]/);
  const domainHit = labels.some((l) => EXACT_LABELS.includes(l) || CONTAINED.some((w) => l.includes(w)));
  const words = title.toLowerCase().split(/[^a-z0-9]+/);
  const titleHit = STRONG_TITLE.some((w) => words.includes(w)) ||
    (words.includes("ai") && AI_TITLE_PAIRS.some((w) => words.includes(w)));
  return domainHit || titleHit;
}

/** Pages we never treat as websites (browser pages, our own backend). */
export function isTrackable(url: string | undefined): url is string {
  if (!url) return false;
  try {
    const u = new URL(url);
    return (u.protocol === "https:" || u.protocol === "http:") && u.hostname !== "localhost";
  } catch {
    return false;
  }
}

// ---------- Day 6: AI browser extensions ----------
// Words that suggest an installed extension is an AI tool (name or description).
const AI_EXTENSION_WORDS = ["ai", "gpt", "chatgpt", "llm", "copilot", "claude", "gemini",
  "openai", "assistant", "chatbot", "genai"];

export type InstalledExtension = {
  id: string; name: string; description?: string; enabled: boolean; type?: string;
};

/** Keeps enabled extensions (not apps or themes) whose name or description mentions AI.
 *  Our own extension is skipped. Only id and name are reported, nothing else. */
export function aiExtensions(all: InstalledExtension[], selfId: string): { id: string; name: string }[] {
  return all
    .filter((e) => e.enabled && (e.type ?? "extension") === "extension" && e.id !== selfId)
    .filter((e) => {
      const words = `${e.name} ${e.description ?? ""}`.toLowerCase().split(/[^a-z0-9]+/);
      return AI_EXTENSION_WORDS.some((w) => words.includes(w));
    })
    .map((e) => ({ id: e.id, name: e.name }))
    .sort((a, b) => a.name.localeCompare(b.name));
}
