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
    status: Literal["scheduled", "awaiting_release", "released", "cancelled"] | None = None
    period: str | None = None
    # Trading Economics Revised is the original previous-period value before revision.
    revised_actual: str | None = None
    release_time_estimated: bool | None = None
    source_url: str | None = None
    source_updated_at: Rfc3339 | None = None
    summary_vi: str | None = None


class EconomicEventListOut(BaseModel):
    items: list[EconomicEventOut]
    freshness: Literal["disabled", "unavailable", "fresh", "stale"] = "disabled"
    last_synced_at: Rfc3339 | None = None
