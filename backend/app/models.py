"""Database tables (contract C7/C8). Each class = one table, each field = one column."""
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Device(SQLModel, table=True):
    """One row per laptop that registered the extension."""
    device_id: str = Field(primary_key=True)          # "dev-1a2b3c4d"
    user_id: str = Field(index=True)                  # HMAC of the email, never the email
    device_key: str                                   # secret used to sign events (Day 4)
    registered_at: datetime
    last_seen: Optional[datetime] = None              # updated by events and heartbeats
    extension_version: str = "unknown"
    kind: str = "extension"                           # v2: extension | desktop | gateway


class Event(SQLModel, table=True):
    """One row per incident, visit or extension-inventory event. Never prompt text."""
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(index=True)
    user_id: str = Field(index=True)
    type: str = Field(index=True)                     # incident | visit | ext_inventory
    ai_tool: Optional[str] = Field(default=None, index=True)
    tool_status: Optional[str] = None                 # approved | unapproved | unknown
    categories: str = "[]"                            # JSON list, e.g. '["PAN","AWS_KEY"]'
    sensitivity_score: Optional[float] = None
    action: Optional[str] = None                      # allowed | warned | redacted | blocked | overridden
    reason_code: Optional[str] = None                 # business_need | false_positive | other
    needs_review: bool = False
    extension_version: str = "unknown"
    surface: str = "browser"                          # v2: browser | gateway
    channel: Optional[str] = None                     # v2: text | image (screenshot, via OCR)
    agent: Optional[str] = Field(default=None, index=True)  # v2: which AI agent (agent_call)
    model: Optional[str] = None                       # v2: which model it called
    timestamp: datetime = Field(index=True)           # when it happened (from the device)
    received_at: datetime                             # when the server got it


class UsedNonce(SQLModel, table=True):
    """Every nonce we have seen. A repeat means a replayed event -> reject (409)."""
    nonce: str = Field(primary_key=True)
    device_id: str
    seen_at: datetime


class AuditEntry(SQLModel, table=True):
    """Hash chain over accepted events. Filled from Day 7."""
    id: Optional[int] = Field(default=None, primary_key=True)
    event_id: int = Field(index=True)
    prev_hash: str
    entry_hash: str


class ExtensionSeen(SQLModel, table=True):
    """AI-related browser extensions found on each device."""
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(index=True)
    ext_id: str
    name: str
    last_reported: datetime


class Setting(SQLModel, table=True):
    """v2 (C17): admin-controlled settings, stored as JSON under a key ("policy")."""
    key: str = Field(primary_key=True)
    value: str                                        # JSON
    updated_at: datetime


class DesktopAppSeen(SQLModel, table=True):
    """v2 (C11): desktop AI apps on each device (replaced by each app_inventory)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(index=True)
    app_id: str
    name: str
    running: bool = False
    seen_at: datetime


class LocalAgentSeen(SQLModel, table=True):
    """v2 (C11): local AI agents (MCP servers, local models) on each device."""
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(index=True)
    source: str
    kind: str
    name: str
    command: str
    seen_at: datetime


class CloudAgent(SQLModel, table=True):
    """v2 (C12): an AI agent found in AWS / Azure / GCP. Lists are stored as JSON text."""
    id: str = Field(primary_key=True)
    cloud: str = Field(index=True)
    account: str
    region: str
    name: str
    kind: str
    identity: str
    model: Optional[str] = None
    permissions: str = "{}"
    data_access: str = "[]"
    findings: str = "[]"
    owner: Optional[str] = None
    last_seen: str = ""
    risk: int = Field(default=1, index=True)
    risk_reasons: str = "[]"
