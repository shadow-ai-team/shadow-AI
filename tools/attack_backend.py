"""
Red-team the backend's event security.

Signing rule (backend/app/security.py):
    X-Device-Id:  dev-xxxxxxxx
    X-Sent-At:    2026-12-15T10:15:00Z        (when the request was SENT)
    X-Signature:  hex(HMAC_SHA256(bytes.fromhex(device_key), sent_at + "\\n" + raw_body))

Run from the repo root while the backend is running:
    py tools/attack_backend.py
    py tools/attack_backend.py --enroll-code YOURCODE   # if registration needs a code
    py tools/attack_backend.py --flood                  # also test the rate limit (sends 70 events)

Writes the results to docs/redteam_backend_sweethe.md.
Uses only the Python standard library (nothing to install). All data is FAKE.
"""

import argparse
import hashlib
import hmac
import json
import secrets
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

FAKE_PAN = "ABCDE1234F"


# ---------- Helpers ----------

def now_iso(offset_seconds: int = 0) -> str:
    t = datetime.now(timezone.utc) + timedelta(seconds=offset_seconds)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def http(method, url, raw=None, headers=None):
    """Send a request. Returns (status, body text). status is None if the server is unreachable."""
    req = urllib.request.Request(
        url, data=raw, method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except urllib.error.URLError as e:
        return None, str(e.reason)


def to_bytes(obj) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode()


def sign(key_hex: str, sent_at: str, raw: bytes) -> str:
    """The backend's rule: HMAC_SHA256(key bytes, sent_at + newline + raw body)."""
    message = sent_at.encode() + b"\n" + raw
    return hmac.new(bytes.fromhex(key_hex), message, hashlib.sha256).hexdigest()


def incident(**changes) -> dict:
    """A valid metadata-only incident event (contract C7), with optional changes."""
    body = {
        "type": "incident",
        "ai_tool": "chatgpt.com",
        "tool_status": "approved",
        "categories": ["PAN"],
        "sensitivity_score": 0.7,
        "action": "redacted",
        "reason_code": None,
        "extension_version": "redteam",
        "timestamp": now_iso(),
        "nonce": secrets.token_hex(16),
    }
    body.update(changes)
    return body


def register(base, email, code):
    payload = {"email": email, "extension_version": "redteam"}
    if code:
        payload["enroll_code"] = code
    status, text = http("POST", f"{base}/register", to_bytes(payload))
    if status is None:
        sys.exit(f"Cannot reach the backend at {base}: {text}\nIs uvicorn running?")
    if status >= 300:
        sys.exit(f"Registration failed ({status}): {text}\nIf it needs a code, use --enroll-code.")
    data = json.loads(text)
    return data["device_id"], data["device_key"]


def blocked(status) -> bool:
    return status is not None and 400 <= status < 500


def accepted(status) -> bool:
    return status is not None and 200 <= status < 300


# ---------- Main ----------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("--enroll-code", default=None)
    parser.add_argument("--flood", action="store_true", help="also test the rate limit (70 events)")
    args = parser.parse_args()
    base = args.base.rstrip("/")

    print(f"Target: {base}")
    status, _ = http("GET", f"{base}/health")
    if not accepted(status):
        sys.exit(f"/health did not answer OK ({status}). Start the backend first.")

    # Two fake devices: the "attacker" and a second one whose key we will misuse
    dev1, key1 = register(base, "demo.redteam1@company.test", args.enroll_code)
    dev2, key2 = register(base, "demo.redteam2@company.test", args.enroll_code)
    print(f"Registered test devices: {dev1}, {dev2}")

    def send(body=None, raw=None, device=dev1, key=key1, path="/events",
             sent_at=None, signed_sent_at=None, signature=None,
             include_signature=True, include_sent_at=True):
        """Build and send a request. By default it is genuine; each argument breaks one thing."""
        raw = raw if raw is not None else to_bytes(body)
        sent_at = sent_at or now_iso()
        headers = {"X-Device-Id": device}
        if include_sent_at:
            headers["X-Sent-At"] = sent_at
        if include_signature:
            headers["X-Signature"] = signature or sign(key, signed_sent_at or sent_at, raw)
        status, text = http("POST", f"{base}{path}", raw, headers)
        return status, text, raw, headers

    results = []

    def record(n, attack, expected, status, ok, note=""):
        results.append((n, attack, expected, status, ok, note))
        print(f"{n:>2}. {'PASS   ' if ok else 'FINDING'}  {attack}  -> {status} {note}")

    # 1. Baseline: a genuine event must be accepted
    s, text, _, _ = send(incident())
    record(1, "Genuine signed event (baseline)", "accepted (2xx)", s, accepted(s))
    if not accepted(s):
        sys.exit(f"The genuine event was rejected: {s} {text[:300]}\nSend this line to check why.")

    # 2. No signature at all
    s, *_ = send(incident(), include_signature=False)
    record(2, "No signature", "401", s, blocked(s))

    # 3. No send time (X-Sent-At) at all
    s, *_ = send(incident(), include_sent_at=False)
    record(3, "No X-Sent-At header", "401", s, blocked(s))

    # 4. Random signature
    s, *_ = send(incident(), signature=secrets.token_hex(32))
    record(4, "Made-up signature", "401", s, blocked(s))

    # 5. Signed with ANOTHER device's key, claiming to be device 1
    s, *_ = send(incident(), key=key2)
    record(5, "Signed with another device's key", "401", s, blocked(s))

    # 6. Body edited after signing (redacted -> allowed)
    raw = to_bytes(incident())
    sent_at = now_iso()
    good_sig = sign(key1, sent_at, raw)
    edited = raw.replace(b'"redacted"', b'"allowed"')
    s, *_ = send(raw=edited, sent_at=sent_at, signature=good_sig)
    record(6, "Body edited after signing", "401", s, blocked(s))

    # 7. Send time edited after signing (signed with one time, header shows another)
    s, *_ = send(incident(), sent_at=now_iso(), signed_sent_at=now_iso(-60))
    record(7, "X-Sent-At changed after signing", "401", s, blocked(s))

    # 8. Exact replay of an accepted request
    first, _, raw, headers = send(incident())
    s, _ = http("POST", f"{base}/events", raw, headers)
    record(8, "Exact replay of an accepted request", "409", s, accepted(first) and blocked(s),
           f"(first send: {first})")

    # 9. Nonce reused in a NEW, freshly signed request
    nonce = secrets.token_hex(16)
    first, *_ = send(incident(nonce=nonce))
    s, *_ = send(incident(nonce=nonce))
    record(9, "Same nonce reused in a new request", "409", s, accepted(first) and blocked(s),
           f"(first send: {first})")

    # 10. Send time 10 minutes in the past, correctly signed
    s, *_ = send(incident(), sent_at=now_iso(-600))
    record(10, "X-Sent-At 10 minutes in the past", "401", s, blocked(s))

    # 11. Send time 10 minutes in the future, correctly signed
    s, *_ = send(incident(), sent_at=now_iso(600))
    record(11, "X-Sent-At 10 minutes in the future", "401", s, blocked(s))

    # 12. Unknown device id
    s, *_ = send(incident(), device="dev-00000000")
    record(12, "Unknown device id", "401", s, blocked(s))

    # 13. Prompt text smuggled into the event (breaks the golden rule)
    s, *_ = send(incident(prompt=f"My PAN is {FAKE_PAN}"))
    if blocked(s):
        record(13, "Event carrying prompt text", "rejected", s, True)
    else:
        _, listing = http("GET", f"{base}/incidents?limit=50")
        stored = FAKE_PAN in listing
        record(13, "Event carrying prompt text", "rejected, or extra field dropped", s, not stored,
               "(PAN STORED in backend!)" if stored else "(accepted, but the text was not stored)")

    # 14. Invalid category name
    s, *_ = send(incident(categories=["NOT_A_CATEGORY"]))
    record(14, "Unknown category name", "rejected (4xx)", s, blocked(s))

    # 15. SQL-injection style value, then check the backend still works
    s, *_ = send(incident(ai_tool="chatgpt.com'; DROP TABLE events;--"))
    h, _ = http("GET", f"{base}/health")
    i, _ = http("GET", f"{base}/incidents?limit=5")
    record(15, "SQL-injection style ai_tool value", "stored safely or rejected; backend still OK", s,
           accepted(h) and accepted(i), f"(/health {h}, /incidents {i})")

    # 16. Oversized event (about 2 MB)
    s, *_ = send(incident(extension_version="x" * 2_000_000))
    record(16, "Oversized event (2 MB)", "rejected (413/422)", s, blocked(s))

    # 17. Heartbeat with no signature
    hb = {"extension_version": "redteam", "timestamp": now_iso(), "nonce": secrets.token_hex(16)}
    s, *_ = send(hb, include_signature=False, path="/heartbeat")
    record(17, "Heartbeat with no signature", "401", s, blocked(s))

    # 18. Tamper-evident audit log still verifies after all of the above
    s, text = http("GET", f"{base}/audit/verify")
    ok = accepted(s) and '"ok":true' in text.replace(" ", "")
    record(18, "Audit log still verifies", '{"ok": true}', s, ok, text[:80])

    # 19. (optional) Rate limit: 70 genuine events quickly
    if args.flood:
        codes = [send(incident())[0] for _ in range(70)]
        limited = codes.count(429)
        record(19, "70 events in a few seconds (rate limit)", "some 429", f"{limited} x 429", limited > 0)

    # ---------- Write the report ----------
    passed = sum(1 for r in results if r[4])
    lines = [
        "# Backend red-team (attacker: Sweethe)",
        "",
        f"**Run:** {now_iso()} against `{base}`  ",
        "**Script:** `py tools/attack_backend.py`" + (" --flood" if args.flood else "") + "  ",
        "**Signing rule tested:** `X-Signature = hex(HMAC_SHA256(device_key, X-Sent-At + \"\\n\" + raw body))`  ",
        "**All data fake.** Two test devices were registered for the attacks.",
        "",
        f"**Result: {passed} of {len(results)} attacks handled correctly.**",
        "",
        "| # | Attack | Expected | Got | Result | Note |",
        "|---|---|---|---|---|---|",
    ]
    for n, attack, expected, status, ok, note in results:
        lines.append(f"| {n} | {attack} | {expected} | {status} | "
                     f"{'✅ blocked / correct' if ok else '⚠️ finding'} | {note} |")
    lines += [
        "",
        "Findings (⚠️) need a decision with Jhanavi: fix now, fix later, or documented limitation.",
        "",
    ]
    out = Path("docs/redteam_backend_sweethe.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{passed} of {len(results)} handled correctly. Report written to {out}")


if __name__ == "__main__":
    main()
