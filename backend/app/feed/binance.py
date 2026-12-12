"""Phân tích thông điệp kline Binance và địa chỉ luồng (v3 Task 20). Thuần: không mạng, không cơ sở dữ liệu.

Chỉ dữ liệu công khai. Thông điệp sai hoặc không phải kline trả về None, không ném lỗi.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

BASE_INTERVALS: tuple[str, ...] = ("1m", "1h", "1d")
INTERVAL_SECONDS: dict[str, int] = {"1m": 60, "1h": 3600, "1d": 86400}


@dataclass(frozen=True, slots=True)
class KlineEvent:
    source_symbol: str
    interval: str
    open_time: int  # epoch giây UTC, đầu nến
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    is_final: bool  # x = true: nến đã đóng
    event_time: int  # mili giây; với nến REST là mili giây đóng nến


def stream_name(source_symbol: str, interval: str) -> str:
    return f"{source_symbol.lower()}@kline_{interval}"


def stream_url(base: str, source_symbols: Iterable[str], intervals: Sequence[str] = BASE_INTERVALS) -> str:
    """base kết thúc bằng `streams=`; các luồng nối bằng dấu `/`, tên viết thường."""
    streams = [stream_name(symbol, interval) for symbol in source_symbols for interval in intervals]
    return base + "/".join(streams)


def _decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = Decimal(str(value))
    except ArithmeticError:
        return None
    return number if number.is_finite() else None


def _integer(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _prices(o: Any, h: Any, low: Any, c: Any, v: Any) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal] | None:
    """Kiểm tra OHLCV như ràng buộc của bảng candles: 0 < low <= min(o, c) <= max(o, c) <= high, v >= 0."""
    open_, high, low_, close, volume = _decimal(o), _decimal(h), _decimal(low), _decimal(c), _decimal(v)
    if open_ is None or high is None or low_ is None or close is None or volume is None:
        return None
    if min(open_, high, low_, close) <= 0 or volume < 0:
        return None
    if not (low_ <= min(open_, close) and max(open_, close) <= high):
        return None
    return open_, high, low_, close, volume


def parse_kline_message(raw: str) -> KlineEvent | None:
    """Nhận thông điệp dạng trực tiếp hoặc ghép (`{"stream":..., "data":{...}}`)."""
    try:
        doc = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    data = doc.get("data", doc)
    if not isinstance(data, dict) or data.get("e") != "kline":
        return None
    k = data.get("k")
    if not isinstance(k, dict):
        return None

    symbol = k.get("s")
    interval = k.get("i")
    if not isinstance(symbol, str) or not symbol or interval not in BASE_INTERVALS:
        return None
    open_ms = _integer(k.get("t"))
    event_ms = _integer(data.get("E"))
    is_final = k.get("x")
    if open_ms is None or event_ms is None or not isinstance(is_final, bool):
        return None
    prices = _prices(k.get("o"), k.get("h"), k.get("l"), k.get("c"), k.get("v"))
    if prices is None:
        return None
    open_, high, low, close, volume = prices
    return KlineEvent(
        source_symbol=symbol.upper(),
        interval=interval,
        open_time=open_ms // 1000,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
        is_final=is_final,
        event_time=event_ms,
    )


def parse_rest_klines(raw: str, *, source_symbol: str, interval: str, now_ms: int) -> list[KlineEvent]:
    """Nến lịch sử REST: chỉ giữ nến đã đóng (mili giây đóng < now_ms); dòng hỏng bị bỏ qua."""
    try:
        rows = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(rows, list) or interval not in BASE_INTERVALS:
        return []

    events: list[KlineEvent] = []
    for row in rows:
        if not isinstance(row, list) or len(row) < 7:
            continue
        open_ms = _integer(row[0])
        close_ms = _integer(row[6])
        prices = _prices(row[1], row[2], row[3], row[4], row[5])
        if open_ms is None or close_ms is None or prices is None or close_ms >= now_ms:
            continue
        open_, high, low, close, volume = prices
        events.append(
            KlineEvent(
                source_symbol=source_symbol.upper(),
                interval=interval,
                open_time=open_ms // 1000,
                open=open_,
                high=high,
                low=low,
                close=close,
                volume=volume,
                is_final=True,
                event_time=close_ms,
            )
        )
    return events
