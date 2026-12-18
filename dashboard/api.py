"""Talking to Jhanavi's API with the console token (contract C14, C17).

Plain Python, no Streamlit, so it can be tested. The Streamlit app keeps the
token in st.session_state and passes it in. The token is NEVER printed or logged.
"""
from __future__ import annotations

import requests

TIMEOUT = 5


class Unauthorized(Exception):
    """The API answered 401: the token is wrong, missing or expired."""


class Forbidden(Exception):
    """The API answered 403: a viewer tried to change something."""


def _headers(token: str | None) -> dict:
    return {"Authorization": f"Bearer {token}"} if token else {}


def get(base: str, path: str, token: str | None, params: dict | None = None):
    resp = requests.get(f"{base.rstrip('/')}/{path.lstrip('/')}", params=params,
                        headers=_headers(token), timeout=TIMEOUT)
    if resp.status_code == 401:
        raise Unauthorized()
    resp.raise_for_status()
    return resp.json()


def send(base: str, method: str, path: str, token: str | None, body: dict | None = None):
    resp = requests.request(method, f"{base.rstrip('/')}/{path.lstrip('/')}", json=body,
                            headers=_headers(token), timeout=30)
    if resp.status_code == 401:
        raise Unauthorized()
    if resp.status_code == 403:
        raise Forbidden()
    resp.raise_for_status()
    return resp.json()


def whoami(base: str, token: str) -> str | None:
    """Return 'admin' or 'viewer' for a good token, None for a wrong one.
    Network problems are raised so the page can say 'cannot reach the API'."""
    resp = requests.get(f"{base.rstrip('/')}/auth/whoami", headers=_headers(token), timeout=TIMEOUT)
    if resp.status_code == 401:
        return None
    resp.raise_for_status()
    role = resp.json().get("role")
    return role if role in ("admin", "viewer") else None


def settings_changes(current: dict, edited_rules: dict, edited_tools: dict,
                     edited_block_rule: str | None = None) -> dict:
    """Build the PUT /settings body with ONLY what changed (brief 6.2).
    Returns {} when nothing changed."""
    body: dict = {}
    rules = {k: v for k, v in edited_rules.items() if current.get("rules", {}).get(k) != v}
    if rules:
        body["rules"] = rules
    old_tools = current.get("tool_status", {}) or {}
    new_tools = {d: s for d, s in edited_tools.items() if s and s != old_tools.get(d)}
    if new_tools:
        # the API replaces tool_status as a whole, so keep the ones already set
        body["tool_status"] = {**old_tools, **new_tools}
    if edited_block_rule and edited_block_rule != current.get("unapproved_tool_with_any_sensitive"):
        body["unapproved_tool_with_any_sensitive"] = edited_block_rule
    return body
