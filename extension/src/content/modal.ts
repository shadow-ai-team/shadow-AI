import type { DetectionResult } from "../detectors/index";
import type { Action } from "../policy/index";
import { mask } from "./redact";

export type Choice = "send" | "redact" | "override" | "edit" | "cancel";
export type ReasonCode = "business_need" | "false_positive" | "other";

export interface ModalResult {
  choice: Choice;
  reason?: ReasonCode; // only for "override"
}

// One line on why each kind of data is risky
const WHY: Record<string, string> = {
  AWS_KEY: "Anyone with this key could access company systems.",
  GOOGLE_API_KEY: "Anyone with this key could access company systems.",
  OPENAI_KEY: "Anyone with this key could use the company's account.",
  GITHUB_TOKEN: "Anyone with this token could access company code.",
  JWT: "This login token could let someone act as a user.",
  PRIVATE_KEY: "Private keys must never leave the company.",
  HIGH_ENTROPY_SECRET: "This looks like a password or secret key.",
  AADHAAR: "Aadhaar numbers are personal data under India's DPDP Act.",
  PAN: "PAN numbers are personal data under India's DPDP Act.",
  CREDIT_CARD: "Card numbers can be used for fraud.",
  BANK_ACCOUNT: "Bank details can be used for fraud.",
  PASSPORT_IN: "Passport numbers are personal identity data.",
  EMAIL: "This could identify a person.",
  PHONE_IN: "This could identify a person.",
  IFSC: "Bank details can help identify an account.",
  SOURCE_CODE: "Source code may be company intellectual property.",
  CONFIDENTIAL_MARKER: "This text is marked as confidential.",
};

const TITLES: Record<Action, string> = {
  allow: "",
  warn: "Check before you send",
  redact: "Sensitive data found",
  block: "This can't be sent as written",
};

function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!)
  );
}

export function showModal(result: DetectionResult, action: Action, originalText: string): Promise<ModalResult> {
  return new Promise((resolve) => {
    const host = document.createElement("div");
    const root = host.attachShadow({ mode: "closed" });

    // Keep the site's keyboard shortcuts from stealing keys typed in our box
    for (const type of ["keydown", "keyup", "keypress"]) {
      host.addEventListener(type, (e) => e.stopPropagation());
    }

    const found = result.matches
      .map((m) => `<li><b>${esc(m.category)}</b> <code>${esc(mask(originalText.slice(m.start, m.end)))}</code></li>`)
      .join("");

    const reasons = [...new Set(result.categories.map((c) => WHY[c]).filter(Boolean))]
      .map((r) => `<p class="why">${esc(r)}</p>`)
      .join("");

    const buttons: [Choice, string][] =
      action === "warn"
        ? [["send", "Send anyway"], ["edit", "Edit"], ["cancel", "Cancel"]]
        : action === "redact"
          ? [["redact", "Redact and send"], ["override", "Override"], ["edit", "Edit"], ["cancel", "Cancel"]]
          : [["redact", "Redact and send"], ["edit", "Edit"], ["cancel", "Cancel"]]; // block: no override

    root.innerHTML = `
      <style>
        .backdrop { position: fixed; inset: 0; background: rgba(0,0,0,.45);
          display: flex; align-items: center; justify-content: center;
          z-index: 2147483647; font: 15px/1.5 system-ui, sans-serif; }
        .box { background: #fff; color: #1a1a1a; max-width: 460px; width: calc(100% - 32px);
          border-radius: 12px; padding: 20px 22px; box-shadow: 0 10px 40px rgba(0,0,0,.3); }
        h2 { margin: 0 0 8px; font-size: 18px; }
        ul { margin: 6px 0 10px; padding-left: 20px; }
        code { background: #f1f1f1; padding: 1px 6px; border-radius: 4px; }
        .why { margin: 4px 0; color: #555; font-size: 14px; }
        .buttons { display: flex; gap: 8px; justify-content: flex-end; margin-top: 16px; flex-wrap: wrap; }
        button { font: inherit; padding: 8px 14px; border-radius: 8px; border: 1px solid #ccc;
          background: #fff; color: #1a1a1a; cursor: pointer; }
        button.primary { background: #1a56db; color: #fff; border-color: #1a56db; }
        button:disabled { opacity: .5; cursor: not-allowed; }
        button:focus-visible, input:focus-visible, textarea:focus-visible { outline: 3px solid #93b4f5; outline-offset: 2px; }
        fieldset { border: none; padding: 0; margin: 8px 0; }
        label.option { display: block; padding: 4px 0; cursor: pointer; }
        textarea { width: 100%; box-sizing: border-box; font: inherit; padding: 6px 8px;
          border: 1px solid #ccc; border-radius: 6px; margin-top: 4px; }
        [hidden] { display: none !important; }
      </style>
      <div class="backdrop">
        <div class="box" role="dialog" aria-modal="true" aria-labelledby="title">

          <div id="step-main">
            <h2 id="title">${esc(TITLES[action])}</h2>
            <div>We found:</div>
            <ul>${found}</ul>
            ${reasons}
            <div class="buttons">
              ${buttons.map(([c, label], i) =>
                `<button data-choice="${c}" class="${i === 0 ? "primary" : ""}">${label}</button>`).join("")}
            </div>
          </div>

          <div id="step-reason" hidden>
            <h2>Why do you need to send this as written?</h2>
            <fieldset>
              <label class="option"><input type="radio" name="reason" value="business_need"> Business need</label>
              <label class="option"><input type="radio" name="reason" value="false_positive"> False positive (this isn't sensitive)</label>
              <label class="option"><input type="radio" name="reason" value="other"> Other</label>
            </fieldset>
            <label>Note (optional, never sent anywhere)
              <textarea id="note" rows="2"></textarea>
            </label>
            <p class="why">Your reason is logged for the security team. Your note is not.</p>
            <div class="buttons">
              <button id="confirm" class="primary" disabled>Send as written</button>
              <button id="back">Back</button>
            </div>
          </div>

        </div>
      </div>`;

    const stepMain = root.getElementById("step-main")!;
    const stepReason = root.getElementById("step-reason")!;
    const confirm = root.getElementById("confirm") as HTMLButtonElement;

    function close(r: ModalResult) {
      document.removeEventListener("keydown", onKey, true);
      host.remove();
      resolve(r);
    }

    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopImmediatePropagation();
        close({ choice: "cancel" });
      }
    }

    // Main step buttons
    stepMain.querySelectorAll<HTMLButtonElement>("button[data-choice]").forEach((b) =>
      b.addEventListener("click", () => {
        const choice = b.dataset.choice as Choice;
        if (choice === "override") {
          stepMain.hidden = true;
          stepReason.hidden = false;
          root.querySelector<HTMLInputElement>("input[name=reason]")?.focus();
        } else {
          close({ choice });
        }
      })
    );

    // Reason step: "Send as written" only works once a reason is picked
    root.querySelectorAll<HTMLInputElement>("input[name=reason]").forEach((r) =>
      r.addEventListener("change", () => { confirm.disabled = false; })
    );

    confirm.addEventListener("click", () => {
      const picked = root.querySelector<HTMLInputElement>("input[name=reason]:checked");
      if (!picked) return;
      // The note (#note) is deliberately NOT read: it never leaves this box.
      close({ choice: "override", reason: picked.value as ReasonCode });
    });

    root.getElementById("back")!.addEventListener("click", () => {
      stepReason.hidden = true;
      stepMain.hidden = false;
      stepMain.querySelector<HTMLButtonElement>("button")?.focus();
    });

    document.addEventListener("keydown", onKey, true);
    document.documentElement.appendChild(host);
    stepMain.querySelector<HTMLButtonElement>("button")?.focus();
  });
}