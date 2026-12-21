"""Parser và bộ gộp nến tạm thời cho OANDA v20 (EUR_USD M1, giá mid = (bid + ask) / 2)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.market_data.intraday_synthetic import Candle

_TWO = Decimal(2)
_FRAC_RE = re.compile(r"\.(\d+)(?=Z$|[+-]\d{2}:\d{2}$)")


@dataclass(frozen=True, slots=True)
class OandaQuote:
    instrument: str
    time: datetime
    bid: Decimal
    ask: Decimal
    mid: Decimal


def parse_oanda_time(raw: str) -> datetime:
    """Chuyển chuỗi RFC3339 có phần nano giây của OANDA sang datetime UTC (cắt còn micro giây)."""
    normalized = _FRAC_RE.sub(lambda m: "." + (m.group(1) + "000000")[:6], raw.strip())
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_price_line(raw: str) -> OandaQuote | None:
    """Phân tích một dòng JSON từ `/v3/accounts/{id}/pricing/stream`. Bỏ qua HEARTBEAT và gói lỗi."""
    try:
        payload = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(payload, dict) or payload.get("type") != "PRICE":
        return None
    instrument = payload.get("instrument")
    raw_time = payload.get("time")
    bids = payload.get("bids")
    asks = payload.get("asks")
    if (
        not isinstance(instrument, str)
        or not isinstance(raw_time, str)
        or not isinstance(bids, list)
        or not bids
        or not isinstance(asks, list)
        or not asks
    ):
        return None
    try:
        bid = Decimal(str(bids[0]["price"]))
        ask = Decimal(str(asks[0]["price"]))
        if bid <= 0 or ask <= 0 or ask < bid:
            return None
        ts = parse_oanda_time(raw_time)
    except Exception:
        return None
    return OandaQuote(instrument=instrument, time=ts, bid=bid, ask=ask, mid=(bid + ask) / _TWO)


def parse_m1_candles(payload: dict[str, Any]) -> list[Candle]:
    """Lấy danh sách nến M1 mid ĐÃ HOÀN TẤT (`complete=True`) từ REST `/v3/instruments/{instrument}/candles`."""
    rows = payload.get("candles")
    if not isinstance(rows, list):
        return []
    out: list[Candle] = []
    for item in rows:
        if not isinstance(item, dict) or item.get("complete") is not True:
            continue
        mid = item.get("mid")
        raw_time = item.get("time")
        if not isinstance(mid, dict) or not isinstance(raw_time, str):
            continue
        try:
            open_time = int(parse_oanda_time(raw_time).timestamp())
            open_time -= open_time % 60
            o = Decimal(str(mid["o"]))
            h = Decimal(str(mid["h"]))
            lo = Decimal(str(mid["l"]))
            c = Decimal(str(mid["c"]))
            vol = Decimal(str(item.get("volume", 0)))
            if lo <= 0 or vol < 0:
                continue
        except Exception:
            continue
        out.append(Candle(open_time=open_time, open=o, high=h, low=lo, close=c, volume=vol))
    out.sort(key=lambda bar: bar.open_time)
    return out


class OandaCandleBuilder:
    """Gộp tick giá mid thành nến 1 phút tạm thời theo bucket phút UTC (chỉ dùng cho nến đang mở).

    Gói trễ của phút cũ bị bỏ qua; gói trễ trong CÙNG một phút vẫn cập nhật high/low/volume nhưng
    KHÔNG kéo `close` lùi về giá của tick có timestamp cũ hơn.
    """

    def __init__(self) -> None:
        self._current: Candle | None = None
        self._open_ts: datetime | None = None
        self._latest_ts: datetime | None = None
        self._last_closed: Candle | None = None

    def pop_closed(self) -> Candle | None:
        """Trả về và xóa nến của phút vừa khép lại khi tick bước sang phút mới (nếu có)."""
        closed = self._last_closed
        self._last_closed = None
        return closed

    def update(self, quote: OandaQuote) -> Candle:
        bucket = int(quote.time.timestamp())
        bucket -= bucket % 60
        price = quote.mid
        cur = self._current
        if cur is None or bucket > cur.open_time:
            if cur is not None and bucket > cur.open_time:
                self._last_closed = cur
            self._current = Candle(open_time=bucket, open=price, high=price, low=price, close=price, volume=Decimal(1))
            self._open_ts = quote.time
            self._latest_ts = quote.time
            return self._current
        if bucket < cur.open_time:
            # Gói trễ của phút cũ: không kéo lùi nến đang mở.
            return cur
        new_open = cur.open
        if self._open_ts is None or quote.time < self._open_ts:
            new_open = price
            self._open_ts = quote.time
        new_close = cur.close
        if self._latest_ts is None or quote.time >= self._latest_ts:
            new_close = price
            self._latest_ts = quote.time
        self._current = Candle(
            open_time=cur.open_time,
            open=new_open,
            high=max(cur.high, price),
            low=min(cur.low, price),
            close=new_close,
            volume=cur.volume + Decimal(1),
        )
        return self._current
