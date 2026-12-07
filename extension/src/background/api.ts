// Talks to the backend: register, signed POSTs, offline queue (contracts C7, C8).
import { isoNow, newNonce, signRequest } from "./crypto";

export const BACKEND_URL = "http://localhost:8000";
export const EXTENSION_VERSION = chrome.runtime.getManifest().version;
const QUEUE_LIMIT = 500;

type Device = { device_id: string; device_key: string };
/** An event waiting to be sent. The nonce is added at send time, so a retry gets a fresh one. */
export type PendingEvent = Record<string, unknown> & { type: string; timestamp: string };

export async function getDevice(): Promise<Device | undefined> {
  const { device } = await chrome.storage.local.get("device");
  return device as Device | undefined;
}

export async function register(email: string, enrollCode?: string): Promise<Device> {
  const res = await fetch(`${BACKEND_URL}/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, extension_version: EXTENSION_VERSION, enroll_code: enrollCode || null }),
  });
  if (!res.ok) throw new Error(`Register failed: ${res.status} ${await res.text()}`);
  const device = (await res.json()) as Device;
  await chrome.storage.local.set({ device });   // the email itself is NOT kept
  return device;
}

/** Signs the exact JSON string we send. Returns the HTTP status (0 = network error). */
async function signedPost(path: string, payload: Record<string, unknown>): Promise<number> {
  const device = await getDevice();
  if (!device) return 0;
  const body = JSON.stringify({ ...payload, nonce: newNonce() });
  const sentAt = isoNow();
  const signature = await signRequest(device.device_key, sentAt, body);
  try {
    const res = await fetch(`${BACKEND_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Device-Id": device.device_id,
                 "X-Sent-At": sentAt, "X-Signature": signature },
      body,
    });
    if (!res.ok) console.warn("[Shadow AI] backend said", res.status, await res.text());
    return res.status;
  } catch {
    return 0;  // backend offline
  }
}

/** Should a failed send be kept for a retry? Network errors and server errors: yes.
 *  401/409/422 mean the event itself is bad or a duplicate: retrying will not help. */
export function shouldRetry(status: number): boolean {
  return status === 0 || status === 429 || status >= 500;
}

async function readQueue(): Promise<PendingEvent[]> {
  const { queue } = await chrome.storage.local.get("queue");
  return Array.isArray(queue) ? (queue as PendingEvent[]) : [];
}

export async function addToQueue(events: PendingEvent[]): Promise<void> {
  const merged = [...(await readQueue()), ...events];
  await chrome.storage.local.set({ queue: merged.slice(-QUEUE_LIMIT) });  // keep the newest 500
}

/** Send one event now; if the backend is down, keep it in the queue. */
export async function sendEvent(event: PendingEvent): Promise<void> {
  const status = await signedPost("/events", { ...event, extension_version: EXTENSION_VERSION });
  if (shouldRetry(status)) await addToQueue([event]);
}

/** Retry everything in the queue, oldest first. Stops at the first network failure. */
export async function flushQueue(): Promise<void> {
  const pending = await readQueue();
  if (pending.length === 0) return;
  const left: PendingEvent[] = [];
  for (let i = 0; i < pending.length; i++) {
    const status = await signedPost("/events", { ...pending[i], extension_version: EXTENSION_VERSION });
    if (status === 0) { left.push(...pending.slice(i)); break; }
    if (shouldRetry(status)) left.push(pending[i]);
  }
  await chrome.storage.local.set({ queue: left });
}

export async function sendHeartbeat(): Promise<number> {
  return signedPost("/heartbeat", { extension_version: EXTENSION_VERSION, timestamp: isoNow() });
}
