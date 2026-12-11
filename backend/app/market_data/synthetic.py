"""Lịch sử giá mô phỏng cho biểu đồ (v3). Cùng đầu vào luôn cho cùng kết quả. Không phải dữ liệu thị trường."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory


_MIN_STEP = Decimal("0.00000001")  # NUMERIC(24, 8) của price_history
_MAX_PRICE = Decimal("9999999999999999.99999999")  # trần NUMERIC(24, 8): 16 chữ số nguyên, 8 số lẻ


def _step(price: Decimal) -> Decimal:
    """Giá từ 1.000 trở lên coi là VND (bước 1); từ 1 đến dưới 1.000 bước 0,01.

    Dưới 1 bước 0,01 làm open/low về 0 (ví dụ 0,001), vi phạm ck_price_history_ohlc_positive.
    Dưới 1 nên giữ ít nhất 3 chữ số có nghĩa: bước = 10^(số mũ của giá - 2), không nhỏ hơn 1e-8.
    """
    if price >= 1000:
        return Decimal("1")
    if price >= 1:
        return Decimal("0.01")
    return max(Decimal(10) ** (price.adjusted() - 2), _MIN_STEP)


def _times(price: Decimal, factor: float, step: Decimal) -> Decimal:
    """price × factor làm tròn theo bước, kẹp trong trần cột; không kẹp thì giá gần trần tràn NUMERIC(24, 8)."""
    return min((price * Decimal(str(round(factor, 6)))).quantize(step, rounding=ROUND_HALF_UP), _MAX_PRICE)


def weekdays(start: date, end: date) -> list[date]:
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    return [day for day in days if day.weekday() < 5]


def generate_ohlcv(symbol: str, day: date, close: Decimal) -> tuple[Decimal, Decimal, Decimal, int]:
    """(open, high, low, volume) quanh `close`."""
    rng = random.Random(f"ohlcv:{symbol}:{day.isoformat()}")
    step = _step(close)
    open_ = _times(close, 1 + rng.uniform(-0.015, 0.015), step)
    high = max(open_, close, _times(close, 1 + rng.uniform(0.002, 0.02), step))
    low = min(open_, close, _times(close, 1 - rng.uniform(0.002, 0.02), step))
    return open_, high, low, rng.randrange(100_000, 5_000_000, 100)


def walk_closes(symbol: str, days: Sequence[date], anchor: Decimal, *, backward: bool) -> list[Decimal]:
    """Giá đóng cho `days` (tăng dần). backward=True: đi lùi từ `anchor` về quá khứ; False: đi tới."""
    step = _step(anchor)
    price = anchor
    out: list[Decimal] = []
    for day in reversed(days) if backward else days:
        rng = random.Random(f"walk:{symbol}:{day.isoformat()}")
        factor = Decimal(str(round(1 + rng.uniform(-0.02, 0.0205), 6)))
        moved = (price / factor if backward else price * factor).quantize(step, rounding=ROUND_HALF_UP)
        price = min(max(moved, step), _MAX_PRICE)
        out.append(price)
    return out[::-1] if backward else out


@dataclass(frozen=True, slots=True)
class SeedResult:
    inserted: int
    filled: int


def seed_market_history(db: Session, *, start: date, end: date | None = None) -> SeedResult:
    """Lấp lịch sử cho mọi mã đang hoạt động. Không sửa `close`; bỏ qua mã có bất kỳ giá thật nào. Không commit.

    `end` mặc định là phiên có giá mới nhất trong kho, để ngày chốt mặc định của hệ thống không đổi.
    """
    latest = db.scalar(select(func.max(PriceHistory.session_date)))
    if latest is None:
        return SeedResult(0, 0)
    days = weekdays(start, end or latest)
    inserted = filled = 0
    for asset in db.scalars(select(Asset).where(Asset.is_active.is_(True)).order_by(Asset.id)):
        rows = {
            row.session_date: row
            for row in db.scalars(select(PriceHistory).where(PriceHistory.asset_id == asset.id))
        }
        if not rows or any(not row.is_simulated for row in rows.values()):
            continue
        for row in rows.values():
            if row.open is None:
                row.open, row.high, row.low, row.volume = generate_ohlcv(asset.symbol, row.session_date, row.close)
                filled += 1
        first = min(rows)
        before = [day for day in days if day < first]
        new = list(zip(before, walk_closes(asset.symbol, before, rows[first].close, backward=True)))
        previous = rows[first].close
        for day in (d for d in days if d >= first):
            if day in rows:
                previous = rows[day].close
                continue
            previous = walk_closes(asset.symbol, [day], previous, backward=False)[0]
            new.append((day, previous))
        for day, close in new:
            open_, high, low, volume = generate_ohlcv(asset.symbol, day, close)
            db.add(
                PriceHistory(
                    asset_id=asset.id, session_date=day, close=close, open=open_, high=high, low=low,
                    volume=volume, currency=asset.currency, source="fixture", is_simulated=True,
                )
            )
        inserted += len(new)
    db.flush()
    return SeedResult(inserted, filled)
