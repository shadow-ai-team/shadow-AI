"""Sends what the gateway saw to the Jasmora backend, signed like a device (contract C7).

- The gateway registers ONCE as a device and keeps its id + key in
  gateway/.gateway_device.json (secret, git-ignored).
- Events go through a queue on a background thread, so web traffic never waits
  for the backend. Incidents go first; visits are dropped first if it gets busy.
- At most 55 per minute (the backend allows 60 per device).
- Every 60 s the gateway fetches the admin's current settings (GET /device/policy).
Only facts are sent: site, data types, action. Never text, never images.
"""
import hashlib
import hmac
import json
import os
import queue
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from policy import DEFAULT_POLICY

BACKEND = os.getenv("JASMORA_BACKEND", "http://localhost:8000")
CRED_FILE = Path(os.getenv("GATEWAY_DEVICE_FILE", Path(__file__).with_name(".gateway_device.json")))
VERSION = "gateway-0.1"
PER_MINUTE = 55
PRIORITY = {"incident": 0, "agent_call": 1, "visit": 2}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sign(key_hex: str, sent_at: str, raw: bytes) -> str:
    return hmac.new(bytes.fromhex(key_hex), sent_at.encode() + b"\n" + raw, hashlib.sha256).hexdigest()


class Reporter:
    def __init__(self, backend: str = BACKEND, start: bool = True):
        self.backend = backend.rstrip("/")
        self.q: "queue.PriorityQueue" = queue.PriorityQueue(maxsize=5000)
        self.policy = json.loads(json.dumps(DEFAULT_POLICY))
        self.device = None
        self._n = 0
        self._lock = threading.Lock()
        if start:
            threading.Thread(target=self._run, daemon=True).start()

    # ---- device identity ----
    def ensure_device(self, client: httpx.Client) -> None:
        if self.device:
            return
        if CRED_FILE.exists():
            self.device = json.loads(CRED_FILE.read_text())
            return
        body = {"email": os.getenv("GATEWAY_ID", "gateway@jasmora.local"), "extension_version": VERSION}
        if os.getenv("GATEWAY_CODE"):
            # C19: registered as a GATEWAY, so the backend accepts who-sent-it (user_email)
            body.update(kind="gateway", gateway_code=os.environ["GATEWAY_CODE"])
        if os.getenv("ENROLL_CODE"):
            body["enroll_code"] = os.environ["ENROLL_CODE"]
        r = client.post(f"{self.backend}/register", json=body)
        r.raise_for_status()
        self.device = r.json()
        CRED_FILE.write_text(json.dumps(self.device))
        try:
            os.chmod(CRED_FILE, 0o600)
        except OSError:
            pass

    def _headers(self, raw: bytes) -> dict:
        sent = now_iso()
        return {"Content-Type": "application/json", "X-Device-Id": self.device["device_id"],
                "X-Sent-At": sent, "X-Signature": sign(self.device["device_key"], sent, raw)}

    # ---- public ----
    def report(self, **event) -> None:
        event.setdefault("surface", "gateway")
        event.setdefault("extension_version", VERSION)
        event["timestamp"] = now_iso()
        event["nonce"] = secrets.token_hex(16)
        with self._lock:
            self._n += 1
            n = self._n
        try:
            self.q.put_nowait((PRIORITY.get(event["type"], 3), n, event))
        except queue.Full:
            pass                          # never slow down web traffic

    # ---- background thread ----
    def _run(self):
        last_policy = 0.0
        sent_times: list[float] = []
        with httpx.Client(timeout=5) as client:
            while True:
                try:
                    self.ensure_device(client)
                    if time.time() - last_policy > 60:
                        self._fetch_policy(client)
                        last_policy = time.time()
                    try:
                        _, _, event = self.q.get(timeout=1)
                    except queue.Empty:
                        continue
                    sent_times = [t for t in sent_times if time.time() - t < 60]
                    if len(sent_times) >= PER_MINUTE:
                        if event["type"] == "visit":
                            continue      # busy: drop visits, keep incidents
                        time.sleep(60 - (time.time() - sent_times[0]))
                    raw = json.dumps(event, separators=(",", ":")).encode()
                    client.post(f"{self.backend}/events", content=raw, headers=self._headers(raw))
                    sent_times.append(time.time())
                except Exception:
                    time.sleep(5)         # backend down: keep the gateway working, retry later

    def _fetch_policy(self, client):
        r = client.get(f"{self.backend}/device/policy", headers=self._headers(b""))
        if r.status_code == 200:
            self.policy = r.json()
