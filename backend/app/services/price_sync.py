"""Đồng bộ giá Twelve Data qua API admin (T11-2): POST /admin/price-sync và GET /admin/price-sync-runs.

Thứ tự kiểm tra của POST (khớp openapi.yaml): phiên và CSRF, quyền admin (ở router), tham số (422), đang chạy (409),
cấu hình nhà cung cấp (503). Lỗi 503 không tạo lượt chạy.

Một lượt tại một thời điểm: khóa tư vấn PostgreSQL (pg_advisory_xact_lock) giữ trong lúc kiểm tra lượt đang chạy và
ghi lượt mới, nên hai yêu cầu đồng thời không cùng tạo lượt. Lượt running đã quá 30 phút kể từ started_at được chuyển
sang failed trước khi kiểm tra, rồi yêu cầu mới được chấp nhận.

Lượt được commit ở trạng thái running trước khi gọi nhà cung cấp, nên yêu cầu khác đồng thời sẽ thấy running và nhận 409.
Phản hồi 202 là ảnh chụp lượt lúc được nhận; trạng thái cuối xem GET.

Chạy lượt tách làm ba pha, để không giữ giao dịch hay khóa hàng trong lúc chờ nhà cung cấp:
1. Đọc kế hoạch (nhóm khoảng), rồi commit để kết thúc giao dịch đọc.
2. Tải và chuẩn hóa giá cho mọi nhóm, không ghi gì vào bảng giá.
3. Mở giao dịch ghi: khóa dòng lượt, chỉ ghi khi lượt còn running; số lượng ghi lấy từ PostgreSQL; chốt trạng thái
   và finished_at trong cùng giao dịch. Nếu lượt đã bị đánh dấu failed (treo), bỏ kết quả nhận muộn và không ghi gì.

Khoảng ngày mặc định theo từng mã (khi start và end đều bỏ qua):
- end: phiên XNYS gần nhất trước hôm nay theo giờ New York, cùng quy tắc với GET /prices/status.
- start: phiên XNYS đầu tiên sau phiên có giá mới nhất của mã. Mã chưa có giá: phiên đầu tiên từ một năm trước end.
- start sau end: mã đã đủ giá, không gọi nhà cung cấp.
Các mã cùng khoảng được gộp vào một lần gọi adapter; kết quả các lần gộp thành một lượt.
"""

from __future__ import annotations

import logging
import time
import uuid
from bisect import bisect_left
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, PriceHistory, PriceSyncRun
from app.market_data.calendar import XNYSCalendar
from app.market_data.catalog import Asset as CatalogAsset
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.types import UpsertCounts
from app.market_data.twelvedata import (
    HttpTransport,
    TwelveDataConfigurationError,
    TwelveDataSettings,
    TwelveDataSyncOutcome,
    sync_twelvedata_prices,
)
from app.schemas.price_sync import PriceSyncRequest, PriceSyncRunOut
from app.services import audit
from app.services.calendar import CalendarRangeError, new_york_today, xnys_sessions_through

logger = logging.getLogger("app.price_sync")

SOURCE = "twelvedata"
TRIGGER_API = "manual_api"
MAX_SYMBOLS = 50
EARLIEST_START = date(2015, 1, 1)
STALE_AFTER = timedelta(minutes=30)
# Khóa tư vấn cố định của lượt đồng bộ giá. Chỉ dùng trong giao dịch POST, nên không xung đột với khóa khác.
PRICE_SYNC_LOCK_KEY = 731_100_201

VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
AMBIGUOUS_SYMBOL_MESSAGE = "Mã có ở nhiều sàn đang hoạt động. Đồng bộ theo mã không chọn được sàn."
CONFLICT_MESSAGE = "Đang có một lần đồng bộ giá chạy. Chờ hoàn tất rồi thử lại."
NOT_CONFIGURED_MESSAGE = "Chưa cấu hình nhà cung cấp giá. Liên hệ quản trị hệ thống."
STALE_ERROR = "Lần chạy bị treo quá 30 phút và được đánh dấu thất bại khi có yêu cầu đồng bộ mới."

# Nhãn tiếng Việt cho mã lỗi dòng của adapter, dùng trong last_error.
ISSUE_LABELS: dict[str, str] = {
    "too_many_decimals": "giá có nhiều hơn 8 chữ số thập phân",
    "non_finite_close": "giá không hữu hạn",
    "non_positive_close": "giá không dương",
    "invalid_close": "giá không hợp lệ",
    "duplicate_price_key": "trùng khóa mã và ngày trong phản hồi",
    "not_xnys_session": "ngày không phải phiên XNYS",
    "calendar_out_of_coverage": "ngày ngoài phạm vi lịch",
}


@dataclass(frozen=True, slots=True)
class ProviderHooks:
    """Kênh gọi nhà cung cấp. Mặc định dùng HTTP thật. Test thay transport và sleeper bằng bản mô phỏng."""

    transport: HttpTransport | None = None
    sleeper: Callable[[float], None] = time.sleep


@dataclass(frozen=True, slots=True)
class ValidatedRequest:
    symbols: tuple[str, ...]
    start: date | None
    end: date | None


@dataclass(frozen=True, slots=True)
class StartedRun:
    run_id: uuid.UUID
    snapshot: PriceSyncRunOut
    settings: TwelveDataSettings
    request: ValidatedRequest
    triggered_by: uuid.UUID


def twelve_data_settings_from(settings: Settings) -> TwelveDataSettings:
    """Khóa chỉ lấy từ cấu hình phía server (TWELVE_DATA_API_KEY). Trống thì báo cấu hình thiếu, không tạo lượt."""
    key = settings.twelve_data_api_key.get_secret_value().strip()
    if not key:
        raise TwelveDataConfigurationError("TWELVE_DATA_API_KEY is not configured.")
    return TwelveDataSettings(api_key=key)


# ---------------------------------------------------------------- lịch và ngày


def expected_session_date(now: datetime) -> date:
    """Phiên XNYS gần nhất trước hôm nay theo giờ New York. Cùng quy tắc với analytics.price_status."""
    today = new_york_today(now)
    sessions = xnys_sessions_through(today - timedelta(days=1), now)
    return sessions[-1] if sessions else today


def _calendar_through(end: date, now: datetime) -> XNYSCalendar | None:
    """Lịch XNYS từ EARLIEST_START đến end, lấy từ lịch thật của T08. None nếu không có phiên nào."""
    try:
        sessions = xnys_sessions_through(end, now)
    except CalendarRangeError:
        raise ApiError(
            422, "validation_error", VALIDATION_MESSAGE,
            details=[field_detail("end", "out_of_range", "Ngày nằm ngoài khoảng lịch phiên.")],
        ) from None
    if not sessions:
        return None
    return XNYSCalendar(coverage_start=EARLIEST_START, coverage_end=end, sessions=frozenset(sessions))


def _one_year_before(day: date) -> date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29/02 của năm không nhuận
        return day.replace(year=day.year - 1, day=28)


def _parse_day(raw: str, field: str, details: list[dict[str, str]]) -> date | None:
    parsed: date | None = None
    if len(raw) == 10:
        try:
            candidate = date.fromisoformat(raw)
            if candidate.isoformat() == raw:
                parsed = candidate
        except ValueError:
            parsed = None
    if parsed is None:
        details.append(field_detail(field, "invalid_format", "Ngày phải có dạng YYYY-MM-DD."))
    return parsed


# ---------------------------------------------------------------- kiểm tra đầu vào


def validate_request(db: Session, body: PriceSyncRequest, *, now: datetime) -> ValidatedRequest:
    """Kiểm tra tham số (422). Lỗi nhiều trường được gộp vào một phản hồi, mỗi trường một dòng `details`."""
    details: list[dict[str, str]] = []
    listings: dict[str, int] = {}
    for symbol in db.scalars(select(Asset.symbol).where(Asset.is_active.is_(True))).all():
        listings[symbol] = listings.get(symbol, 0) + 1
    active = set(listings)

    symbols = _validate_symbols(body.symbols, active, details)
    # Đồng bộ theo symbol, hợp đồng không cho chọn sàn. Mã có ở nhiều sàn đang hoạt động bị từ chối trước khi tạo lượt
    # (ambiguous_symbol), thay vì lỗi ghi giữa chừng khi repository không chọn được tài sản.
    ambiguous = [symbol for symbol in symbols if listings[symbol] > 1]
    if ambiguous and not details:
        raise ApiError(
            422,
            "ambiguous_symbol",
            AMBIGUOUS_SYMBOL_MESSAGE,
            details=[
                field_detail(
                    "symbols",
                    "ambiguous_symbol",
                    f"Mã {symbol} có ở {listings[symbol]} sàn đang hoạt động; đồng bộ giá theo mã không chọn được sàn. Bỏ mã này khỏi yêu cầu.",
                )
                for symbol in ambiguous
            ],
        )

    start: date | None = None
    end: date | None = None
    if (body.start is None) != (body.end is None):
        missing = "end" if body.start is not None else "start"
        details.append(field_detail(missing, "required", "Cần cả start và end, hoặc bỏ cả hai để dùng khoảng mặc định."))
    elif body.start is not None and body.end is not None:
        start = _parse_day(body.start, "start", details)
        end = _parse_day(body.end, "end", details)
        if start is not None and end is not None:
            today = new_york_today(now)
            if start < EARLIEST_START:
                details.append(field_detail("start", "out_of_range", "start không được trước 2015-01-01."))
            if end > today:
                details.append(field_detail("end", "in_future", "Ngày kết thúc không được sau hôm nay theo giờ New York."))
            if start > end:
                details.append(field_detail("start", "out_of_range", "start không được sau end."))
            if not details:
                calendar = _calendar_through(end, now)
                for field, requested in (("start", start), ("end", end)):
                    issue = calendar.issue_for(requested) if calendar is not None else "not_xnys_session"
                    if issue:
                        details.append(field_detail(field, issue, "Ngày không phải phiên XNYS trong lịch."))

    if details:
        raise ApiError(422, "validation_error", VALIDATION_MESSAGE, details=details)
    return ValidatedRequest(symbols=symbols, start=start, end=end)


def _validate_symbols(raw: list[str] | None, active: set[str], details: list[dict[str, str]]) -> tuple[str, ...]:
    if not raw:
        return tuple(sorted(active))
    if len(raw) > MAX_SYMBOLS:
        details.append(field_detail("symbols", "out_of_range", f"Tối đa {MAX_SYMBOLS} mã mỗi lần."))
        return ()
    normalized = [item.strip().upper() for item in raw]
    seen: set[str] = set()
    result: list[str] = []
    for symbol in normalized:
        if symbol in seen:
            details.append(field_detail("symbols", "duplicate", f"Mã trùng trong danh sách: {symbol}."))
            continue
        seen.add(symbol)
        if symbol not in active:
            details.append(field_detail("symbols", "unknown_symbol", f"Mã {symbol} không có trong danh mục."))
            continue
        result.append(symbol)
    return tuple(result)


# ---------------------------------------------------------------- khóa, lượt đang chạy, 409 và 503


def to_out(run: PriceSyncRun) -> PriceSyncRunOut:
    return PriceSyncRunOut(
        id=str(run.id),
        trigger=run.trigger,
        source=run.source,
        status=run.status,
        started_at=_utc_z(run.started_at),
        finished_at=_utc_z(run.finished_at) if run.finished_at is not None else None,
        requested_start=run.requested_start.isoformat() if run.requested_start is not None else None,
        requested_end=run.requested_end.isoformat() if run.requested_end is not None else None,
        symbols_requested=run.symbols_requested,
        records_upserted=run.records_upserted,
        records_rejected=run.records_rejected,
        missing=[{"symbol": item["symbol"], "date": item["date"]} for item in (run.missing or [])],
        last_error=run.last_error,
    )


def _utc_z(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def start_run(
    db: Session,
    *,
    request: ValidatedRequest,
    triggered_by: uuid.UUID,
    now: datetime,
    load_settings: Callable[[], TwelveDataSettings],
) -> StartedRun:
    """Khóa, đánh dấu lượt treo, kiểm tra 409 và 503, rồi ghi một dòng running và commit."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": PRICE_SYNC_LOCK_KEY})

    stale_before = now - STALE_AFTER
    busy = False
    for row in db.scalars(select(PriceSyncRun).where(PriceSyncRun.status == "running")).all():
        if row.started_at >= stale_before:
            busy = True
            continue
        # Cập nhật có điều kiện: nếu lượt đã kết thúc trong lúc chờ khóa dòng thì không ghi đè kết quả đó.
        result = db.execute(
            update(PriceSyncRun)
            .where(PriceSyncRun.id == row.id, PriceSyncRun.status == "running")
            .values(status="failed", finished_at=now, last_error=STALE_ERROR)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount == 0:
            continue
    if busy:
        db.commit()
        raise ApiError(409, "sync_already_running", CONFLICT_MESSAGE)

    try:
        settings = load_settings()
    except TwelveDataConfigurationError:
        db.commit()  # giữ việc đánh dấu lượt treo, nhưng không tạo lượt mới
        raise ApiError(503, "price_provider_not_configured", NOT_CONFIGURED_MESSAGE) from None

    run = PriceSyncRun(
        id=uuid.uuid4(),
        trigger=TRIGGER_API,
        source=SOURCE,
        status="running",
        started_at=now,
        finished_at=None,
        requested_start=request.start,
        requested_end=request.end,
        symbols_requested=len(request.symbols),
        records_upserted=0,
        records_rejected=0,
        missing=[],
        last_error=None,
        triggered_by=triggered_by,
    )
    db.add(run)
    audit.record(
        db,
        action="price_sync.started",
        now=now,
        actor_user_id=triggered_by,
        entity_type="price_sync_run",
        entity_id=str(run.id),
        details={"trigger": TRIGGER_API, "symbols_requested": len(request.symbols)},
    )
    try:
        db.commit()
    except IntegrityError:
        # Chỉ mục unique từng phần (0004) chặn hai lượt running. Đây là chốt cuối cùng sau khóa tư vấn.
        db.rollback()
        raise ApiError(409, "sync_already_running", CONFLICT_MESSAGE) from None
    return StartedRun(
        run_id=run.id,
        snapshot=to_out(run),
        settings=settings,
        request=request,
        triggered_by=triggered_by,
    )


# ---------------------------------------------------------------- thực hiện


@dataclass(frozen=True, slots=True)
class _Group:
    start: date
    end: date
    symbols: tuple[str, ...]


def _plan(
    db: Session, request: ValidatedRequest, *, now: datetime
) -> tuple[tuple[_Group, ...], dict[str, CatalogAsset], XNYSCalendar | None]:
    if not request.symbols:
        return (), {}, None
    rows = db.scalars(select(Asset).where(Asset.symbol.in_(request.symbols))).all()
    catalog = {
        row.symbol: CatalogAsset(
            symbol=row.symbol,
            name=row.name,
            asset_type=row.asset_type,
            sector=row.sector,
            currency=row.currency,
            exchange=row.exchange,
        )
        for row in rows
    }

    if request.start is not None and request.end is not None:
        calendar = _calendar_through(request.end, now)
        return (_Group(request.start, request.end, request.symbols),), catalog, calendar

    end = expected_session_date(now)
    calendar = _calendar_through(end, now)
    if calendar is None:
        return (), catalog, None
    sessions = sorted(calendar.sessions)
    latest = dict(
        db.execute(
            select(Asset.symbol, func.max(PriceHistory.session_date))
            .join(PriceHistory, PriceHistory.asset_id == Asset.id)
            .where(Asset.symbol.in_(request.symbols))
            .group_by(Asset.symbol)
        ).all()
    )
    grouped: dict[tuple[date, date], list[str]] = {}
    for symbol in request.symbols:
        last = latest.get(symbol)
        candidate = last + timedelta(days=1) if last is not None else max(EARLIEST_START, _one_year_before(end))
        index = bisect_left(sessions, candidate)
        if index >= len(sessions) or sessions[index] > end:
            continue  # đã đủ giá đến phiên gần nhất
        grouped.setdefault((sessions[index], end), []).append(symbol)
    groups = tuple(_Group(start, stop, tuple(items)) for (start, stop), items in sorted(grouped.items()))
    return groups, catalog, calendar


def run_in_background(
    session_factory: Callable[[], Session],
    *,
    started: StartedRun,
    hooks: ProviderHooks,
    now: datetime,
    clock: Callable[[], datetime],
) -> None:
    """Chạy sau khi phản hồi 202 đã gửi. Dùng session riêng, không dùng session của yêu cầu đã đóng."""
    db = session_factory()
    try:
        execute_run(db, started=started, hooks=hooks, now=now, clock=clock)
    except Exception as exc:  # execute_run đã tự xử lý lỗi; đây chỉ là chốt an toàn cho chính session
        logger.error("price sync background task error: %s", type(exc).__name__)
    finally:
        db.close()


def _lock_running_run(db: Session, run_id: uuid.UUID) -> PriceSyncRun | None:
    """Khóa dòng lượt CHỈ KHI nó còn running. Khóa giữ đến khi giao dịch kết thúc.

    Nếu lượt đã bị đánh dấu failed (treo) bởi yêu cầu khác, trả None và không ghi gì. PostgreSQL đánh giá lại điều kiện
    sau khi chờ khóa, nên kiểm tra và ghi là một thao tác nguyên tử với việc đánh dấu treo.
    """
    return db.scalars(
        select(PriceSyncRun)
        .where(PriceSyncRun.id == run_id, PriceSyncRun.status == "running")
        .with_for_update()
    ).first()


class _DeferredRepository:
    """Repository của pha tải: không ghi gì. Adapter giữ bản ghi trong batch; pha ghi đọc lại và ghi sau khi kiểm tra."""

    def upsert_by_symbol_and_session_date(self, records: Any) -> UpsertCounts:
        return UpsertCounts()


def _audit_finished(db: Session, started: StartedRun, when: datetime, status: str, upserted: int, rejected: int) -> None:
    audit.record(
        db,
        action="price_sync.finished",
        now=when,
        actor_user_id=started.triggered_by,
        entity_type="price_sync_run",
        entity_id=str(started.run_id),
        details={"status": status, "records_upserted": upserted, "records_rejected": rejected},
    )


def _mark_failed(db: Session, started: StartedRun, when: datetime, error_name: str) -> None:
    """Đánh dấu failed nếu lượt còn running. Chỉ ghi tên lớp lỗi, không ghi thông điệp (có thể chứa khóa hoặc chi tiết nhà cung cấp)."""
    try:
        run = _lock_running_run(db, started.run_id)
        if run is None:
            db.rollback()
            return
        run.status = "failed"
        run.records_upserted = 0
        run.records_rejected = 0
        run.missing = []
        run.last_error = f"Lỗi khi nạp giá: {error_name}"
        run.finished_at = when
        _audit_finished(db, started, when, "failed", 0, 0)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("price sync run could not be marked failed: %s", type(exc).__name__)


def execute_run(
    db: Session,
    *,
    started: StartedRun,
    hooks: ProviderHooks,
    now: datetime,
    clock: Callable[[], datetime],
) -> None:
    """Chạy lượt theo ba pha (xem đầu module). Không giữ giao dịch hay khóa hàng trong lúc gọi nhà cung cấp.

    `now` là thời điểm yêu cầu (dùng để lập kế hoạch khoảng). `finished_at` lấy từ `clock` tại lúc ghi kết quả.
    Lỗi ở bất kỳ pha nào: rollback, rồi đánh dấu failed nếu lượt vẫn running.
    """
    try:
        groups, catalog, calendar = _plan(db, started.request, now=now)
        db.commit()  # kết thúc giao dịch đọc trước khi gọi nhà cung cấp
        outcomes = _fetch_groups(groups, catalog, calendar, started=started, hooks=hooks)
        _commit_results(db, started, outcomes, clock=clock)
    except Exception as exc:
        db.rollback()
        # Chỉ ghi loại lỗi, không ghi thông điệp.
        logger.warning("price sync run failed: %s", type(exc).__name__)
        _mark_failed(db, started, clock(), type(exc).__name__)


def _fetch_groups(
    groups: tuple[_Group, ...],
    catalog: dict[str, CatalogAsset],
    calendar: XNYSCalendar | None,
    *,
    started: StartedRun,
    hooks: ProviderHooks,
) -> list[TwelveDataSyncOutcome]:
    """Pha tải: gọi adapter theo từng nhóm, không chạm bảng giá và không giữ giao dịch."""
    outcomes: list[TwelveDataSyncOutcome] = []
    for group in groups:
        assert calendar is not None
        outcomes.append(
            sync_twelvedata_prices(
                group.symbols,
                group.start,
                group.end,
                catalog=catalog,
                calendar=calendar,
                repository=_DeferredRepository(),
                settings=started.settings,
                transport=hooks.transport,
                sleeper=hooks.sleeper,
            )
        )
    return outcomes


def _commit_results(
    db: Session,
    started: StartedRun,
    outcomes: list[TwelveDataSyncOutcome],
    *,
    clock: Callable[[], datetime],
) -> None:
    """Pha ghi: khóa dòng lượt; chỉ ghi khi còn running; số lượng lấy từ PostgreSQL; chốt trạng thái trong cùng giao dịch.

    Nếu lượt đã bị đánh dấu failed (treo) trong lúc tải, bỏ kết quả nhận muộn: không ghi giá, không ghi đè last_error
    và finished_at.
    """
    run_id = started.run_id
    run = _lock_running_run(db, run_id)
    if run is None:
        db.rollback()
        logger.warning("price sync run was marked failed while running; results not written")
        return

    repository = SqlPriceHistoryRepository(db, sync_run_id=run_id, updated_at=clock())
    inserted = updated = 0
    for outcome in outcomes:
        counts = repository.upsert_by_symbol_and_session_date(outcome.import_outcome.batch.records)
        inserted += counts.inserted
        updated += counts.updated

    finished = clock()
    fields = _finish_fields(outcomes, records_upserted=inserted + updated)
    run.status = fields["status"]
    run.records_upserted = fields["records_upserted"]
    run.records_rejected = fields["records_rejected"]
    run.missing = fields["missing"]
    run.last_error = fields["last_error"]
    run.finished_at = finished
    _audit_finished(db, started, finished, fields["status"], fields["records_upserted"], fields["records_rejected"])
    db.commit()


def _finish_fields(outcomes: Iterable[TwelveDataSyncOutcome], *, records_upserted: int) -> dict[str, Any]:
    items = list(outcomes)
    if not items:
        return {"status": "success", "records_upserted": 0, "records_rejected": 0, "missing": [], "last_error": None}

    parsed = sum(len(item.import_outcome.batch.records) for item in items)
    has_gaps = any(item.status != "success" for item in items)
    status = "success" if not has_gaps else ("partial" if parsed else "failed")

    missing_pairs = sorted(
        {(pair.symbol, pair.session_date) for item in items for pair in item.import_outcome.batch.missing_prices}
    )
    messages: dict[str, None] = {}
    for item in items:
        for symbol, error in item.provider_failures:
            messages[f"{symbol}: nhà cung cấp lỗi sau {error.attempts} lần thử ({error.code})"] = None
        for issue in item.import_outcome.batch.errors:
            label = ISSUE_LABELS.get(issue.code, issue.code)
            messages[f"{issue.symbol or '?'} {issue.session_date or ''}: {label}".rstrip()] = None
    if not messages and missing_pairs:
        messages[f"Thiếu {len(missing_pairs)} cặp mã và ngày phiên."] = None

    return {
        "status": status,
        "records_upserted": records_upserted,
        "records_rejected": sum(item.records_rejected for item in items),
        "missing": [{"symbol": symbol, "date": day.isoformat()} for symbol, day in missing_pairs],
        "last_error": "; ".join(messages) if messages else None,
    }


# ---------------------------------------------------------------- lịch sử


def list_runs(db: Session, *, limit: int) -> list[PriceSyncRunOut]:
    rows = db.scalars(
        select(PriceSyncRun).order_by(PriceSyncRun.started_at.desc(), PriceSyncRun.id.desc()).limit(limit)
    ).all()
    return [to_out(row) for row in rows]
