"""Lịch kinh tế (v3). Số thực tế chỉ được trả ra sau giờ công bố."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import EconomicEvent
from app.market_data.catalog import DATA_DIR
from app.market_data.economic_provider import NormalizedEconomicEvent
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


def _compute_real_status(
    *, release_at: datetime, actual: Decimal | None, cancelled: bool, now: datetime
) -> str:
    if cancelled:
        return "cancelled"
    if actual is not None:
        return "released"
    if release_at <= now:
        return "awaiting_release"
    return "scheduled"


def upsert_provider_events(
    db: Session,
    events: Sequence[NormalizedEconomicEvent],
    *,
    received_at: datetime,
) -> int:
    """Upsert sự kiện thật theo `(provider, provider_event_id)`. Không ghi đè lùi nếu bản đến cũ hơn."""
    processed = 0
    for ev in events:
        existing = db.scalar(
            select(EconomicEvent).where(
                EconomicEvent.provider == ev.provider,
                EconomicEvent.provider_event_id == ev.provider_event_id,
            )
        )
        status = _compute_real_status(
            release_at=ev.release_at,
            actual=ev.actual,
            cancelled=ev.cancelled,
            now=received_at,
        )
        if existing is None:
            db.add(
                EconomicEvent(
                    code=ev.code,
                    country=ev.country,
                    title=ev.title,
                    importance=ev.importance,
                    unit=ev.unit,
                    release_at=ev.release_at,
                    previous=ev.previous,
                    forecast=ev.forecast,
                    actual=ev.actual,
                    revised_actual=ev.revised_actual,
                    period=ev.period,
                    status=status,
                    provider=ev.provider,
                    provider_event_id=ev.provider_event_id,
                    source_url=ev.source_url,
                    source_updated_at=ev.source_updated_at,
                    received_at=received_at,
                    is_simulated=False,
                )
            )
            processed += 1
            continue

        # Bỏ qua bản cập nhật cũ, thiếu mốc thời gian nguồn, hoặc bản rỗng làm lùi sự kiện đã có actual
        if existing.source_updated_at is not None:
            if ev.source_updated_at is None or ev.source_updated_at < existing.source_updated_at:
                processed += 1
                continue
        if (
            existing.actual is not None
            and ev.actual is None
            and not ev.cancelled
            and (ev.source_updated_at is None or ev.source_updated_at == existing.source_updated_at)
        ):
            processed += 1
            continue

        existing.code = ev.code
        existing.country = ev.country
        existing.title = ev.title
        existing.importance = ev.importance
        existing.unit = ev.unit
        existing.release_at = ev.release_at
        existing.previous = ev.previous
        existing.forecast = ev.forecast
        existing.actual = ev.actual
        existing.revised_actual = ev.revised_actual
        existing.period = ev.period
        existing.status = status
        existing.source_url = ev.source_url
        existing.source_updated_at = ev.source_updated_at
        existing.received_at = received_at
        existing.is_simulated = False
        processed += 1
    db.flush()
    return processed


def _out(row: EconomicEvent, now: datetime) -> EconomicEventOut:
    if row.is_simulated:
        released = row.release_at <= now
        actual = row.actual if released else None
        status = None
    else:
        status = _compute_real_status(
            release_at=row.release_at,
            actual=row.actual,
            cancelled=row.status == "cancelled",
            now=now,
        )
        released = status == "released"
        actual = row.actual if released else None

    surprise = None
    if actual is not None and row.forecast is not None:
        surprise = "above" if actual > row.forecast else "below" if actual < row.forecast else "inline"
    out = EconomicEventOut(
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
        status=status,  # type: ignore[arg-type]
        period=row.period,
        revised_actual=_text(row.revised_actual),
        source_url=row.source_url,
        source_updated_at=row.source_updated_at,
        summary_vi=None,
    )
    if not row.is_simulated:
        from app.services.economic_summary import summarize_economic_release

        out = out.model_copy(update={"summary_vi": summarize_economic_release(out)})
    return out


def list_events(
    db: Session,
    *,
    now: datetime,
    days_back: int,
    days_ahead: int,
    min_importance: int,
    usd_calendar_live: bool = False,
) -> EconomicEventListOut:
    effective_min_importance = max(2, min_importance) if usd_calendar_live else min_importance
    conditions = [
        EconomicEvent.release_at >= now - timedelta(days=days_back),
        EconomicEvent.release_at <= now + timedelta(days=days_ahead),
        EconomicEvent.importance >= effective_min_importance,
        EconomicEvent.is_simulated.is_(not usd_calendar_live),
    ]
    if usd_calendar_live:
        conditions.append(EconomicEvent.country == "US")
    query = select(EconomicEvent).where(*conditions).order_by(EconomicEvent.release_at, EconomicEvent.id)
    return EconomicEventListOut(items=[_out(row, now) for row in db.scalars(query)])
