"""Console login (contract C14).

The dashboard reads data with a token in the header:
    Authorization: Bearer <token>

Two tokens live in .env (never committed):
    ADMIN_TOKEN   can read everything and run admin actions (e.g. POST /cloud/scan)
    VIEWER_TOKEN  can only read

Missing or wrong token -> 401.  Viewer token on an admin route -> 403.
Tokens are compared with hmac.compare_digest, which takes the same time
whether the first or the last character is wrong (no timing hints).
"""
import hmac
import os
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException

load_dotenv()

MIN_TOKEN_LENGTH = 32


def _token(name: str) -> str:
    value = os.getenv(name, "")
    if len(value) < MIN_TOKEN_LENGTH:
        raise RuntimeError(
            f"{name} is missing or shorter than {MIN_TOKEN_LENGTH} characters. Make one with:\n"
            '  python -c "import secrets; print(secrets.token_urlsafe(32))"\n'
            "and put it in backend/.env")
    return value


def check_tokens() -> None:
    """Called at start-up: the backend refuses to start without both tokens."""
    _token("ADMIN_TOKEN")
    _token("VIEWER_TOKEN")


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail,
                         headers={"WWW-Authenticate": "Bearer"})


def current_role(authorization: Optional[str] = Header(None)) -> str:
    """Returns "admin" or "viewer", or raises 401."""
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthorized("login required")
    given = authorization[len("Bearer "):].strip().encode()
    if hmac.compare_digest(given, _token("ADMIN_TOKEN").encode()):
        return "admin"
    if hmac.compare_digest(given, _token("VIEWER_TOKEN").encode()):
        return "viewer"
    raise _unauthorized("wrong token")


def require_viewer(role: str = Depends(current_role)) -> str:
    """Any valid token (admin or viewer)."""
    return role


def require_admin(role: str = Depends(current_role)) -> str:
    if role != "admin":
        raise HTTPException(status_code=403, detail="admin only")
    return role
