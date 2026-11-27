"""Schema của quy tắc cảnh báo, sự kiện và thông báo (V2B3 · E5). Khớp openapi.yaml; ngưỡng là chuỗi thập phân."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class AlertRuleCreateIn(BaseModel):
    """Chỉ các trường gửi lên mới được dùng (`exclude_unset`), nên mặc định nằm trong dịch vụ."""

    model_config = ConfigDict(extra="forbid")

    kind: str
    threshold: str
    channels: list[str]
    window_days: int | None = None
    portfolio_id: str | None = None
    asset_id: str | None = None
    cooldown_hours: int = 24
    enabled: bool = True


class AlertRuleUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: str | None = None
    channels: list[str] | None = None
    is_active: bool | None = None
    cooldown_hours: int | None = None
    enabled: bool | None = None


class AlertRuleOut(BaseModel):
    id: str
    kind: str
    threshold: str
    window_days: int | None
    channels: list[str]
    cooldown_hours: int
    portfolio_id: str | None
    asset_id: str | None
    enabled: bool


class AlertRuleListOut(BaseModel):
    items: list[AlertRuleOut]


class AlertEventOut(BaseModel):
    id: str
    rule_id: str
    session_date: date | None
    observed_value: str | None
    status: str
    dedupe_key: str
    created_at: datetime
    fired_at: datetime
    value: str | None
    threshold: str
    delivery: str | None


class AlertEventListOut(BaseModel):
    items: list[AlertEventOut]


class NotificationOut(BaseModel):
    id: str
    kind: str
    title: str
    body: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int
