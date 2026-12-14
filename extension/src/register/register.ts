// Registration page (owned by Jhanavi). Asks the service worker to register this device.
const statusEl = document.getElementById("status")!;
const show = (text: string) => { statusEl.textContent = text; };

async function refresh() {
  const info = await chrome.runtime.sendMessage({ kind: "device_info" });
  if (info?.registered) show(`Registered as ${info.device_id}. Events waiting to send: ${info.queued}.`);
}

document.getElementById("go")!.addEventListener("click", async () => {
  const email = (document.getElementById("email") as HTMLInputElement).value.trim();
  const code = (document.getElementById("code") as HTMLInputElement).value.trim();
  if (!email.includes("@")) return show("Please enter an email address.");
  show("Registering...");
  const res = await chrome.runtime.sendMessage({ kind: "register", email, enroll_code: code });
  show(res?.ok ? `Done. This device is ${res.device_id}.` : `Failed: ${res?.error ?? "unknown error"}. Is the backend running?`);
});

void refresh();
