// HMAC-SHA256 signing with the browser's built-in crypto (crypto.subtle).
// Must match backend/app/security.py sign(): HMAC(key, sent_at + "\n" + raw_body).

function hexToBytes(hex: string): Uint8Array<ArrayBuffer> {
  const out = new Uint8Array(new ArrayBuffer(hex.length / 2));
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

function bytesToHex(bytes: ArrayBuffer): string {
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function signRequest(deviceKeyHex: string, sentAt: string, rawBody: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw", hexToBytes(deviceKeyHex), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const message = new TextEncoder().encode(sentAt + "\n" + rawBody);
  return bytesToHex(await crypto.subtle.sign("HMAC", key, message));
}

/** 16 random bytes as 32 hex characters: a one-time number for replay protection. */
export function newNonce(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return bytesToHex(bytes.buffer);
}

/** ISO time in UTC without milliseconds, e.g. "2026-12-08T10:15:00Z". */
export function isoNow(date = new Date()): string {
  return date.toISOString().replace(/\.\d{3}Z$/, "Z");
}
