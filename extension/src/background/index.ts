// Service worker (owned by Jhanavi). Wakes up on events, then sleeps.
// Never keep state in variables: Chrome can stop this worker at any time,
// so everything important lives in chrome.storage.local.
//
// Day 2: discovery (visits, unknown AI tools) + answers "tool_status"
// Day 4: device registration + signed requests (api.ts, crypto.ts)
// Day 5: relays "incident" messages, offline queue, 1-minute heartbeat
// Day 6: reports AI browser extensions installed on this laptop (once a day)
import { flushQueue, getDevice, register, sendEvent, sendHeartbeat } from "./api";
import { aiExtensions, findTool, isTrackable, looksLikeAiTool, toolStatus } from "./catalog";
import { isoNow } from "./crypto";

const VISIT_EVENT_GAP_MS = 60 * 60 * 1000;   // at most one "visit" event per domain per hour

async function approvedOverride(): Promise<string[] | undefined> {
  const { approved_tools } = await chrome.storage.local.get("approved_tools");
  return approved_tools as string[] | undefined;
}

// ---------- Day 6: AI browser extension inventory ----------
async function reportAiExtensions(): Promise<void> {
  if (!(await getDevice())) return;
  const all = await chrome.management.getAll();
  const found = aiExtensions(all as any, chrome.runtime.id);
  await sendEvent({ type: "ext_inventory", extensions: found, timestamp: isoNow() });
}

// ---------- Install: open the registration page ----------
chrome.runtime.onInstalled.addListener(async (details) => {
  chrome.alarms.create("heartbeat", { periodInMinutes: 1 });
  chrome.alarms.create("ext_inventory", { periodInMinutes: 24 * 60 });
  if (details.reason === "install" && !(await getDevice())) {
    chrome.tabs.create({ url: chrome.runtime.getURL("register.html") });
  }
});
chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create("heartbeat", { periodInMinutes: 1 });
  chrome.alarms.create("ext_inventory", { periodInMinutes: 24 * 60 });
});
// When the user installs or removes another extension, report the new list.
chrome.management.onInstalled.addListener(() => void reportAiExtensions());
chrome.management.onUninstalled.addListener(() => void reportAiExtensions());

// ---------- Day 2: discovery ----------
chrome.tabs.onUpdated.addListener(async (_tabId, change, tab) => {
  if (change.status !== "complete" || !isTrackable(tab.url)) return;
  const hostname = new URL(tab.url).hostname;
  const entry = findTool(hostname);
  const unknownAi = !entry && looksLikeAiTool(hostname, tab.title ?? "");
  if (!entry && !unknownAi) return;              // a normal website: ignore it

  const key = entry ? entry.domain : hostname;
  const stored = await chrome.storage.local.get(["visit_counts", "last_visit_event"]);
  const visit_counts = (stored.visit_counts ?? {}) as Record<string, number>;
  const last_visit_event = (stored.last_visit_event ?? {}) as Record<string, number>;
  visit_counts[key] = (visit_counts[key] ?? 0) + 1;

  const now = Date.now();
  const sendNow = now - (last_visit_event[key] ?? 0) > VISIT_EVENT_GAP_MS;
  if (sendNow) last_visit_event[key] = now;
  await chrome.storage.local.set({ visit_counts, last_visit_event });

  if (sendNow) {
    await sendEvent({
      type: "visit", ai_tool: key,
      tool_status: toolStatus(hostname, await approvedOverride()),
      needs_review: unknownAi, timestamp: isoNow(),
    });
  }
});

// ---------- Messages from the content script and the registration page ----------
type Message =
  | { kind: "tool_status"; domain: string }
  | { kind: "incident"; ai_tool: string; categories: string[]; sensitivity_score: number;
      action: string; reason_code?: string | null }
  | { kind: "register"; email: string; enroll_code?: string }
  | { kind: "device_info" };

chrome.runtime.onMessage.addListener((msg: Message, _sender, sendResponse) => {
  (async () => {
    switch (msg.kind) {
      case "tool_status":
        return { status: toolStatus(msg.domain, await approvedOverride()) };
      case "incident": {
        const hostname = msg.ai_tool;
        await sendEvent({
          type: "incident", ai_tool: hostname,
          tool_status: toolStatus(hostname, await approvedOverride()),
          categories: msg.categories, sensitivity_score: msg.sensitivity_score,
          action: msg.action,
          reason_code: msg.action === "overridden" ? msg.reason_code ?? "other" : null,
          timestamp: isoNow(),
        });
        return { ok: true };
      }
      case "register": {
        const device = await register(msg.email, msg.enroll_code);
        await sendHeartbeat();
        await reportAiExtensions();
        return { ok: true, device_id: device.device_id };
      }
      case "device_info": {
        const device = await getDevice();
        const { queue } = await chrome.storage.local.get("queue");
        return { registered: !!device, device_id: device?.device_id,
                 queued: Array.isArray(queue) ? queue.length : 0 };
      }
    }
  })()
    .then(sendResponse)
    .catch((err) => sendResponse({ ok: false, error: String(err) }));
  return true;  // keep the message channel open for the async answer
});

// ---------- Day 5: heartbeat + retry queue every minute ----------
chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === "ext_inventory") return reportAiExtensions();
  if (alarm.name !== "heartbeat") return;
  if (!(await getDevice())) return;
  const status = await sendHeartbeat();
  if (status === 200) await flushQueue();
});
