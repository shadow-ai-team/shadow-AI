"""Shapes of request bodies (contract C7/C8). FastAPI rejects anything else with 422."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

CATEGORIES = {
    "AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC", "BANK_ACCOUNT", "PASSPORT_IN",
    "AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT", "PRIVATE_KEY",
    "HIGH_ENTROPY_SECRET", "SOURCE_CODE", "CONFIDENTIAL_MARKER",
}


# A domain name such as "chatgpt.com" or "chat.mistral.ai": lower-case labels, a dot, a TLD.
DOMAIN_RE = r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
# ai_tool: a domain (browser, gateway) or "desktop:<app id>" (desktop agent, C11)
AI_TOOL_RE = r"^(?:desktop:[a-z0-9][a-z0-9-]{0,39}|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})$"
VERSION = Field("unknown", max_length=32)


class Strict(BaseModel):
    """Unknown fields are rejected with 422 (e.g. a sneaky "prompt" field), not silently dropped."""
    model_config = ConfigDict(extra="forbid")


class RegisterIn(Strict):
    email: str = Field(min_length=3, max_length=200)
    extension_version: str = VERSION
    enroll_code: Optional[str] = Field(None, max_length=64)
    # v2 (C19): a gateway registers as kind "gateway" and must prove it with GATEWAY_CODE
    kind: Literal["extension", "desktop", "gateway"] = "extension"
    gateway_code: Optional[str] = Field(None, max_length=128)


class ExtensionItem(Strict):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)


class AppItem(Strict):
    """A desktop AI app found running/installed (C11 b)."""
    id: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(min_length=1, max_length=80)
    running: bool = False


class AgentItem(Strict):
    """A local AI agent: MCP server or local model (C11 c). NEVER args, env, paths or tokens:
    MCP configs often hold API keys, so only the base command name is allowed (no spaces)."""
    source: Literal["claude_desktop_mcp", "cursor_mcp", "vscode_mcp", "ollama", "lmstudio"]
    kind: Literal["mcp_server", "local_model"]
    name: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._:@/ -]+$")
    command: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._:\-/]+$")


class EventIn(Strict):
    type: Literal["incident", "visit", "ext_inventory", "agent_call",
                  "app_inventory", "agent_inventory"]
    # v2 (C16): where the event was caught. The gateway sends "gateway";
    # channel says whether the data was in typed text or inside an image (OCR).
    surface: Literal["browser", "gateway", "desktop"] = "browser"
    channel: Optional[Literal["text", "image", "clipboard"]] = None
    # v2 (C18): AI agents seen at the gateway calling AI APIs (no prompt text, ever)
    agent: Optional[str] = Field(None, max_length=80, pattern=r"^[A-Za-z0-9._:@ /()\-]+$")
    model: Optional[str] = Field(None, max_length=80, pattern=r"^[A-Za-z0-9._:/\-]+$")
    # v2 (C19): the person behind a gateway request (from the proxy login). Only a
    # registered GATEWAY may send it; the backend turns it into the keyed user id at once
    # and never stores the email.
    user_email: Optional[str] = Field(None, min_length=3, max_length=200, pattern=r"^[^@\s]+@[^@\s]+$")
    ai_tool: Optional[str] = Field(None, max_length=253, pattern=AI_TOOL_RE)
    tool_status: Optional[Literal["approved", "unapproved", "unknown"]] = None
    categories: list[str] = Field(default_factory=list, max_length=len(CATEGORIES))
    sensitivity_score: Optional[float] = Field(default=None, ge=0, le=1)
    action: Optional[Literal["allowed", "warned", "redacted", "blocked", "overridden"]] = None
    reason_code: Optional[Literal["business_need", "false_positive", "other"]] = None
    needs_review: bool = False
    extensions: list[ExtensionItem] = Field(default_factory=list, max_length=200)
    apps: list["AppItem"] = Field(default_factory=list, max_length=50)        # C11 b
    agents: list["AgentItem"] = Field(default_factory=list, max_length=100)   # C11 c
    extension_version: str = VERSION
    timestamp: datetime
    nonce: str = Field(min_length=16, max_length=64)

    @field_validator("categories")
    @classmethod
    def known_categories(cls, value: list[str]) -> list[str]:
        unknown = set(value) - CATEGORIES
        if unknown:
            raise ValueError(f"unknown categories: {sorted(unknown)}")
        return sorted(set(value))


class HeartbeatIn(Strict):
    extension_version: str = VERSION
    timestamp: datetime
    nonce: str = Field(min_length=16, max_length=64)


# ---------- v2 (C17): settings, changed by the admin only ----------

ACTIONS = Literal["allow", "warn", "redact", "block"]
TOOL_STATUS = Literal["approved", "unapproved", "blocked"]


class SettingsIn(Strict):
    """What the admin may change. Anything else -> 422."""
    rules: dict[str, ACTIONS] = Field(default_factory=dict, max_length=len(CATEGORIES))
    unapproved_tool_with_any_sensitive: ACTIONS = "block"
    tool_status: dict[str, TOOL_STATUS] = Field(default_factory=dict, max_length=300)

    @field_validator("rules")
    @classmethod
    def known_rule_categories(cls, value: dict) -> dict:
        unknown = set(value) - CATEGORIES
        if unknown:
            raise ValueError(f"unknown categories: {sorted(unknown)}")
        return value

    @field_validator("tool_status")
    @classmethod
    def domains_only(cls, value: dict) -> dict:
        import re
        bad = [d for d in value if len(d) > 253 or not re.match(DOMAIN_RE, d)]
        if bad:
            raise ValueError(f"not domain names: {bad[:3]}")
        return value


class CloudScanIn(Strict):
    """POST /cloud/scan (admin only, C13)."""
    mode: Literal["fixtures", "live"] = "fixtures"
    clouds: list[Literal["aws", "azure", "gcp"]] = Field(default_factory=lambda: ["aws", "azure", "gcp"],
                                                          min_length=1, max_length=3)
