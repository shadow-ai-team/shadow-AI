"""Shapes of request bodies (contract C7/C8). FastAPI rejects anything else with 422."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

CATEGORIES = {
    "AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC", "BANK_ACCOUNT", "PASSPORT_IN",
    "AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT", "PRIVATE_KEY",
    "HIGH_ENTROPY_SECRET", "SOURCE_CODE", "CONFIDENTIAL_MARKER",
}


class RegisterIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    extension_version: str = "unknown"
    enroll_code: Optional[str] = None


class ExtensionItem(BaseModel):
    id: str
    name: str


class EventIn(BaseModel):
    type: Literal["incident", "visit", "ext_inventory"]
    ai_tool: Optional[str] = None
    tool_status: Optional[Literal["approved", "unapproved", "unknown"]] = None
    categories: list[str] = []
    sensitivity_score: Optional[float] = Field(default=None, ge=0, le=1)
    action: Optional[Literal["allowed", "warned", "redacted", "blocked", "overridden"]] = None
    reason_code: Optional[Literal["business_need", "false_positive", "other"]] = None
    needs_review: bool = False
    extensions: list[ExtensionItem] = []
    extension_version: str = "unknown"
    timestamp: datetime
    nonce: str = Field(min_length=16, max_length=64)

    @field_validator("categories")
    @classmethod
    def known_categories(cls, value: list[str]) -> list[str]:
        unknown = set(value) - CATEGORIES
        if unknown:
            raise ValueError(f"unknown categories: {sorted(unknown)}")
        return sorted(set(value))


class HeartbeatIn(BaseModel):
    extension_version: str = "unknown"
    timestamp: datetime
    nonce: str = Field(min_length=16, max_length=64)
