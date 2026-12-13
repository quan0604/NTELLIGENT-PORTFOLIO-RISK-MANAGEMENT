"""Hợp đồng trợ lý AI (V2B4 · E9): tóm tắt, tin, phản hồi, hạn mức và cờ bật trợ lý."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool


class AiSummaryOut(BaseModel):
    id: str
    portfolio_id: str
    kind: Literal["portfolio", "news"]
    as_of: date
    model: str
    prompt_version: str
    output: dict[str, Any]
    guard_status: Literal["ok", "filtered", "failed"]
    cached: bool
    disclaimer: str
    is_simulated: bool


class AiNewsOut(BaseModel):
    portfolio_id: str
    as_of: date
    items: list[dict[str, Any]]


class AiFeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary_id: str = Field(min_length=1, max_length=64)
    rating: Literal["up", "down"]
    reason: str | None = Field(default=None, max_length=300)


class AiFeedbackOut(BaseModel):
    summary_id: str
    rating: Literal["up", "down"]
    accepted: bool


class AiUsageOut(BaseModel):
    usage_date: date
    used: int = Field(ge=0)
    limit: int = Field(ge=1)
    remaining: int = Field(ge=0)


class AssistantSettingsOut(BaseModel):
    assistant_enabled: bool
    assistant_enabled_at: datetime | None
    notify_email: bool
    notify_in_app: bool


class AssistantSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assistant_enabled: StrictBool = Field(default=None)  # type: ignore[assignment]
    notify_email: StrictBool = Field(default=None)  # type: ignore[assignment]
    notify_in_app: StrictBool = Field(default=None)  # type: ignore[assignment]
