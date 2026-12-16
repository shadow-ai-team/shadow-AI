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

// Status colour for the badge (Shadow AI palette: warn / error-blocked)
const BADGE: Record<Action, { label: string; color: string }> = {
  allow: { label: "OK", color: "#FFD6EE" },
  warn: { label: "WARNING", color: "#FF9FD6" },
  redact: { label: "REDACT", color: "#FF3EB5" },
  block: { label: "BLOCKED", color: "#FF5C8A" },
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

    const badge = BADGE[action];

    root.innerHTML = `
      <style>
        .backdrop { position: fixed; inset: 0; background: rgba(0,0,0,.72);
          display: flex; align-items: center; justify-content: center;
          z-index: 2147483647; font: 15px/1.5 system-ui, sans-serif; }
        .box { background: #140810; color: #FFF0F8; max-width: 460px; width: calc(100% - 32px);
          border: 1px solid #4A1D3A; border-top: 4px solid #FF3EB5; border-radius: 14px;
          padding: 20px 22px; box-shadow: 0 12px 48px rgba(255,62,181,.18); }
        .badge { display: inline-block; font-size: 12px; font-weight: 700; letter-spacing: .08em;
          padding: 3px 10px; border-radius: 999px; background: ${badge.color}; color: #000000; margin-bottom: 10px; }
        h2 { margin: 0 0 8px; font-size: 19px; color: #FFF0F8; }
        .label { color: #F5CFE6; }
        ul { margin: 6px 0 10px; padding-left: 20px; }
        li::marker { color: #FF3EB5; }
        b { color: #FFC2E8; }
        code { background: #0A0408; color: #FFF0F8; border: 1px solid #4A1D3A;
          padding: 1px 6px; border-radius: 5px; }
        .why { margin: 4px 0; color: #F5CFE6; font-size: 14px; }
        .buttons { display: flex; gap: 8px; justify-content: flex-end; margin-top: 16px; flex-wrap: wrap; }
        button { font: inherit; padding: 8px 14px; border-radius: 9px; border: 1px solid #4A1D3A;
          background: #33081F; color: #FFF0F8; cursor: pointer; }
        button:hover { border-color: #FF3EB5; }
        button.primary { background: #FF3EB5; color: #000000; border-color: #FF3EB5; font-weight: 600; }
        button.primary:hover { background: #FFC2E8; border-color: #FFC2E8; }
        button:disabled { opacity: .45; cursor: not-allowed; }
        button:focus-visible, input:focus-visible, textarea:focus-visible {
          outline: 3px solid #FFC2E8; outline-offset: 2px; }
        fieldset { border: none; padding: 0; margin: 8px 0; }
        label.option { display: block; padding: 4px 0; cursor: pointer; color: #FFF0F8; }
        input[type=radio] { accent-color: #FF3EB5; }
        .note-label { color: #F5CFE6; }
        textarea { width: 100%; box-sizing: border-box; font: inherit; padding: 6px 8px; margin-top: 4px;
          background: #0A0408; color: #FFF0F8; border: 1px solid #4A1D3A; border-radius: 7px; }
        [hidden] { display: none !important; }
      </style>
      <div class="backdrop">
        <div class="box" role="dialog" aria-modal="true" aria-labelledby="title">

          <div id="step-main">
            <span class="badge">${badge.label}</span>
            <h2 id="title">${esc(TITLES[action])}</h2>
            <div class="label">We found:</div>
            <ul>${found}</ul>
            ${reasons}
            <div class="buttons">
              ${buttons.map(([c, label], i) =>
                `<button data-choice="${c}" class="${i === 0 ? "primary" : ""}">${label}</button>`).join("")}
            </div>
          </div>

          <div id="step-reason" hidden>
            <span class="badge">OVERRIDE</span>
            <h2>Why do you need to send this as written?</h2>
            <fieldset>
              <label class="option"><input type="radio" name="reason" value="business_need"> Business need</label>
              <label class="option"><input type="radio" name="reason" value="false_positive"> False positive (this isn't sensitive)</label>
              <label class="option"><input type="radio" name="reason" value="other"> Other</label>
            </fieldset>
            <label class="note-label">Note (optional, never sent anywhere)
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