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
VERSION = Field("unknown", max_length=32)


class Strict(BaseModel):
    """Unknown fields are rejected with 422 (e.g. a sneaky "prompt" field), not silently dropped."""
    model_config = ConfigDict(extra="forbid")


class RegisterIn(Strict):
    email: str = Field(min_length=3, max_length=200)
    extension_version: str = VERSION
    enroll_code: Optional[str] = Field(None, max_length=64)


class ExtensionItem(Strict):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)


class EventIn(Strict):
    type: Literal["incident", "visit", "ext_inventory"]
    ai_tool: Optional[str] = Field(None, max_length=253, pattern=DOMAIN_RE)
    tool_status: Optional[Literal["approved", "unapproved", "unknown"]] = None
    categories: list[str] = Field(default_factory=list, max_length=len(CATEGORIES))
    sensitivity_score: Optional[float] = Field(default=None, ge=0, le=1)
    action: Optional[Literal["allowed", "warned", "redacted", "blocked", "overridden"]] = None
    reason_code: Optional[Literal["business_need", "false_positive", "other"]] = None
    needs_review: bool = False
    extensions: list[ExtensionItem] = Field(default_factory=list, max_length=200)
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
