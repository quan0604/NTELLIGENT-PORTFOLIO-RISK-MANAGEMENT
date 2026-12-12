"""Gộp khung giờ và nến đang hình thành cho bàn biểu đồ (v3 Task 16). Thuần: không truy cập cơ sở dữ liệu.

Mốc thời gian là epoch giây UTC. Ô của mỗi khung bắt đầu tại bội số của số giây khung, nên ô 1 ngày bắt đầu lúc 00:00 UTC.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal, localcontext

from app.market_data.intraday_synthetic import Candle

# NUMERIC(28,8) có 28 chữ số có nghĩa. Tổng khối lượng của một ô có thể vượt trần một nến lưu trong DB,
# và cộng thêm vài chữ số nguyên khi có nhiều nến con, nên dùng độ chính xác rộng hơn cho riêng phép cộng.
_VOLUME_SUM_PRECISION = 60

INTERVAL_SECONDS: dict[str, int] = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}

# Khung lưu trong bảng candles → khung hiển thị đọc từ đó.
_SOURCE_INTERVAL: dict[str, str] = {"1m": "1m", "5m": "1m", "15m": "1m", "1h": "1h", "4h": "1h", "1d": "1d"}


def source_interval(interval: str) -> str:
    """Khung nến đã lưu dùng để dựng khung hiển thị."""
    try:
        return _SOURCE_INTERVAL[interval]
    except KeyError:
        raise ValueError(f"khung không hỗ trợ: {interval}") from None


def resample_candles(candles: Sequence[Candle], interval_seconds: int) -> list[Candle]:
    """Gộp nến con theo ô UTC: open của nến đầu, close của nến cuối, high/low cực trị, volume tổng. Tăng dần theo thời gian."""
    if interval_seconds <= 0:
        raise ValueError("interval_seconds phải dương")
    buckets: dict[int, list[Candle]] = {}
    for candle in candles:
        start = candle.open_time // interval_seconds * interval_seconds
        buckets.setdefault(start, []).append(candle)
    return [_combine(start, sorted(buckets[start], key=lambda c: c.open_time)) for start in sorted(buckets)]


def _combine(start: int, ordered: list[Candle]) -> Candle:
    return Candle(
        open_time=start,
        open=ordered[0].open,
        high=max(candle.high for candle in ordered),
        low=min(candle.low for candle in ordered),
        close=ordered[-1].close,
        volume=_sum_volumes(candle.volume for candle in ordered),
    )


def _sum_volumes(values: Iterable[Decimal]) -> Decimal:
    """Cộng khối lượng với độ chính xác cục bộ; context Decimal toàn cục không đổi."""
    with localcontext() as context:
        context.prec = _VOLUME_SUM_PRECISION
        total = Decimal(0)
        for value in values:
            total += value
    return total


def merge_tick(bar: Candle | None, bucket_start: int, price: Decimal, volume: Decimal = Decimal(0)) -> Candle:
    """Cập nhật nến đang hình thành bằng một giá. Sang ô mới (hoặc chưa có nến) thì mở nến mới tại giá đó."""
    if bar is None or bar.open_time != bucket_start:
        return Candle(
            open_time=bucket_start,
            open=price,
            high=price,
            low=price,
            close=price,
            volume=volume,
        )
    return Candle(
        open_time=bar.open_time,
        open=bar.open,
        high=max(bar.high, price),
        low=min(bar.low, price),
        close=price,
        volume=_sum_volumes((bar.volume, volume)),
    )
