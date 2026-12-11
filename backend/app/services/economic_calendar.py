"""Lịch kinh tế (v3). Số thực tế chỉ được trả ra sau giờ công bố."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import EconomicEvent
from app.market_data.catalog import DATA_DIR
from app.schemas.economic import EconomicEventListOut, EconomicEventOut

FIXTURE = DATA_DIR / "economic_events_demo.json"


def seed_economic_events(db: Session, *, now: datetime) -> int:
    """Thay toàn bộ sự kiện mô phỏng bằng bộ mẫu; giờ công bố tính từ phút của `now`. Chỉ flush, không commit.

    Sự kiện thật (is_simulated = false) không bị xóa. Chạy lại không nhân đôi vì bộ mẫu cũ bị thay trước.
    """
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))["events"]
    db.execute(delete(EconomicEvent).where(EconomicEvent.is_simulated.is_(True)))
    base = now.replace(second=0, microsecond=0)
    for row in rows:
        db.add(
            EconomicEvent(
                code=row["code"],
                country=row["country"],
                title=row["title"],
                importance=row["importance"],
                unit=row["unit"],
                release_at=base + timedelta(minutes=row["offset_minutes"]),
                previous=Decimal(row["previous"]),
                forecast=Decimal(row["forecast"]),
                actual=Decimal(row["actual"]),
                is_simulated=True,
            )
        )
    db.flush()
    return len(rows)


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value.normalize(), "f")


def _out(row: EconomicEvent, now: datetime) -> EconomicEventOut:
    released = row.release_at <= now
    actual = row.actual if released else None
    surprise = None
    if actual is not None and row.forecast is not None:
        surprise = "above" if actual > row.forecast else "below" if actual < row.forecast else "inline"
    return EconomicEventOut(
        id=str(row.id),
        release_at=row.release_at,
        country=row.country,
        title=row.title,
        importance=row.importance,
        unit=row.unit,
        previous=_text(row.previous),
        forecast=_text(row.forecast),
        actual=_text(actual),
        released=released,
        surprise=surprise,
        is_simulated=row.is_simulated,
    )


def list_events(
    db: Session, *, now: datetime, days_back: int, days_ahead: int, min_importance: int
) -> EconomicEventListOut:
    query = (
        select(EconomicEvent)
        .where(
            EconomicEvent.release_at >= now - timedelta(days=days_back),
            EconomicEvent.release_at <= now + timedelta(days=days_ahead),
            EconomicEvent.importance >= min_importance,
        )
        .order_by(EconomicEvent.release_at, EconomicEvent.id)
    )
    return EconomicEventListOut(items=[_out(row, now) for row in db.scalars(query)])
