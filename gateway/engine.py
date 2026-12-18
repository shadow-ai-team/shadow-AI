"""The gateway's brain. No networking in here, so it is easy to test.

inspect(request facts, policy, catalog) -> Decision

What it looks at (only traffic to AI services; everything else passes untouched):
  1. AI websites (ChatGPT, Gemini, ...), including their file-upload hosts:
     typed text in the request and uploaded images (screenshots).
  2. AI APIs (api.openai.com, api.anthropic.com, Bedrock, Azure OpenAI, ...):
     these calls come from AI AGENTS, scripts and apps, not people. We record which
     agent, which model, and what kinds of company data it sends.
  3. Unknown sites that look like AI (shadow AI) -> treated as unknown tools.

What it does, per the admin's policy:
  block  -> the request never leaves; the user/agent gets a 403 from Jasmora
  redact -> sensitive values become [PAN_1]; in images they are blacked out
  warn / allow -> passes, and an incident is logged if anything sensitive was found
"""
import base64
import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from detect import scan, redact_text
from image_redact import redact_image
from policy import REPORTED, SEVERITY, decide, hidden_categories, parent_lookup, tool_status

AI_API_HOSTS = ["api.openai.com", "api.anthropic.com", "generativelanguage.googleapis.com",
                "aiplatform.googleapis.com", "openai.azure.com", "api.mistral.ai", "api.cohere.ai",
                "api.cohere.com", "api.groq.com", "openrouter.ai", "api.deepseek.com",
                "api.together.xyz", "api.perplexity.ai", "api.x.ai"]
# An AI API belongs to the same vendor as a catalog tool, so it gets that tool's
# approval status and risk (the admin can still override the API host itself).
API_VENDOR_TOOL = {"api.openai.com": "chatgpt.com", "api.anthropic.com": "claude.ai",
                   "generativelanguage.googleapis.com": "gemini.google.com",
                   "aiplatform.googleapis.com": "gemini.google.com",
                   "api.mistral.ai": "mistral.ai", "api.groq.com": "groq.com",
                   "api.deepseek.com": "deepseek.com", "api.perplexity.ai": "perplexity.ai",
                   "openrouter.ai": "openrouter.ai", "api.x.ai": "grok.com"}
# The company's own cloud AI (inside its AWS / Azure account) counts as approved.
OWN_CLOUD = ("openai.azure.com",)
BEDROCK = re.compile(r"^bedrock-runtime(?:-fips)?\.[a-z0-9-]+\.amazonaws\.com$")
# where AI websites upload files -> which AI tool they belong to
UPLOAD_HOSTS = {"oaiusercontent.com": "chatgpt.com", "content-push.googleapis.com": "gemini.google.com"}
LOOKS_LIKE_AI = re.compile(r"(gpt|llm|chatbot|copilot|genai|\bai\b)", re.I)

SKIP_KEYS = {"model", "role", "type", "stream", "temperature", "max_tokens", "top_p",
             "timezone", "timezone_offset_min", "action", "media_type", "mime_type", "mimeType",
             "detail", "format", "tool_choice", "conversation_mode", "history_and_training_disabled"}
SKIP_KEY_PARTS = ("id", "token", "proof", "signature", "nonce", "hash", "uuid")
MAX_BODY = 15 * 1024 * 1024


@dataclass
class Decision:
    action: str = "forward"          # forward | replace | block
    body: Optional[bytes] = None     # new body when action == replace
    message: str = ""                # shown to the user/agent when blocked
    events: list = field(default_factory=list)   # facts for the backend (no content)


def classify(host: str, catalog: dict) -> tuple[str, Optional[str]]:
    """-> (kind, tool) kind: api | web | upload | unknown_ai | other"""
    host = host.lower()
    if BEDROCK.match(host) or any(host == h or host.endswith("." + h) for h in AI_API_HOSTS):
        return "api", host
    for up, tool in UPLOAD_HOSTS.items():
        if host == up or host.endswith("." + up):
            return "upload", tool
    entry = parent_lookup(catalog, host)
    if entry is not None:
        return "web", entry["domain"]
    if LOOKS_LIKE_AI.search(host.replace(".", " ").replace("-", " ")) or host.endswith(".ai"):
        return "unknown_ai", host
    return "other", None


def api_status(host: str, catalog: dict, policy: dict) -> str:
    override = parent_lookup(policy.get("tool_status", {}), host)
    if override:
        return override
    if BEDROCK.match(host) or host.endswith(OWN_CLOUD):
        return "approved"
    vendor = API_VENDOR_TOOL.get(host)
    return tool_status(vendor, catalog, policy) if vendor else "unknown"


def agent_name(headers: dict, client_ip: str) -> str:
    """Which agent made this call: the SDK it uses + the machine it runs on."""
    h = {k.lower(): v for k, v in headers.items()}
    ua = h.get("user-agent", "unknown")
    sdk = ua.split(" ")[0].split("/")[0] or "unknown"
    if h.get("x-stainless-lang"):                       # OpenAI / Anthropic SDKs
        sdk = f"{sdk}-{h['x-stainless-lang']}"
    if "langchain" in ua.lower():
        sdk = "langchain"
    name = f"{sdk} @ {client_ip}"
    return re.sub(r"[^A-Za-z0-9._:@ /()\-]", "", name)[:80] or "unknown"


def model_of(host: str, path: str, data) -> Optional[str]:
    model = data.get("model") if isinstance(data, dict) else None
    if not model:
        m = re.search(r"/model/([^/]+)/invoke", path) or re.search(r"/models/([^/:]+)", path)
        model = m.group(1) if m else None
    if model:
        model = re.sub(r"[^A-Za-z0-9._:/\-]", "", str(model))[:80]
    return model or None


# ---------- walking JSON bodies ----------

def _skip(key) -> bool:
    """Keys that hold ids, tokens and settings, not user content (scanning them
    would break the request, e.g. a session token that looks like a JWT)."""
    if not isinstance(key, str):
        return False
    if key.endswith(("Id", "ID", "Ids")):
        return True
    k = key.lower()
    return k in SKIP_KEYS or any(k == p or k.endswith("_" + p) or k.endswith("-" + p)
                                 or k.endswith("_" + p + "s") for p in SKIP_KEY_PARTS)


def _is_image_b64(parent: dict) -> bool:
    for k in ("media_type", "mime_type", "mimeType"):
        if isinstance(parent.get(k), str) and parent[k].startswith("image/"):
            return True
    return False


class _Walk:
    """Collects all text, then rewrites the JSON with redacted text and images."""

    def __init__(self, policy):
        self.policy = policy
        self.categories: set = set()
        self.image_categories: set = set()
        self.images = 0
        self.texts: list = []

    def scan_all(self, node, key=None, parent=None):
        if isinstance(node, dict):
            for k, v in node.items():
                self.scan_all(v, k, node)
        elif isinstance(node, list):
            for v in node:
                self.scan_all(v, key, parent)
        elif isinstance(node, str) and not _skip(key):
            if node.startswith("data:image/") or (key == "data" and parent and _is_image_b64(parent)):
                return                               # images are handled in rewrite()
            self.categories |= set(scan(node).categories)

    def rewrite(self, node, hide, key=None, parent=None):
        if isinstance(node, dict):
            return {k: self.rewrite(v, hide, k, node) for k, v in node.items()}
        if isinstance(node, list):
            return [self.rewrite(v, hide, key, parent) for v in node]
        if isinstance(node, str) and not _skip(key):
            if node.startswith("data:image/") and ";base64," in node:
                head, b64 = node.split(",", 1)
                return head + "," + self._image(b64)
            if key == "data" and parent and _is_image_b64(parent):
                return self._image(node)
            if hide:
                r = scan(node)
                if set(r.categories) & hide:
                    return redact_text(node, r, hide)
        return node

    def _image(self, b64: str) -> str:
        try:
            raw = base64.b64decode(b64)
        except Exception:
            return b64
        self.images += 1
        res = redact_image(raw, self.policy)
        self.image_categories |= set(res.categories)
        return base64.b64encode(res.data).decode() if res.changed else b64


# ---------- multipart (file uploads) ----------

def _multipart_parts(body: bytes, ctype: str):
    m = re.search(r'boundary="?([^";]+)"?', ctype)
    if not m:
        return None, None
    boundary = m.group(1).encode()
    chunks = body.split(b"--" + boundary)
    return boundary, chunks


def _rewrite_multipart(body: bytes, ctype: str, policy) -> tuple[bytes, set, int, bool]:
    boundary, chunks = _multipart_parts(body, ctype)
    if not boundary:
        return body, set(), 0, False
    found, images, changed, out = set(), 0, False, []
    for chunk in chunks:
        head, sep, content = chunk.partition(b"\r\n\r\n")
        if sep and re.search(rb"content-type:\s*image/", head, re.I):
            tail = b"\r\n" if content.endswith(b"\r\n") else b""
            raw = content[:-2] if tail else content
            res = redact_image(raw, policy)
            images += 1
            found |= set(res.categories)
            if res.changed:
                changed = True
                chunk = head + sep + res.data + tail
        out.append(chunk)
    return (b"--" + boundary).join(out), found, images, changed


# ---------- the main entry ----------

def user_email_of(user):
    """Proxy login name -> work email (C19). 'ravi' -> 'ravi@<GATEWAY_USER_DOMAIN>'."""
    if not user:
        return None
    user = str(user).strip().lower()
    if "@" not in user:
        user = f"{user}@{os.getenv('GATEWAY_USER_DOMAIN', 'company.test')}"
    return user if re.fullmatch(r"[^@\s]{1,100}@[^@\s]{1,99}", user) else None


def inspect(method: str, host: str, path: str, headers: dict, body: bytes,
            client_ip: str, policy: dict, catalog: dict, user: Optional[str] = None) -> Decision:
    d = _inspect(method, host, path, headers, body, client_ip, policy, catalog)
    email = user_email_of(user)
    if email:
        for event in d.events:
            if event["type"] != "agent_call":      # agents are machines, named by their SDK + IP
                event["user_email"] = email
    return d


def _inspect(method: str, host: str, path: str, headers: dict, body: bytes,
             client_ip: str, policy: dict, catalog: dict) -> Decision:
    kind, tool = classify(host, catalog)
    if kind == "other":
        return Decision()

    if kind == "unknown_ai":
        status = "unknown"
    elif kind == "api":
        status = api_status(tool, catalog, policy)
    else:
        status = tool_status(tool, catalog, policy)
    h = {k.lower(): v for k, v in headers.items()}
    ctype = h.get("content-type", "").lower()
    d = Decision()

    # a page load of an AI website = a visit (shadow AI discovery)
    if method == "GET" and kind in ("web", "unknown_ai") and "text/html" in h.get("accept", ""):
        d.events.append({"type": "visit", "ai_tool": tool,
                         "tool_status": status if status != "blocked" else "unapproved",
                         "needs_review": kind == "unknown_ai"})
        if status == "blocked":
            d.action, d.message = "block", f"{tool} is blocked by your company's AI policy."
        return d

    if method not in ("POST", "PUT", "PATCH") or not body or len(body) > MAX_BODY:
        if status == "blocked" and kind != "api":
            d.action, d.message = "block", f"{tool} is blocked by your company's AI policy."
        return d

    channel, categories, image_categories, new_body = "text", set(), set(), None

    if ctype.startswith("image/"):                                  # raw upload (ChatGPT)
        channel = "image"
        res = redact_image(body, policy)
        image_categories = set(res.categories)
        if res.changed:
            new_body = res.data
    elif "multipart/form-data" in ctype:
        new, found, images, changed = _rewrite_multipart(body, ctype, policy)
        if images:
            channel, image_categories = "image", found
            if changed:
                new_body = new
    elif "json" in ctype or body[:1] in (b"{", b"["):
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if data is not None:
            walk = _Walk(policy)
            walk.scan_all(data)
            categories = walk.categories
            hide = hidden_categories(categories, policy)
            rewritten = walk.rewrite(data, hide)
            image_categories = walk.image_categories
            if walk.images and not categories:
                channel = "image"
            if rewritten != data:
                new_body = json.dumps(rewritten, separators=(",", ":")).encode()
        if kind == "api":
            d.events.append({"type": "agent_call", "ai_tool": tool,
                             "agent": agent_name(headers, client_ip),
                             "model": model_of(host, path, data)})
    else:                                                            # form or plain text
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        if text is not None:
            r = scan(text)
            categories = set(r.categories)
            hide = hidden_categories(categories, policy)
            if hide:
                new_body = redact_text(text, r, hide).encode()

    all_found = sorted(categories | image_categories)
    # images: anything that should be redacted OR blocked is blacked out instead,
    # so a screenshot is never blocked just because it shows a key - it goes out clean.
    action = decide(sorted(categories), status, policy)
    if image_categories:
        # Screenshots: on an approved tool, anything that would be redacted OR blocked is
        # blacked out instead, so the image goes out clean rather than being refused.
        # On an unapproved/unknown/blocked tool the normal policy applies (usually block).
        img_action = decide(sorted(image_categories), status, policy)
        if status == "approved" and img_action == "block":
            img_action = "redact"
        if SEVERITY[img_action] > SEVERITY[action]:
            action = img_action

    if channel == "image" and new_body is not None and SEVERITY[action] < SEVERITY["redact"]:
        action = "redact"                # we changed the picture, so report it as redacted

    if action == "block":
        d.action = "block"
        d.message = (f"{tool} is blocked by your company's AI policy." if status == "blocked" else
                     f"Blocked: this request to {tool} contained {', '.join(all_found)}.")
    elif new_body is not None:
        d.action, d.body = "replace", new_body

    if kind == "api":
        call = d.events[0] if d.events else {"type": "agent_call", "ai_tool": tool,
                                             "agent": agent_name(headers, client_ip)}
        if not d.events:
            d.events.append(call)
        call.update({"categories": all_found, "action": REPORTED[action] if all_found or action == "block"
                     else "allowed", "channel": channel})
        call["sensitivity_score"] = _score(all_found)
        call = {k: v for k, v in call.items() if v is not None}
        d.events[0] = call
    elif all_found or action == "block":
        d.events.append({"type": "incident", "ai_tool": tool,
                         "tool_status": status if status in ("approved", "unapproved", "unknown") else "unapproved",
                         "categories": all_found, "sensitivity_score": _score(all_found),
                         "action": REPORTED[action], "channel": channel,
                         "needs_review": kind == "unknown_ai"})
    return d


def _score(categories):
    from detect import score
    return score(categories)
