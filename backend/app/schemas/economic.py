"""Schema lịch kinh tế (v3). `actual`, `released` và `surprise` được tính ở máy chủ theo giờ công bố."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Rfc3339


class EconomicEventOut(BaseModel):
    id: str
    release_at: Rfc3339
    country: str
    title: str
    importance: int
    unit: str
    previous: str | None
    forecast: str | None
    actual: str | None
    released: bool
    surprise: Literal["above", "below", "inline"] | None
    is_simulated: bool


class EconomicEventListOut(BaseModel):
    items: list[EconomicEventOut]
