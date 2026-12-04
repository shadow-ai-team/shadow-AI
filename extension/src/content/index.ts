import sites from "../../config/sites.json";

// ---------- 1. Load this site's selectors ----------
type SiteConfig = { input: string; sendButton: string };
const config = (sites as Record<string, SiteConfig>)[location.hostname];

if (!config) {
  console.log("[Shadow AI] No selectors for", location.hostname);
} else {
  console.log("[Shadow AI] loaded on", location.hostname);
  start(config);
}

function start(cfg: SiteConfig) {
  // "bypass" = let the next send through without stopping it
  let bypass = false;
  // "busy" = we are already handling a send, ignore extra presses
  let busy = false;

  // ---------- 2. Helpers ----------
  function findInput(): HTMLElement | null {
    return document.querySelector<HTMLElement>(cfg.input);
  }

  function findSendButton(): HTMLElement | null {
    return document.querySelector<HTMLElement>(cfg.sendButton);
  }

  // A textarea keeps its text in .value; a contenteditable div uses .innerText
  function readText(el: HTMLElement): string {
    if (el instanceof HTMLTextAreaElement) return el.value;
    return el.innerText;
  }

  // ---------- 3. What happens when a send is caught ----------
  async function handleSend(trigger: "enter" | "click", text: string) {
    busy = true;
    console.log(`[Shadow AI] Caught send (${trigger}). Text:`, JSON.stringify(text));

    // Day 2 only: wait 1 second to prove we control the send.
    // On Day 3-5 this becomes: scan -> decide -> show modal.
    await new Promise((resolve) => setTimeout(resolve, 1000));

    resumeSend();
    busy = false;
  }

  // ---------- 4. Let the send go through ----------
  function resumeSend() {
    const button = findSendButton();
    if (!button) {
      console.warn("[Shadow AI] Send button not found - check sendButton in sites.json");
      return;
    }
    bypass = true;     // our own listener will ignore this click
    button.click();    // runs our listener immediately, then the site's
    bypass = false;
    console.log("[Shadow AI] Send resumed.");
  }

  // ---------- 5. Catch the Enter key ----------
  // "true" at the end = CAPTURE phase: we see the key before the site does.
  window.addEventListener(
    "keydown",
    (e) => {
      if (bypass) return;
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return; // Shift+Enter = new line

      const target = e.target as HTMLElement | null;
      const input = target?.closest<HTMLElement>(cfg.input);
      if (!input) return; // Enter was pressed somewhere else on the page

      const text = readText(input);
      if (text.trim() === "") return; // empty box: nothing to check

      e.preventDefault();             // stop the browser's default action
      e.stopImmediatePropagation();   // stop the site's own listeners
      if (!busy) void handleSend("enter", text);
    },
    true
  );

  // ---------- 6. Catch the send-button click ----------
  window.addEventListener(
    "click",
    (e) => {
      if (bypass) return;

      const target = e.target as HTMLElement | null;
      // closest() also works when you click the icon INSIDE the button
      if (!target?.closest(cfg.sendButton)) return;

      const input = findInput();
      if (!input) return;
      const text = readText(input);
      if (text.trim() === "") return;

      e.preventDefault();
      e.stopImmediatePropagation();
      if (!busy) void handleSend("click", text);
    },
    true
  );

  // ---------- 7. Paste fallback ----------
  // If a selector ever breaks, we still see pasted text (scanned on Day 5).
  window.addEventListener(
    "paste",
    (e) => {
      const text = e.clipboardData?.getData("text/plain") ?? "";
      if (text) console.log(`[Shadow AI] Paste detected (${text.length} chars)`);
    },
    true
  );

  // ---------- 8. Watch for the page swapping the prompt box ----------
  // These sites change the page without reloading (e.g. "New chat").
  // Our listeners are on the whole window, so they keep working anyway.
  // This observer just tells us when the prompt box appears or disappears,
  // which helps when debugging selectors.
  let hadInput = !!findInput();
  console.log("[Shadow AI] Prompt box found:", hadInput);

  const observer = new MutationObserver(() => {
    const hasInput = !!findInput();
    if (hasInput !== hadInput) {
      hadInput = hasInput;
      console.log("[Shadow AI] Prompt box found:", hasInput);
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });
}