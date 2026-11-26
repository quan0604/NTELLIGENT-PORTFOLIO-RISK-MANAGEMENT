"""Thị trường VN, lịch phiên, biểu phí và tỷ giá (T26, E1/E2).

Gồm bốn phần:
- Nạp dữ liệu demo có nhãn mô phỏng (lịch VN, biểu phí, danh mục 20 mã VN, giá fixture): seed_market_demo.
- Adapter tỷ giá dạng fixture (FixtureFxProvider) và đồng bộ một lượt (run_fx_sync). Lệnh CLI sync-fx và
  POST /admin/fx-sync dùng cùng một hàm này.
- Truy vấn đọc cho GET /exchanges, /exchanges/{mic}/sessions, /fee-schedules, /fx-rates.

Một lượt đồng bộ tỷ giá tại một thời điểm: khóa tư vấn PostgreSQL (pg_try_advisory_xact_lock). Nếu đang bị
giữ thì báo FxSyncBusy (API trả 409 sync_already_running). Khóa nhả khi giao dịch kết thúc.

Mọi giá trị lấy từ tệp fixture đều được kiểm trước khi ghi. Tỷ giá lưu một chiều theo cặp (base, quote, rate_date).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import literal_column, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import Exchange, FeeSchedule, FxRate, TradingCalendar
from app.market_data.catalog import DATA_DIR
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.types import PriceRecord, UpsertCounts
from app.services.assets import AssetSeed, upsert_assets

VN_CALENDAR_PATH = DATA_DIR / "vn_calendar_demo.json"
XNAS_CALENDAR_PATH = DATA_DIR / "xnas_calendar_demo.json"
VN_CATALOG_PATH = DATA_DIR / "vn_catalog_demo.json"
VN_PRICES_PATH = DATA_DIR / "vn_prices_demo.json"
FEE_SCHEDULES_PATH = DATA_DIR / "fee_schedules_demo.json"
FX_RATES_PATH = DATA_DIR / "fx_rates_demo.json"

FX_SYNC_LOCK_KEY = 826_001
FX_CURRENCIES = frozenset({"USD", "VND"})
MAX_RATE_DECIMALS = 8  # NUMERIC(24,8)


class FxSyncBusy(RuntimeError):
    """Đang có một lượt đồng bộ tỷ giá khác giữ khóa."""


class FxProviderError(ValueError):
    """Tệp fixture tỷ giá không đọc được hoặc sai cấu trúc. Thông điệp không in giá trị dữ liệu."""


@dataclass(frozen=True, slots=True)
class FxRecord:
    base: str
    quote: str
    rate_date: date
    rate: Decimal
    source: str
    is_simulated: bool


@dataclass(frozen=True, slots=True)
class FxSyncResult:
    run_id: str
    status: str  # success | partial | failed
    as_of: date
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    rejected_codes: tuple[str, ...] = field(default_factory=tuple)


class FixtureFxProvider:
    """Adapter tỷ giá dạng fixture. Nguồn luôn có nhãn mô phỏng; không gọi nhà cung cấp thật."""

    def __init__(self, path: Path = FX_RATES_PATH) -> None:
        self._path = path

    def fetch(self) -> list[FxRecord]:
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise FxProviderError("Không đọc được tệp tỷ giá fixture.") from None
        if not isinstance(payload, dict) or payload.get("is_simulated") is not True:
            raise FxProviderError("Tệp tỷ giá fixture phải có is_simulated = true.")
        rows = payload.get("rates")
        if not isinstance(rows, list):
            raise FxProviderError("Tệp tỷ giá fixture thiếu khoá rates[].")
        records: list[FxRecord] = []
        for row in rows:
            try:
                records.append(
                    FxRecord(
                        base=str(row["base"]),
                        quote=str(row["quote"]),
                        rate_date=date.fromisoformat(str(row["rate_date"])),
                        rate=Decimal(str(row["rate"])),
                        source="fixture",
                        is_simulated=True,
                    )
                )
            except (KeyError, ValueError, InvalidOperation, TypeError):
                raise FxProviderError("Dòng tỷ giá fixture không đúng cấu trúc.") from None
        return records


def _validate_fx(record: FxRecord) -> str | None:
    """Trả mã lỗi của dòng, hoặc None nếu hợp lệ. Thông điệp và giá trị không được in ra."""
    if record.base not in FX_CURRENCIES or record.quote not in FX_CURRENCIES:
        return "unsupported_currency"
    if record.base == record.quote:
        return "same_currency"
    if record.rate <= 0 or not record.rate.is_finite():
        return "rate_not_positive"
    if -record.rate.as_tuple().exponent > MAX_RATE_DECIMALS:
        return "rate_precision"
    if not record.is_simulated and record.source == "fixture":
        return "fixture_not_simulated"
    return None


def upsert_fx_rates(db: Session, records: list[FxRecord]) -> UpsertCounts:
    if not records:
        return UpsertCounts()
    inserted = updated = unchanged = 0
    for record in records:
        stmt = pg_insert(FxRate).values(
            base=record.base,
            quote=record.quote,
            rate_date=record.rate_date,
            rate=record.rate,
            source=record.source,
            is_simulated=record.is_simulated,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[FxRate.base, FxRate.quote, FxRate.rate_date],
            set_={
                "rate": stmt.excluded.rate,
                "source": stmt.excluded.source,
                "is_simulated": stmt.excluded.is_simulated,
            },
            where=(
                (FxRate.rate != stmt.excluded.rate)
                | (FxRate.source != stmt.excluded.source)
                | (FxRate.is_simulated != stmt.excluded.is_simulated)
            ),
        ).returning(literal_column("(xmax = 0)").label("inserted"))
        row = db.execute(stmt).first()
        if row is None:
            unchanged += 1
        elif row.inserted:
            inserted += 1
        else:
            updated += 1
    return UpsertCounts(inserted=inserted, updated=updated, unchanged=unchanged)


def run_fx_sync(db: Session, provider: FixtureFxProvider, *, as_of: date) -> FxSyncResult:
    """Chạy một lượt đồng bộ. Không commit: người gọi commit khi trả về, rollback khi có lỗi."""
    acquired = db.execute(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": FX_SYNC_LOCK_KEY}).scalar_one()
    if not acquired:
        raise FxSyncBusy()

    run_id = str(uuid.uuid4())
    try:
        records = provider.fetch()
    except FxProviderError:
        return FxSyncResult(run_id=run_id, status="failed", as_of=as_of, rejected_codes=("provider_error",))

    valid: list[FxRecord] = []
    codes: list[str] = []
    for record in records:
        code = _validate_fx(record)
        if code is None:
            valid.append(record)
        else:
            codes.append(code)

    counts = upsert_fx_rates(db, valid)
    if not valid:
        status = "failed"
    elif codes:
        status = "partial"
    else:
        status = "success"
    return FxSyncResult(
        run_id=run_id,
        status=status,
        as_of=as_of,
        inserted=counts.inserted,
        updated=counts.updated,
        unchanged=counts.unchanged,
        rejected=len(codes),
        rejected_codes=tuple(sorted(set(codes))),
    )


# ---------------------------------------------------------------------------
# Nạp dữ liệu demo
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Tệp {path.name} phải là một đối tượng JSON.")
    return payload


def _upsert_sessions(db: Session, *, calendar_id: str, sessions: list[date]) -> int:
    """Ghi phiên của một lịch. Dòng đã có thì giữ nguyên, nên chạy lại không nhân đôi."""
    if not sessions:
        return 0
    stmt = pg_insert(TradingCalendar).values(
        [{"calendar_id": calendar_id, "session_date": day, "is_half_day": False} for day in sessions]
    )
    db.execute(stmt.on_conflict_do_nothing(index_elements=[TradingCalendar.calendar_id, TradingCalendar.session_date]))
    return len(sessions)


def seed_xnas_calendar_demo(db: Session) -> int:
    """Nạp lịch phiên XNAS (mô phỏng) cho luồng seed chuẩn. Idempotent. Không commit. Trả về số phiên đã ghi."""
    calendar = _load_json(XNAS_CALENDAR_PATH)
    if calendar.get("is_simulated") is not True:
        raise ValueError("Lịch XNAS demo phải có nhãn mô phỏng.")
    if calendar.get("calendar_id") != "XNAS":
        raise ValueError("Tệp lịch XNAS demo phải khai báo calendar_id XNAS.")
    sessions = [date.fromisoformat(value) for value in calendar["sessions"]]
    return _upsert_sessions(db, calendar_id="XNAS", sessions=sessions)


def seed_market_demo(db: Session, *, now: Any) -> dict[str, int]:
    """Nạp lịch VN và XNAS, biểu phí, danh mục 20 mã VN và giá fixture. Chạy lại nhiều lần vẫn an toàn.

    Không commit. Trả về số dòng đã ghi theo nhóm để CLI in ra.
    """
    calendar = _load_json(VN_CALENDAR_PATH)
    if calendar.get("is_simulated") is not True:
        raise ValueError("Lịch VN demo phải có nhãn mô phỏng.")
    sessions = [date.fromisoformat(value) for value in calendar["sessions"]]
    calendar_rows = 0
    for calendar_id in calendar["calendar_ids"]:
        calendar_rows += _upsert_sessions(db, calendar_id=calendar_id, sessions=sessions)
    calendar_rows += seed_xnas_calendar_demo(db)

    fees = _load_json(FEE_SCHEDULES_PATH)
    fee_rows = 0
    for item in fees["schedules"]:
        values = dict(
            exchange_mic=item["exchange_mic"],
            broker_code=item["broker_code"],
            buy_fee_rate=Decimal(item["buy_fee_rate"]),
            sell_fee_rate=Decimal(item["sell_fee_rate"]),
            min_fee=Decimal(item["min_fee"]),
            sell_tax_rate=Decimal(item["sell_tax_rate"]),
            effective_from=date.fromisoformat(item["effective_from"]),
            is_simulated=True,
        )
        stmt = pg_insert(FeeSchedule).values(**values)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=[FeeSchedule.exchange_mic, FeeSchedule.broker_code, FeeSchedule.effective_from],
                set_={
                    "buy_fee_rate": stmt.excluded.buy_fee_rate,
                    "sell_fee_rate": stmt.excluded.sell_fee_rate,
                    "min_fee": stmt.excluded.min_fee,
                    "sell_tax_rate": stmt.excluded.sell_tax_rate,
                    "is_simulated": stmt.excluded.is_simulated,
                },
            )
        )
        fee_rows += 1

    catalog = _load_json(VN_CATALOG_PATH)
    items = [AssetSeed.model_validate(row) for row in catalog["assets"]]
    asset_rows = upsert_assets(db, items)

    prices = _load_json(VN_PRICES_PATH)
    records = [
        PriceRecord(
            symbol=row["symbol"],
            session_date=date.fromisoformat(row["session_date"]),
            close=Decimal(row["close"]),
            source="fixture",
            is_simulated=True,
        )
        for row in prices["closes"]
    ]
    repo = SqlPriceHistoryRepository(db, sync_run_id=None, updated_at=now)
    counts = repo.upsert_by_symbol_and_session_date(records)
    return {
        "trading_calendars": calendar_rows,
        "fee_schedules": fee_rows,
        "assets": asset_rows,
        "price_inserted": counts.inserted,
        "price_updated": counts.updated,
        "price_unchanged": counts.unchanged,
    }


# ---------------------------------------------------------------------------
# Truy vấn cho API
# ---------------------------------------------------------------------------


def list_exchanges(db: Session) -> list[Exchange]:
    """Sàn thật, không gồm dòng placeholder của mã v1 (is_legacy_placeholder)."""
    stmt = select(Exchange).where(Exchange.is_legacy_placeholder.is_(False)).order_by(Exchange.mic)
    return list(db.scalars(stmt))


def get_exchange(db: Session, mic: str) -> Exchange | None:
    row = db.get(Exchange, mic)
    if row is None or row.is_legacy_placeholder:
        return None
    return row


def list_sessions(db: Session, *, calendar_id: str, start: date, end: date) -> list[TradingCalendar]:
    stmt = (
        select(TradingCalendar)
        .where(
            TradingCalendar.calendar_id == calendar_id,
            TradingCalendar.session_date >= start,
            TradingCalendar.session_date <= end,
        )
        .order_by(TradingCalendar.session_date)
    )
    return list(db.scalars(stmt))


def list_fee_schedules(db: Session, *, exchange: str | None) -> list[FeeSchedule]:
    stmt = select(FeeSchedule).order_by(FeeSchedule.exchange_mic, FeeSchedule.effective_from, FeeSchedule.id)
    if exchange is not None:
        stmt = stmt.where(FeeSchedule.exchange_mic == exchange)
    return list(db.scalars(stmt))


def list_fx_rates(
    db: Session,
    *,
    base: str | None,
    quote: str | None,
    start: date | None,
    end: date | None,
) -> list[FxRate]:
    stmt = select(FxRate).order_by(FxRate.base, FxRate.quote, FxRate.rate_date)
    if base is not None:
        stmt = stmt.where(FxRate.base == base)
    if quote is not None:
        stmt = stmt.where(FxRate.quote == quote)
    if start is not None:
        stmt = stmt.where(FxRate.rate_date >= start)
    if end is not None:
        stmt = stmt.where(FxRate.rate_date <= end)
    return list(db.scalars(stmt))
