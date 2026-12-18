// Registration page (owned by Jhanavi). Asks the service worker to register this device.
const statusEl = document.getElementById("status")!;
const button = document.getElementById("go") as HTMLButtonElement;

/** Show a message; the style (ok / err / busy) comes from register.html. */
const show = (text: string, kind: "ok" | "err" | "busy" | "" = "") => {
  statusEl.textContent = text;
  statusEl.className = kind;
};

async function refresh() {
  const info = await chrome.runtime.sendMessage({ kind: "device_info" });
  if (info?.registered) show(`Registered as ${info.device_id}. Events waiting to send: ${info.queued}.`, "ok");
}

button.addEventListener("click", async () => {
  const email = (document.getElementById("email") as HTMLInputElement).value.trim();
  const code = (document.getElementById("code") as HTMLInputElement).value.trim();
  if (!email.includes("@")) return show("Please enter an email address.", "err");
  button.disabled = true;
  show("Registering...", "busy");
  const res = await chrome.runtime.sendMessage({ kind: "register", email, enroll_code: code });
  button.disabled = false;
  if (res?.ok) show(`Done. This device is ${res.device_id}.`, "ok");
  else show(`Failed: ${res?.error ?? "unknown error"}. Is the backend running?`, "err");
});

void refresh();
