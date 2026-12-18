import {
  DEFAULT_POLICY, loadPolicy, savePolicy, loadApprovedTools, saveApprovedTools,
} from "../policy/storage";
import type { Action, Policy } from "../policy/index";

const ACTIONS: Action[] = ["allow", "warn", "redact", "block"];

// Contract C2, in the same order
const CATEGORIES = [
  "AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC", "BANK_ACCOUNT", "PASSPORT_IN",
  "AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT", "PRIVATE_KEY", "HIGH_ENTROPY_SECRET",
  "SOURCE_CODE", "CONFIDENTIAL_MARKER",
];

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

function fillSelect(select: HTMLSelectElement, value: Action) {
  select.innerHTML = ACTIONS.map((a) => `<option value="${a}">${a}</option>`).join("");
  select.value = value;
}

function render(policy: Policy, approved: string[]) {
  const tbody = $("rules");
  tbody.innerHTML = "";
  for (const category of CATEGORIES) {
    const row = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = category;
    const cell = document.createElement("td");
    const select = document.createElement("select");
    select.dataset.category = category;
    select.setAttribute("aria-label", `Action for ${category}`);
    fillSelect(select, policy.rules[category] ?? policy.default);
    cell.appendChild(select);
    row.append(name, cell);
    tbody.appendChild(row);
  }
  fillSelect($<HTMLSelectElement>("unapproved"), policy.unapproved_tool_with_any_sensitive);
  fillSelect($<HTMLSelectElement>("default"), policy.default);
  $<HTMLTextAreaElement>("approved").value = approved.join("\n");
}

// "https://ChatGPT.com/abc" -> "chatgpt.com"
function cleanDomain(line: string): string {
  return line.trim().toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "");
}

function readForm(): { policy: Policy; approved: string[] } {
  const rules: Record<string, Action> = {};
  document.querySelectorAll<HTMLSelectElement>("select[data-category]").forEach((s) => {
    rules[s.dataset.category!] = s.value as Action;
  });
  const policy: Policy = {
    rules,
    unapproved_tool_with_any_sensitive: $<HTMLSelectElement>("unapproved").value as Action,
    default: $<HTMLSelectElement>("default").value as Action,
  };
  const approved = [...new Set(
    $<HTMLTextAreaElement>("approved").value.split("\n").map(cleanDomain).filter(Boolean)
  )];
  return { policy, approved };
}

function showStatus(text: string) {
  $("status").textContent = text;
}

$("save").addEventListener("click", async () => {
  const { policy, approved } = readForm();
  await savePolicy(policy);
  await saveApprovedTools(approved);
  render(policy, approved);
  showStatus("Saved ✓ Applies on the next send.");
});

$("reset").addEventListener("click", () => {
  render(DEFAULT_POLICY, []);
  showStatus("Defaults loaded. Click Save to keep them.");
});

// Registration is Jhanavi's page (contract C8): just open it in a new tab
$("register").addEventListener("click", () => {
  void chrome.tabs.create({ url: chrome.runtime.getURL("register.html") });
});

// Start: show what is saved now
(async () => {
  render(await loadPolicy(), await loadApprovedTools());
})();