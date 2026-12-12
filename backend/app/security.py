"""Security helpers.

- Keyed user IDs: HMAC(SERVER_PEPPER, email), so emails cannot be recovered.
- Device credentials: random device id + 32-byte signing key.
- Request signing (Day 4): every POST from a device carries
      X-Device-Id:  dev-xxxxxxxx
      X-Sent-At:    2026-12-08T10:15:00Z   (when it was SENT)
      X-Signature:  hex(HMAC_SHA256(device_key, sent_at + "\\n" + raw_body))
  We reject (401) a wrong signature, an unknown device, or a send time more than
  300 s from server time. Replays inside that window are caught by the nonce (409).
  More than RATE_LIMIT_PER_MIN requests per device per minute get 429 (Day 6).
"""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException, Request
from sqlmodel import Session

from app.db import get_session
from app.models import Device
from app.ratelimit import limiter

load_dotenv()

MAX_CLOCK_SKEW = timedelta(seconds=300)


def _pepper() -> bytes:
    pepper = os.getenv("SERVER_PEPPER")
    if not pepper:
        raise RuntimeError("SERVER_PEPPER is missing. Copy .env.example to .env and set it.")
    return pepper.encode()


def user_id_for(email: str) -> str:
    """HMAC-SHA256(SERVER_PEPPER, email). Plain SHA-256 could be reversed by
    hashing a list of known emails; without the pepper that is impossible."""
    digest = hmac.new(_pepper(), email.strip().lower().encode(), hashlib.sha256).hexdigest()
    return "u-" + digest[:32]


def new_device_credentials() -> tuple[str, str]:
    """Random device id and a 32-byte secret key (as hex) for signing events."""
    return "dev-" + secrets.token_hex(4), secrets.token_hex(32)


def enroll_code() -> Optional[str]:
    """If ENROLL_CODE is set in .env, /register requires it (stops strangers registering)."""
    return os.getenv("ENROLL_CODE") or None


def sign(device_key_hex: str, sent_at: str, raw_body: bytes) -> str:
    """The exact same calculation the extension does with crypto.subtle."""
    message = sent_at.encode() + b"\n" + raw_body
    return hmac.new(bytes.fromhex(device_key_hex), message, hashlib.sha256).hexdigest()


def parse_time(value: str) -> datetime:
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)


async def verified_device(request: Request,
                          x_device_id: Optional[str] = Header(default=None),
                          x_sent_at: Optional[str] = Header(default=None),
                          x_signature: Optional[str] = Header(default=None),
                          session: Session = Depends(get_session)) -> Device:
    """FastAPI dependency: only returns the device if the request is genuine."""
    if not (x_device_id and x_sent_at and x_signature):
        raise HTTPException(401, "missing X-Device-Id, X-Sent-At or X-Signature")
    device = session.get(Device, x_device_id)
    if device is None:
        raise HTTPException(401, "unknown device")
    if not limiter.allow(device.device_id):
        raise HTTPException(429, "too many requests from this device (rate limit)")
    try:
        sent_at = parse_time(x_sent_at)
    except ValueError:
        raise HTTPException(401, "bad X-Sent-At")
    if abs(datetime.now(timezone.utc) - sent_at) > MAX_CLOCK_SKEW:
        raise HTTPException(401, "request too old or clock wrong (more than 300 s)")
    expected = sign(device.device_key, x_sent_at, await request.body())
    if not hmac.compare_digest(expected, x_signature.lower()):
        raise HTTPException(401, "bad signature")
    return device
