"""Danh mục 16 mã của bàn biểu đồ và seed nến đã đóng (v3 Task 15).

- Nến seed luôn có source="simulated" và is_final=True, kể cả BTC và vàng (plan: nguồn thật do feed ghi ở giai đoạn 5).
- Với mỗi mã và khung, xét các ô đã đóng trước đầu ô hiện tại theo UTC: 2.880 ô 1m, 2.160 ô 1h, 730 ô 1d.
- Ô đã có nến từ bất kỳ nguồn nào bị bỏ qua cả ô. Chèn dùng ON CONFLICT DO NOTHING để hai lượt cùng lúc không nhân đôi.
  Không cập nhật hay xóa nến nào.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import Asset, Instrument, InstrumentCandle
from app.market_data.intraday_synthetic import walk_candles

BATCH_SIZE = 1000


@dataclass(frozen=True, slots=True)
class InstrumentSpec:
    symbol: str
    name: str
    kind: str
    quote_currency: str
    source: str
    source_symbol: str | None
    price_decimals: int
    sort_order: int
    anchor: Decimal  # giá neo của nến mô phỏng (không phải giá thị trường)


@dataclass(frozen=True, slots=True)
class SeedStats:
    instruments: int
    candles: int


# (khung, số giây, số ô cần giữ)
INTERVAL_PLAN: tuple[tuple[str, int, int], ...] = (("1m", 60, 2880), ("1h", 3600, 2160), ("1d", 86400, 730))

INSTRUMENT_CATALOG: tuple[InstrumentSpec, ...] = (
    InstrumentSpec("BTCUSDT", "Bitcoin / Tether", "crypto", "USDT", "binance_spot", "BTCUSDT", 2, 1, Decimal("47000")),
    InstrumentSpec("ETHUSDT", "Ethereum / Tether", "crypto", "USDT", "binance_spot", "ETHUSDT", 2, 2, Decimal("2300")),
    InstrumentSpec("SOLUSDT", "Solana / Tether", "crypto", "USDT", "binance_spot", "SOLUSDT", 2, 3, Decimal("115")),
    InstrumentSpec("XRPUSDT", "XRP / Tether", "crypto", "USDT", "binance_spot", "XRPUSDT", 4, 4, Decimal("0.55")),
    InstrumentSpec("XAUUSD", "Vàng / Mỹ kim", "commodity", "USD", "binance_futures", "XAUUSDT", 2, 5, Decimal("3730")),
    InstrumentSpec("EURUSD", "Euro / Mỹ kim", "forex", "USD", "simulated", None, 5, 6, Decimal("1.08")),
    InstrumentSpec("USDJPY", "Mỹ kim / Yên Nhật", "forex", "JPY", "simulated", None, 3, 7, Decimal("150")),
    InstrumentSpec("GBPUSD", "Bảng Anh / Mỹ kim", "forex", "USD", "simulated", None, 5, 8, Decimal("1.27")),
    InstrumentSpec("AUDUSD", "Đô Úc / Mỹ kim", "forex", "USD", "simulated", None, 5, 9, Decimal("0.66")),
    InstrumentSpec("SPX", "S&P 500", "index", "USD", "simulated", None, 2, 10, Decimal("5800")),
    InstrumentSpec("NDX", "Nasdaq 100", "index", "USD", "simulated", None, 2, 11, Decimal("20000")),
    InstrumentSpec("AAPL", "Apple Inc.", "stock", "USD", "simulated", None, 2, 12, Decimal("230")),
    InstrumentSpec("NVDA", "NVIDIA", "stock", "USD", "simulated", None, 2, 13, Decimal("180")),
    InstrumentSpec("TSLA", "Tesla", "stock", "USD", "simulated", None, 2, 14, Decimal("350")),
    InstrumentSpec("MSFT", "Microsoft", "stock", "USD", "simulated", None, 2, 15, Decimal("420")),
    InstrumentSpec("SPY", "SPDR S&P 500 ETF", "etf", "USD", "simulated", None, 2, 16, Decimal("580")),
)


def _floor(now: datetime, step: int) -> int:
    epoch = int(now.timestamp())
    return epoch - epoch % step


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, tz=UTC)


def _asset_id_for(db: Session, spec: InstrumentSpec) -> int | None:
    """Nối mã với tài sản cùng mã và cùng loại (cổ phiếu hoặc ETF) khi đã có trong assets."""
    if spec.kind not in ("stock", "etf"):
        return None
    return db.scalar(
        select(Asset.id)
        .where(Asset.symbol == spec.symbol, Asset.asset_type == spec.kind)
        .order_by(Asset.id)
        .limit(1)
    )


def sync_catalog(db: Session) -> int:
    """Thêm các mã còn thiếu vào instruments; mã đã có giữ nguyên. Trả số mã thêm mới. Không commit."""
    inserted = 0
    for spec in INSTRUMENT_CATALOG:
        stmt = (
            pg_insert(Instrument.__table__)
            .values(
                symbol=spec.symbol, name=spec.name, kind=spec.kind, quote_currency=spec.quote_currency,
                source=spec.source, source_symbol=spec.source_symbol, price_decimals=spec.price_decimals,
                asset_id=_asset_id_for(db, spec), is_active=True, sort_order=spec.sort_order,
            )
            .on_conflict_do_nothing(index_elements=["symbol"])
            .returning(Instrument.__table__.c.id)
        )
        if db.execute(stmt).scalar_one_or_none() is not None:
            inserted += 1
    # Mã đã có trước khi tài sản AAPL được nạp vẫn được nối khi có tài sản phù hợp.
    for spec in INSTRUMENT_CATALOG:
        asset_id = _asset_id_for(db, spec)
        if asset_id is not None:
            db.execute(
                update(Instrument.__table__)
                .where(Instrument.__table__.c.symbol == spec.symbol, Instrument.__table__.c.asset_id.is_(None))
                .values(asset_id=asset_id)
            )
    db.flush()
    return inserted


def seed_instruments(db: Session, *, now: datetime) -> SeedStats:
    """Seed nến đã đóng cho 16 mã. Chạy lại an toàn. Không commit."""
    instruments = sync_catalog(db)
    ids: dict[str, int] = dict(db.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]
    candle_table = InstrumentCandle.__table__
    inserted = 0
    for spec in INSTRUMENT_CATALOG:
        instrument_id = ids[spec.symbol]
        for interval, step, count in INTERVAL_PLAN:
            end = _floor(now, step)
            start = end - count * step
            present = {
                int(ts.timestamp())
                for ts in db.scalars(
                    select(candle_table.c.open_time).where(
                        candle_table.c.instrument_id == instrument_id,
                        candle_table.c.interval == interval,
                        candle_table.c.open_time >= _at(start),
                        candle_table.c.open_time < _at(end),
                    )
                )
            }
            rows: list[dict[str, Any]] = [
                {
                    "instrument_id": instrument_id, "interval": interval, "open_time": _at(c.open_time),
                    "source": "simulated", "open": c.open, "high": c.high, "low": c.low, "close": c.close,
                    "volume": c.volume, "is_final": True,
                }
                for c in walk_candles(spec.symbol, spec.anchor, _at(end), count, step)
                if c.open_time not in present
            ]
            inserted += _insert_candles(db, rows)
    db.flush()
    return SeedStats(instruments=instruments, candles=inserted)


def _insert_candles(db: Session, rows: Sequence[dict[str, Any]]) -> int:
    """Chèn theo lô; ON CONFLICT DO NOTHING trên khóa chính. Trả số dòng thật sự được chèn."""
    table = InstrumentCandle.__table__
    total = 0
    for offset in range(0, len(rows), BATCH_SIZE):
        stmt = (
            pg_insert(table)
            .values(rows[offset : offset + BATCH_SIZE])
            .on_conflict_do_nothing(index_elements=["instrument_id", "interval", "open_time", "source"])
            .returning(table.c.open_time)
        )
        total += len(db.execute(stmt).all())
    return total


__all__ = ["INSTRUMENT_CATALOG", "INTERVAL_PLAN", "InstrumentSpec", "SeedStats", "seed_instruments", "sync_catalog"]
