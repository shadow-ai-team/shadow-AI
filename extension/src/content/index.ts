import sites from "../../config/sites.json";
import { scan } from "../detectors/index";
import { decide, redactsCategory, type ToolStatus } from "../policy/index";
import { loadPolicy } from "../policy/storage";
import { showModal } from "./modal";
import { redactText } from "./redact";

type SiteConfig = { input: string; sendButton: string };
type IncidentAction = "allowed" | "warned" | "redacted" | "blocked" | "overridden";

const config = (sites as Record<string, SiteConfig>)[location.hostname];
// Day 6: read the policy from chrome.storage first, falling back to this file

if (!config) {
  console.log("[Shadow AI] No selectors for", location.hostname);
} else {
  console.log("[Shadow AI] loaded on", location.hostname);
  start(config);
}

// ---------- Talking to the service worker (Jhanavi's part) ----------

// Contract C6: ask whether this AI tool is approved.
// Until Jhanavi's code answers, this falls back to "unknown".
async function getToolStatus(domain: string): Promise<ToolStatus> {
  try {
    const timeout = new Promise((resolve) => setTimeout(() => resolve(undefined), 1000));
    const reply = (await Promise.race([
      chrome.runtime.sendMessage({ kind: "tool_status", domain }),
      timeout,
    ])) as { status?: ToolStatus } | undefined;
    if (reply?.status === "approved" || reply?.status === "unapproved" || reply?.status === "unknown") {
      return reply.status;
    }
  } catch {
    // Nobody is listening yet - expected until Jhanavi's service worker is ready
  }
  console.log("[Shadow AI] No tool status from service worker, using 'unknown'");
  return "unknown";
}

// Contract C6: tell the service worker what happened.
// Category names and the score only - NEVER the text or the values.
function reportIncident(categories: string[], score: number, action: IncidentAction) {
  const message = {
    kind: "incident",
    ai_tool: location.hostname,
    categories,
    sensitivity_score: score,
    action,
    reason_code: null, // only used for "overridden" (Day 7)
  };
  console.log("[Shadow AI] Incident message:", message);
  chrome.runtime.sendMessage(message).catch(() => {
    console.log("[Shadow AI] Service worker not listening yet, incident only logged");
  });
}

// ---------- Everything that runs on the page ----------

function start(cfg: SiteConfig) {
  let bypass = false; // let our own send click through
  let busy = false;   // a send is already being handled

  function findInput(): HTMLElement | null {
    return document.querySelector<HTMLElement>(cfg.input);
  }

  function findSendButton(): HTMLElement | null {
    return document.querySelector<HTMLElement>(cfg.sendButton);
  }

  function readText(el: HTMLElement): string {
    if (el instanceof HTMLTextAreaElement) return el.value;
    return el.innerText;
  }

  // Put new text into the prompt box in a way the site notices
  function setInputText(el: HTMLElement, value: string) {
    el.focus();
    if (el instanceof HTMLTextAreaElement) {
      // Sites built with React ignore a plain ".value = ...", so use the real setter
      const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
      setter.call(el, value);
      el.dispatchEvent(new Event("input", { bubbles: true }));
    } else {
      // contenteditable (Gemini, Claude, often ChatGPT): select everything, then type over it
      const range = document.createRange();
      range.selectNodeContents(el);
      const selection = window.getSelection()!;
      selection.removeAllRanges();
      selection.addRange(range);
      document.execCommand("insertText", false, value);
    }
  }

  function resumeSend() {
    const button = findSendButton();
    if (!button) {
      console.warn("[Shadow AI] Send button not found - check sendButton in sites.json");
      return;
    }
    bypass = true;
    button.click();
    bypass = false;
  }

  const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

  async function handleSend(input: HTMLElement, text: string) {
    busy = true;
    try {
      // 1. Scan
      const result = scan(text);
      console.log("[Shadow AI] Scan:", result.categories, "score", result.score, `(${result.ms.toFixed(1)} ms)`);

      // Clean prompt: send it, report nothing
      if (result.categories.length === 0) {
        resumeSend();
        return;
      }

      // 2. Decide
      const toolStatus = await getToolStatus(location.hostname);
      const policy = await loadPolicy(); // latest saved rules, every send
      const action = decide(result, toolStatus, policy);
      console.log("[Shadow AI] Tool status:", toolStatus, "Action:", action);

      if (action === "allow") {
        resumeSend();
        reportIncident(result.categories, result.score, "allowed");
        return;
      }

      // 3. Ask the user
      const choice = await showModal(result, action, text);

      // 4a. Send as written (only offered for "warn")
      if (choice === "send") {
        resumeSend();
        reportIncident(result.categories, result.score, "warned");
        return;
      }

      // 4b. Redact and send
      if (choice === "redact") {
        const redacted = redactText(text, result.matches, (c) => redactsCategory(c, toolStatus, policy));
        setInputText(input, redacted.text);
        await wait(150); // give the site's editor a moment to notice the new text

        // Safety check: never send if the sensitive data is somehow still there
        const now = readText(findInput() ?? input);
        const leftover = scan(now).categories.filter((c) => redactsCategory(c, toolStatus, policy));
        if (leftover.length > 0) {
          console.warn("[Shadow AI] Redaction did not apply, NOT sending. Still found:", leftover);
          reportIncident(result.categories, result.score, "blocked");
          return;
        }

        resumeSend();
        reportIncident(result.categories, result.score, "redacted");
        return;
      }

      // 4c. Edit or Cancel: nothing is sent
      if (choice === "edit") input.focus();
      reportIncident(result.categories, result.score, action === "warn" ? "warned" : "blocked");
    } catch (err) {
      // Something went wrong: log it clearly and do NOT send (fail safe)
      console.error("[Shadow AI] Error while checking the prompt, NOT sending:", err);
    } finally {
      busy = false;
    }
  }

  // ---------- Catch Enter ----------
  window.addEventListener(
    "keydown",
    (e) => {
      if (bypass) return;
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;

      const target = e.target as HTMLElement | null;
      const input = target?.closest<HTMLElement>(cfg.input);
      if (!input) return;

      const text = readText(input);
      if (text.trim() === "") return;

      e.preventDefault();
      e.stopImmediatePropagation();
      if (!busy) void handleSend(input, text);
    },
    true
  );

  // ---------- Catch the send-button click ----------
  window.addEventListener(
    "click",
    (e) => {
      if (bypass) return;

      const target = e.target as HTMLElement | null;
      if (!target?.closest(cfg.sendButton)) return;

      const input = findInput();
      if (!input) return;
      const text = readText(input);
      if (text.trim() === "") return;

      e.preventDefault();
      e.stopImmediatePropagation();
      if (!busy) void handleSend(input, text);
    },
    true
  );

  // ---------- Paste: early heads-up in the console ----------
  window.addEventListener(
    "paste",
    (e) => {
      const text = e.clipboardData?.getData("text/plain") ?? "";
      if (!text) return;
      const r = scan(text);
      if (r.categories.length > 0) console.log("[Shadow AI] Pasted text contains:", r.categories);
    },
    true
  );

  // ---------- Watch for the prompt box being swapped ----------
  let hadInput = !!findInput();
  console.log("[Shadow AI] Prompt box found:", hadInput);
  new MutationObserver(() => {
    const hasInput = !!findInput();
    if (hasInput !== hadInput) {
      hadInput = hasInput;
      console.log("[Shadow AI] Prompt box found:", hasInput);
    }
  }).observe(document.body, { childList: true, subtree: true });
}