"""Dữ liệu mô phỏng để trình diễn so sánh chỉ số trên cùng cửa sổ với gói demo v2."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Asset, Benchmark, FxRate, PriceHistory, TradingCalendar
from app.market_data.catalog import DATA_DIR
from app.services.calendar import xnys_sessions_through

HISTORY_START = date(2024, 10, 24)
DEMO_AS_OF = date(2026, 10, 23)
DEMO_START = date(2026, 9, 21)
VN_FIXTURE_START = date(2026, 10, 12)
DEMO_NAME = "Danh mục so sánh chỉ số mẫu 2026"
HISTORICAL_VN_PATH = DATA_DIR / "vn_benchmark_calendar_2024_2025.json"
INDEX_LEVELS = {"VNINDEX": (115000, 2), "VN30": (122000, 9), "SPX": (570000, 17)}


def _market_days(db: Session, start: date, end: date) -> list[date]:
    return list(
        db.scalars(
            select(TradingCalendar.session_date)
            .where(
                TradingCalendar.calendar_id == "XSTC",
                TradingCalendar.session_date.between(start, end),
            )
            .order_by(TradingCalendar.session_date)
        )
    )


def _historical_vn_days() -> list[date]:
    fixture = json.loads(HISTORICAL_VN_PATH.read_text(encoding="utf-8"))
    if fixture["is_simulated"] is not True or date.fromisoformat(fixture["coverage_start"]) != HISTORY_START:
        raise ValueError("Lịch benchmark VN phải có nhãn mô phỏng và đúng ngày bắt đầu.")
    holidays = {date.fromisoformat(value) for value in fixture["holidays"]}
    end = date.fromisoformat(fixture["coverage_end"])
    dates = (HISTORY_START + timedelta(days=offset) for offset in range((end - HISTORY_START).days + 1))
    return [day for day in dates if day.weekday() < 5 and day not in holidays]


def _insert_prices(db: Session, rows: list[dict]) -> int:
    if not rows:
        return 0
    # Chỉ bổ sung phiên còn thiếu. Khóa theo asset id đã xác định sàn, giữ giá đã có.
    stmt = (
        insert(PriceHistory)
        .values(rows)
        .on_conflict_do_nothing(constraint="uq_price_history_asset_session")
        .returning(PriceHistory.id)
    )
    return len(db.scalars(stmt).all())


def seed_benchmark_prices(db: Session, *, now: datetime) -> int:
    """Nạp hai năm giá chỉ số. Không kéo mốc giá toàn cục qua ngày chốt v2."""
    vn = _historical_vn_days() + _market_days(db, date(2026, 1, 1), DEMO_AS_OF)
    xnys = [day for day in xnys_sessions_through(DEMO_AS_OF, now) if day >= HISTORY_START]
    benchmarks = db.execute(
        select(Benchmark.code, Asset.id, Asset.currency)
        .join(Asset, Benchmark.asset_id == Asset.id)
        .where(Benchmark.code.in_(INDEX_LEVELS), Asset.asset_type == "index")
        .order_by(Benchmark.code)
    )
    rows = []
    for code, asset_id, currency in benchmarks:
        units, phase = INDEX_LEVELS[code]
        for index, day in enumerate(xnys if code == "SPX" else vn):
            units += 11 + ((index * 37 + phase) % 29 - 14) * 19
            rows.append(dict(
                asset_id=asset_id, currency=currency, session_date=day,
                close=Decimal(units).scaleb(-2), source="fixture", is_simulated=True,
                updated_at=now,
            ))
    return _insert_prices(db, rows)


def seed_comparison_inputs(db: Session, msa_id: int, *, now: datetime) -> Decimal:
    """Bổ sung giá MSA và tỷ giá còn thiếu trong kỳ của danh mục so sánh."""
    days = _market_days(db, DEMO_START, VN_FIXTURE_START - timedelta(days=1))
    _insert_prices(db, [
        dict(
            asset_id=msa_id, currency="VND", session_date=day,
            close=64200 + index * 110 + (((index * 7) % 9) - 4) * 120,
            source="fixture", is_simulated=True, updated_at=now,
        )
        for index, day in enumerate(days)
    ])
    rates = [
        dict(base="USD", quote="VND", rate_date=DEMO_START + timedelta(days=offset), rate=25400,
             source="fixture", is_simulated=True)
        for offset in range((DEMO_AS_OF - DEMO_START).days + 1)
    ]
    db.execute(insert(FxRate).values(rates).on_conflict_do_nothing())
    opening_close = db.scalar(select(PriceHistory.close).where(
        PriceHistory.asset_id == msa_id, PriceHistory.session_date == DEMO_START,
    ))
    if opening_close is None:
        raise ValueError("Thiếu giá MSA cho ngày mở danh mục so sánh chỉ số.")
    return opening_close
