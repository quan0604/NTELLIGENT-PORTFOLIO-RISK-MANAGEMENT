"""Lịch kinh tế (v3). Số thực tế chỉ được trả ra sau giờ công bố."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import EconomicCalendarSync, EconomicEvent
from app.market_data.catalog import DATA_DIR
from app.market_data.economic_provider import NormalizedEconomicEvent, convert_metric_unit
from app.schemas.economic import EconomicEventListOut, EconomicEventOut

FIXTURE = DATA_DIR / "economic_events_demo.json"
TRADING_ECONOMICS_POLL_SECONDS = 300.0


def record_snapshot(db: Session, *, provider: str, received_at: datetime) -> None:
    stmt = insert(EconomicCalendarSync).values(provider=provider, last_success_at=received_at)
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=[EconomicCalendarSync.provider],
            set_={"last_success_at": stmt.excluded.last_success_at},
            where=EconomicCalendarSync.last_success_at < stmt.excluded.last_success_at,
        )
    )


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
    """Tính trạng thái sự kiện thật.

    - Chỉ sang `released` khi đã đến giờ công bố (`release_at <= now`) VÀ có `actual` (0 là hợp lệ).
    - Nếu có `actual` trước `release_at`, vẫn giữ `scheduled` và ẩn số thực tế ở API.
    """
    if cancelled:
        return "cancelled"
    if release_at > now:
        return "scheduled"
    if actual is not None:
        return "released"
    return "awaiting_release"


def upsert_provider_events(
    db: Session,
    events: Sequence[NormalizedEconomicEvent],
    *,
    received_at: datetime,
) -> int:
    """Upsert sự kiện thật theo `(provider, provider_event_id)`.

    Quy tắc bảo toàn dữ liệu đã công bố:
    - Bản tin cũ hơn hoặc thiếu `source_updated_at` không được ghi đè bản đã có mốc thời gian.
    - Snapshot mới hơn nhưng `actual` rỗng không được âm thầm xóa `actual` đã công bố (chưa có tín hiệu
      rút số chính thức trong hợp đồng Trading Economics).
    - Chỉ cho phép hủy (`cancelled=True`) hoặc thay đổi `actual` đã công bố khi có `source_updated_at`
      mới hơn hẳn bản đang lưu.
    - Bản tin thiếu mốc thứ tự (`ordering_uncertain`, frame WS Trading Economics không có `LastUpdate`):
      chỉ được lưu tạm khi chưa có dữ liệu đã công bố/có mốc; trạng thái buộc `awaiting_release`
      để API ẩn `actual` cho tới khi snapshot có mốc đối soát xác nhận. Snapshot thiếu `actual`
      hoặc thiếu mốc không xác nhận bản tạm (không biến nó thành `released`); snapshot rỗng vẫn
      bảo toàn `actual` đã công bố thật. Xem `economic_sync`.
    """
    processed = 0
    for ev in events:
        existing = db.scalar(
            select(EconomicEvent).where(
                EconomicEvent.provider == ev.provider,
                EconomicEvent.provider_event_id == ev.provider_event_id,
            )
        )
        if existing is None:
            new_revised = ev.revised_actual
            if new_revised is not None and ev.revised_unit and ev.unit.strip():
                converted = convert_metric_unit(new_revised, ev.revised_unit, ev.unit)
                new_revised = converted
            status = (
                "awaiting_release"
                if ev.ordering_uncertain
                else _compute_real_status(
                    release_at=ev.release_at,
                    actual=ev.actual,
                    cancelled=ev.cancelled,
                    now=received_at,
                )
            )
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
                    revised_actual=new_revised,
                    period=ev.period,
                    status=status,
                    provider=ev.provider,
                    provider_event_id=ev.provider_event_id,
                    source_url=ev.source_url,
                    source_updated_at=ev.source_updated_at,
                    received_at=received_at,
                    release_time_estimated=ev.release_time_estimated,
                    is_simulated=False,
                )
            )
            processed += 1
            continue

        # Bỏ qua bản cập nhật cũ hoặc thiếu mốc thời gian nguồn khi bản lưu đã có mốc thời gian
        if existing.source_updated_at is not None:
            if ev.source_updated_at is None or ev.source_updated_at < existing.source_updated_at:
                processed += 1
                continue

        is_strictly_newer = ev.source_updated_at is not None and (
            existing.source_updated_at is None or ev.source_updated_at > existing.source_updated_at
        )

        # Không tự bỏ trạng thái cancelled nếu không có timestamp mới hơn
        if existing.status == "cancelled" and not ev.cancelled and not is_strictly_newer:
            processed += 1
            continue

        effective_cancelled = existing.status == "cancelled"
        if ev.cancelled:
            if is_strictly_newer or existing.actual is None:
                effective_cancelled = True
        elif is_strictly_newer:
            effective_cancelled = False

        effective_actual = existing.actual
        if effective_cancelled and ev.cancelled and is_strictly_newer and ev.actual is None:
            effective_actual = None
        elif ev.actual is not None:
            if existing.actual is None or is_strictly_newer:
                effective_actual = ev.actual
        # Nếu existing.actual != None và ev.actual is None (không phải hủy có bằng chứng mới hơn):
        # giữ nguyên existing.actual để không làm mất số đã công bố.

        effective_revised = (
            ev.revised_actual
            if ev.revised_actual is not None and (existing.revised_actual is None or is_strictly_newer)
            else existing.revised_actual
        )

        # Khi giữ nguyên actual đã công bố (snapshot mới hơn nhưng Actual rỗng), bảo toàn cả đơn vị,
        # kỳ dữ liệu và không cho Forecast/Previous lệch đơn vị/khác kỳ ghi đè gây sai lệch surprise.
        preserving_existing_actual = (
            existing.actual is not None
            and effective_actual == existing.actual
            and ev.actual is None
            and not (effective_cancelled and ev.cancelled and is_strictly_newer)
        )
        ev_unit = ev.unit.strip()
        existing_unit = existing.unit.strip()
        ev_period = ev.period.strip() if ev.period else None
        existing_period = existing.period.strip() if existing.period else None
        unit_mismatch = bool(ev_unit and existing_unit and ev_unit.lower() != existing_unit.lower())
        period_mismatch = bool(ev_period and existing_period and ev_period.lower() != existing_period.lower())

        if preserving_existing_actual:
            effective_unit = existing_unit or ev_unit
            effective_period = existing_period or ev_period
            if unit_mismatch or period_mismatch:
                effective_forecast = existing.forecast
                effective_previous = existing.previous
            else:
                effective_forecast = ev.forecast if ev.forecast is not None else existing.forecast
                effective_previous = ev.previous if ev.previous is not None else existing.previous
            if period_mismatch:
                effective_revised = existing.revised_actual
            elif ev.revised_actual is not None and (existing.revised_actual is None or is_strictly_newer):
                if ev.revised_unit and effective_unit:
                    converted = convert_metric_unit(ev.revised_actual, ev.revised_unit, effective_unit)
                    effective_revised = converted if converted is not None else existing.revised_actual
                else:
                    effective_revised = ev.revised_actual
        else:
            effective_unit = ev_unit or existing_unit
            effective_period = ev_period or existing_period
            effective_forecast = ev.forecast
            effective_previous = ev.previous
            if (
                effective_revised is not None
                and effective_revised == ev.revised_actual
                and ev.revised_unit
                and effective_unit
            ):
                converted = convert_metric_unit(ev.revised_actual, ev.revised_unit, effective_unit)
                if converted is not None:
                    effective_revised = converted
                elif existing.revised_actual is not None and existing_unit:
                    effective_revised = convert_metric_unit(existing.revised_actual, existing_unit, effective_unit)
                else:
                    effective_revised = None
            elif (
                effective_revised is not None
                and effective_revised == existing.revised_actual
                and existing_unit
                and effective_unit
                and existing_unit.lower() != effective_unit.lower()
            ):
                # Actual mới đổi đơn vị nhưng bỏ trống Revised: quy đổi số sửa đổi kỳ trước đang giữ
                # sang đơn vị mới, hoặc ẩn (None) nếu thiếu căn cứ quy đổi.
                effective_revised = convert_metric_unit(existing.revised_actual, existing_unit, effective_unit)

        # Bản lưu tạm từ frame WS thiếu mốc: snapshot thiếu `actual` hoặc thiếu mốc KHÔNG
        # được biến nó thành `released` chỉ vì snapshot có timestamp. Chỉ bằng chứng có mốc
        # kèm actual (hoặc hủy có mốc) mới xác nhận. Ngược lại bản ĐÃ công bố thật (có mốc)
        # giữ nguyên actual khi snapshot rỗng theo quy tắc bảo toàn ở trên.
        is_provisional_existing = (
            existing.status == "awaiting_release"
            and existing.source_updated_at is None
            and existing.actual is not None
        )
        confirmed_by_evidence = ev.source_updated_at is not None and (
            ev.actual is not None or effective_cancelled
        )
        keep_provisional = is_provisional_existing and not confirmed_by_evidence
        status = (
            "awaiting_release"
            if ev.ordering_uncertain or keep_provisional
            else _compute_real_status(
                release_at=ev.release_at,
                actual=effective_actual,
                cancelled=effective_cancelled,
                now=received_at,
            )
        )

        existing.code = ev.code
        existing.country = ev.country
        existing.title = ev.title
        existing.importance = ev.importance
        existing.unit = effective_unit
        existing.release_at = ev.release_at
        existing.previous = effective_previous
        existing.forecast = effective_forecast
        existing.actual = effective_actual
        existing.revised_actual = effective_revised
        existing.period = effective_period
        existing.status = status
        existing.source_url = ev.source_url or existing.source_url
        if ev.release_time_estimated is not None:
            existing.release_time_estimated = ev.release_time_estimated
        # Snapshot chưa xác nhận bản tạm thì không tiến mốc nguồn: giữ dấu provisional
        # (ts None) để snapshot có actual sau này vẫn là bằng chứng mới hơn hẳn.
        if ev.source_updated_at is not None and not keep_provisional:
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
        # Bản lưu tạm từ frame WS thiếu LastUpdate: trạng thái awaiting kèm `actual` chỉ xảy
        # ra ở bản tạm chưa được snapshot xác nhận. Trước giờ công bố vẫn là `scheduled`
        # (ẩn actual, không tóm tắt); từ đúng `release_at` trở đi chuyển `awaiting_release`
        # và tiếp tục ẩn actual cho tới khi snapshot có actual+mốc xác nhận (upsert chuyển released).
        if row.status == "awaiting_release" and row.actual is not None and row.release_at <= now:
            status = "awaiting_release"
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
        revised_actual=_text(row.revised_actual) if (row.is_simulated or released) else None,
        source_url=row.source_url,
        source_updated_at=row.source_updated_at,
        release_time_estimated=row.release_time_estimated,
        summary_vi=None,
    )
    if not row.is_simulated:
        from app.services.economic_summary import summarize_economic_release

        out = out.model_copy(update={"summary_vi": summarize_economic_release(out)})
    return out


def list_configured_events(
    db: Session,
    settings: Settings,
    *,
    now: datetime,
    days_back: int,
    days_ahead: int,
    min_importance: int,
) -> EconomicEventListOut:
    provider = settings.usd_calendar_provider
    return list_events(
        db,
        now=now,
        days_back=days_back,
        days_ahead=days_ahead,
        min_importance=min_importance,
        usd_calendar_live=settings.usd_calendar_live,
        provider=provider,
        poll_seconds=settings.fred_poll_seconds if provider == "fred" else TRADING_ECONOMICS_POLL_SECONDS,
    )


def list_events(
    db: Session,
    *,
    now: datetime,
    days_back: int,
    days_ahead: int,
    min_importance: int,
    usd_calendar_live: bool = False,
    provider: str | None = None,
    poll_seconds: float = TRADING_ECONOMICS_POLL_SECONDS,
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
    if usd_calendar_live and provider is not None:
        conditions.append(EconomicEvent.provider == provider)
    query = select(EconomicEvent).where(*conditions).order_by(EconomicEvent.release_at, EconomicEvent.id)
    items = [_out(row, now) for row in db.scalars(query)]
    if not usd_calendar_live:
        return EconomicEventListOut(items=items)

    sync = db.get(EconomicCalendarSync, provider) if provider is not None else None
    if sync is None:
        return EconomicEventListOut(items=items, freshness="unavailable")
    stale = now - sync.last_success_at > timedelta(seconds=2 * poll_seconds)
    return EconomicEventListOut(
        items=items, freshness="stale" if stale else "fresh", last_synced_at=sync.last_success_at
    )
