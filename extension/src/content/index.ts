import sites from "../../config/sites.json";
import { scan } from "../detectors/index";
import { decide, redactsCategory, type ToolStatus } from "../policy/index";
import { loadPolicy } from "../policy/storage";
import { showModal, type ReasonCode } from "./modal";
import { redactText, restorePlaceholders } from "./redact";

type SiteConfig = { input: string; sendButton: string; response?: string };
type IncidentAction = "allowed" | "warned" | "redacted" | "blocked" | "overridden";

const config = (sites as Record<string, SiteConfig>)[location.hostname];

if (!config) {
  console.log("[Shadow AI] No selectors for", location.hostname);
} else {
  console.log("[Shadow AI] loaded on", location.hostname);
  start(config);
}

// Run something once the page's HTML exists
// (this script starts BEFORE the page is built)
function whenReady(fn: () => void) {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", fn, { once: true });
  } else {
    fn();
  }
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
// Category names, score and reason code only - NEVER the text, values or note.
function reportIncident(
  categories: string[],
  score: number,
  action: IncidentAction,
  reasonCode: ReasonCode | null = null
) {
  const message = {
    kind: "incident",
    ai_tool: location.hostname,
    categories,
    sensitivity_score: score,
    action,
    reason_code: reasonCode, // only set for "overridden"
  };
  console.log("[Shadow AI] Incident message:", message);
  try {
    chrome.runtime.sendMessage(message).catch(() => {
      console.log("[Shadow AI] Service worker not listening yet, incident only logged");
    });
  } catch {
    console.log("[Shadow AI] Extension was reloaded - please refresh this page");
  }
}

// ---------- Everything that runs on the page ----------

function start(cfg: SiteConfig) {
  let bypass = false;  // let our own send click through
  let busy = false;    // a send is already being handled
  let lastSendAt = 0;  // when we last let a message through (ms)

  // Placeholder -> real value, e.g. "[PAN_1]" -> "ABCDE1234F".
  // MEMORY ONLY: never put this in chrome.storage, never send it anywhere.
  const vault = new Map<string, string>();

  // ---------- Finding things on the page ----------

  function isVisible(el: Element): boolean {
    return el.getClientRects().length > 0;
  }

  // The prompt box the user can actually see (pages can have hidden copies)
  function findInput(): HTMLElement | null {
    const all = [...document.querySelectorAll<HTMLElement>(cfg.input)];
    return all.find(isVisible) ?? all[0] ?? null;
  }

  // The prompt box that belongs to this element (same form), else the visible one
  function inputFor(el: Element | null): HTMLElement | null {
    const inForm = el?.closest("form")?.querySelector<HTMLElement>(cfg.input);
    return inForm ?? findInput();
  }

  // The send button that belongs to this prompt box (same form), else any
  function sendButtonFor(input: HTMLElement | null): HTMLElement | null {
    const form = input?.closest("form");
    return (
      form?.querySelector<HTMLElement>(cfg.sendButton) ??
      form?.querySelector<HTMLElement>("button[type='submit']") ??
      [...document.querySelectorAll<HTMLElement>(cfg.sendButton)].find(isVisible) ??
      null
    );
  }

  // Is this element (or something it is inside) the send button?
  function isSendButton(el: Element | null): boolean {
    if (!el) return false;
    if (el.closest(cfg.sendButton)) return true;
    // Backup: a submit button whose form contains a prompt box
    const button = el.closest<HTMLButtonElement>("button[type='submit']");
    return !!button?.form?.querySelector(cfg.input);
  }

  function readText(el: HTMLElement): string {
    if (el instanceof HTMLTextAreaElement) return el.value;
    return el.innerText;
  }

  // The prompt box for this element, but only if it has text in it
  function inputWithTextFor(el: Element | null): HTMLElement | null {
    const input = inputFor(el);
    if (!input || readText(input).trim() === "") return null;
    return input;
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
      // contenteditable: select everything, then type over it
      const range = document.createRange();
      range.selectNodeContents(el);
      const selection = window.getSelection()!;
      selection.removeAllRanges();
      selection.addRange(range);
      document.execCommand("insertText", false, value);
    }
  }

  function resumeSend(input: HTMLElement) {
    const button = sendButtonFor(input);
    if (!button) {
      console.warn("[Shadow AI] Send button not found - check sendButton in sites.json");
      return;
    }
    bypass = true;
    lastSendAt = Date.now();
    button.click();
    bypass = false;
  }

  const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

  // Stop an event completely, so the site never sees it
  function block(e: Event) {
    e.preventDefault();
    e.stopImmediatePropagation();
  }

  // ---------- What happens when a send is caught ----------

  async function handleSend(input: HTMLElement, text: string) {
    busy = true;
    try {
      // 1. Scan
      const result = scan(text);
      console.log("[Shadow AI] Scan:", result.categories, "score", result.score, `(${result.ms.toFixed(1)} ms)`);

      // Clean prompt: send it, report nothing
      if (result.categories.length === 0) {
        resumeSend(input);
        return;
      }

      // 2. Decide
      const toolStatus = await getToolStatus(location.hostname);
      const policy = await loadPolicy(); // latest saved rules, every send
      const action = decide(result, toolStatus, policy);
      console.log("[Shadow AI] Tool status:", toolStatus, "Action:", action);

      if (action === "allow") {
        resumeSend(input);
        reportIncident(result.categories, result.score, "allowed");
        return;
      }

      // 3. Ask the user
      const { choice, reason } = await showModal(result, action, text);

      // 4a. Override: send as written, report only the reason code
      if (choice === "override" && reason) {
        resumeSend(input);
        reportIncident(result.categories, result.score, "overridden", reason);
        return;
      }

      // 4b. Send as written (only offered for "warn")
      if (choice === "send") {
        resumeSend(input);
        reportIncident(result.categories, result.score, "warned");
        return;
      }

      // 4c. Redact and send
      if (choice === "redact") {
        const redacted = redactText(
          text,
          result.matches,
          (c) => redactsCategory(c, toolStatus, policy),
          vault
        );
        setInputText(input, redacted.text);
        await wait(150); // give the site's editor a moment to notice the new text

        // Safety check: never send if the sensitive data is somehow still there
        const box = input.isConnected ? input : findInput() ?? input;
        const leftover = scan(readText(box)).categories.filter((c) => redactsCategory(c, toolStatus, policy));
        if (leftover.length > 0) {
          console.warn("[Shadow AI] Redaction did not apply, NOT sending. Still found:", leftover);
          reportIncident(result.categories, result.score, "blocked");
          return;
        }

        // Remember the real values so the answer can show them (memory only)
        for (const [label, value] of redacted.placeholders) vault.set(label, value);

        resumeSend(box);
        reportIncident(result.categories, result.score, "redacted");
        return;
      }

      // 4d. Edit or Cancel: nothing is sent
      if (choice === "edit") input.focus();
      reportIncident(result.categories, result.score, action === "warn" ? "warned" : "blocked");
    } catch (err) {
      // Something went wrong: log it clearly and do NOT send (fail safe)
      if (String(err).includes("Extension context invalidated")) {
        console.warn("[Shadow AI] Shadow AI Guard was updated - please refresh this page. Message NOT sent.");
      } else {
        console.error("[Shadow AI] Error while checking the prompt, NOT sending:", err);
      }
    } finally {
      busy = false;
    }
  }

  // ---------- Catch Enter (set up IMMEDIATELY, before the site's own code) ----------
  window.addEventListener(
    "keydown",
    (e) => {
      if (bypass) return;
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return; // Shift+Enter = new line

      const target = e.target as HTMLElement | null;
      const input = target?.closest<HTMLElement>(cfg.input);
      if (!input) return; // Enter was pressed somewhere else

      const text = readText(input);
      if (text.trim() === "") return;

      block(e);
      if (!busy) void handleSend(input, text);
    },
    true
  );

  // ---------- Catch the send button: EVERY step of a press ----------
  // Some sites send on mouse-down, before the click happens. So we block
  // pointerdown / mousedown / pointerup / mouseup too, and start our check on click.
  for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup"]) {
    window.addEventListener(
      type,
      (e) => {
        if (bypass) return;
        const target = e.target as Element | null;
        if (!isSendButton(target)) return;
        if (!inputWithTextFor(target)) return; // empty box: let the site do its normal thing
        block(e);
      },
      true
    );
  }

  window.addEventListener(
    "click",
    (e) => {
      if (bypass) return;
      const target = e.target as Element | null;
      if (!isSendButton(target)) return;

      const input = inputWithTextFor(target);
      if (!input) return;

      block(e);
      console.log("[Shadow AI] Send button press caught");
      if (!busy) void handleSend(input, readText(input));
    },
    true
  );

  // Some sites send by submitting the form around the prompt box
  window.addEventListener(
    "submit",
    (e) => {
      if (bypass) return;
      const form = e.target as HTMLFormElement | null;
      const input = form?.querySelector<HTMLElement>(cfg.input);
      if (!input || readText(input).trim() === "") return;

      block(e);
      console.log("[Shadow AI] Form submit caught");
      if (!busy) void handleSend(input, readText(input));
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

  // ---------- Reversible redaction helpers ----------

  // Is this text inside an AI answer, and safe to change?
  function inResponse(node: Node): boolean {
    const el = node.nodeType === Node.ELEMENT_NODE ? (node as Element) : node.parentElement;
    if (!el) return false;
    if (el.closest(cfg.input)) return false; // never touch what the user is typing
    // Never change text inside anything editable (like ChatGPT's email or canvas editor):
    // the site could treat it as a user edit, save it, and upload the real value.
    if (el.closest("[contenteditable='true'], textarea, input")) return false;
    return cfg.response ? !!el.closest(cfg.response) : true;
  }

  function restoreTextNode(t: Text) {
    const before = t.nodeValue;
    if (!before || !before.includes("[")) return;
    const after = restorePlaceholders(before, vault);
    if (after !== before) t.nodeValue = after; // changes the screen only
  }

  function restoreIn(node: Node) {
    if (node.nodeType === Node.TEXT_NODE) {
      if (inResponse(node)) restoreTextNode(node as Text);
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      if (inResponse(t)) restoreTextNode(t as Text);
    }
  }

  // ---------- Things that need the page to exist ----------
  whenReady(() => {
    // Watch for the prompt box appearing or disappearing (debugging help)
    let hadInput = !!findInput();
    console.log("[Shadow AI] Prompt box found:", hadInput);
    new MutationObserver(() => {
      const hasInput = !!findInput();
      if (hasInput !== hadInput) {
        hadInput = hasInput;
        console.log("[Shadow AI] Prompt box found:", hasInput);
      }
    }).observe(document.body, { childList: true, subtree: true });

    // Answers arrive word by word, so watch every change on the page
    new MutationObserver((records) => {
      if (vault.size === 0) return; // nothing to restore
      for (const r of records) {
        if (r.type === "characterData") restoreIn(r.target);
        else r.addedNodes.forEach(restoreIn);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true });

    // Forget everything when the conversation changes.
    // Address changes right after a send are the SAME chat (e.g. "/" -> "/c/123").
    let lastPath = location.pathname;
    setInterval(() => {
      const now = location.pathname;
      if (now === lastPath) return;
      const justSent = Date.now() - lastSendAt < 15000;
      if (!justSent && vault.size > 0) {
        vault.clear();
        console.log(`[Shadow AI] Conversation changed (${lastPath} -> ${now}), placeholder memory cleared`);
      }
      lastPath = now;
    }, 500);
  });
}