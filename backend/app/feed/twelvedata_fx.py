"""Parser và bộ gộp nến tạm thời cho Twelve Data FX (EUR/USD M1).

Dựa trên payload thật đã chụp ở Gate B (`gate-b-twelvedata-redacted.json`):
- REST `/time_series?symbol=EUR/USD&interval=1min&timezone=UTC&order=asc` trả
  `{"meta": ..., "values": [{"datetime": "2026-12-21 11:30:00", "open": ..., "high": ..., "low": ..., "close": ...}], "status": "ok"}`.
  FX spot không có trường `volume` → mặc định `Decimal(0)`.
- Chỉ đánh dấu nến đã chốt (`is_final=True`) khi `open_time + 60 <= now_utc` (phút đã khép hẳn).
- WebSocket `wss://ws.twelvedata.com/v1/quotes/price` gửi `{"event": "price", "symbol": "EUR/USD", "timestamp": 1797852660, "price": 1.07088}`.
  Không có `bid`/`ask`, và `timestamp` bị làm tròn về đầu phút UTC.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.market_data.intraday_synthetic import Candle

_ZERO = Decimal(0)

# Gói Twelve Data Basic miễn phí hỗ trợ tối đa 8 slot WebSocket đồng thời.
TWELVEDATA_MAX_FREE_WS_SYMBOLS = 8

# Ánh xạ mã IPRM -> mã Twelve Data được hỗ trợ ở gói miễn phí (4 Forex + ETF/Cổ phiếu Mỹ).
TWELVEDATA_SYMBOL_MAP: dict[str, str] = {
    "EURUSD": "EUR/USD",
    "USDJPY": "USD/JPY",
    "GBPUSD": "GBP/USD",
    "AUDUSD": "AUD/USD",
    "SPY": "SPY",
    "AAPL": "AAPL",
    "NVDA": "NVDA",
    "TSLA": "TSLA",
    "MSFT": "MSFT",
}


@dataclass(frozen=True, slots=True)
class TwelveDataQuote:
    symbol: str
    time: datetime  # Mốc phút UTC do Twelve Data gửi (có thể lặp lại trong cùng một phút)
    price: Decimal
    received_at: datetime  # Thời điểm backend nhận gói UTC (dùng kiểm tra freshness/stale)


def parse_twelvedata_datetime(raw: str) -> datetime:
    """Chuyển chuỗi thời gian UTC của Twelve Data (`YYYY-MM-DD HH:MM:SS` hoặc ISO) sang datetime UTC."""
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_twelvedata_ws_message(
    raw: str, *, received_at: datetime | None = None
) -> TwelveDataQuote | None:
    """Phân tích một frame JSON từ Twelve Data WS. Bỏ qua `subscribe-status`, `heartbeat` và lỗi."""
    try:
        payload = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(payload, dict) or payload.get("event") != "price":
        return None
    symbol = payload.get("symbol")
    raw_ts = payload.get("timestamp")
    raw_price = payload.get("price")
    if not isinstance(symbol, str) or raw_ts is None or raw_price is None:
        return None
    try:
        if isinstance(raw_ts, bool):
            return None
        ts_epoch = int(raw_ts)
        if ts_epoch <= 0:
            return None
        price = Decimal(str(raw_price))
        if price <= 0 or not price.is_finite():
            return None
    except Exception:
        return None
    ts = datetime.fromtimestamp(ts_epoch, UTC)
    recv = (received_at or datetime.now(UTC)).astimezone(UTC)
    return TwelveDataQuote(symbol=symbol.strip(), time=ts, price=price, received_at=recv)


def parse_twelvedata_m1_candles(
    payload: dict[str, Any], *, now_utc: datetime | None = None
) -> list[Candle]:
    """Lấy danh sách nến M1 ĐÃ KHÉP HẲN (`open_time + 60 <= now_utc`) từ REST `/time_series`.

    Trường `volume` bị thiếu trên FX spot sẽ lưu `Decimal(0)`.
    """
    if payload.get("status") != "ok":
        return []
    rows = payload.get("values")
    if not isinstance(rows, list):
        return []
    cutoff = int((now_utc or datetime.now(UTC)).astimezone(UTC).timestamp())
    by_open: dict[int, Candle] = {}
    for item in rows:
        if not isinstance(item, dict):
            continue
        raw_dt = item.get("datetime")
        if not isinstance(raw_dt, str):
            continue
        try:
            open_time = int(parse_twelvedata_datetime(raw_dt).timestamp())
            open_time -= open_time % 60
            # Bỏ qua nến phút đang mở: chỉ trả các nến đã hoàn tất hẳn.
            if open_time + 60 > cutoff:
                continue
            o = Decimal(str(item["open"]))
            h = Decimal(str(item["high"]))
            lo = Decimal(str(item["low"]))
            c = Decimal(str(item["close"]))
            raw_vol = item.get("volume")
            vol = _ZERO if raw_vol in (None, "") else Decimal(str(raw_vol))
            if (
                lo <= 0
                or h < lo
                or o < lo
                or o > h
                or c < lo
                or c > h
                or vol < 0
                or not (o.is_finite() and h.is_finite() and lo.is_finite() and c.is_finite() and vol.is_finite())
            ):
                continue
        except Exception:
            continue
        by_open[open_time] = Candle(open_time=open_time, open=o, high=h, low=lo, close=c, volume=vol)
    return [by_open[k] for k in sorted(by_open)]


class TwelveDataCandleBuilder:
    """Gộp tick WS của Twelve Data thành nến M1 tạm thời theo bucket phút UTC.

    Do `timestamp` WS của Twelve Data làm tròn về đầu phút, các tick có cùng `bucket`
    cập nhật `close` theo thứ tự nhận (`>=`). Tick từ phút CŨ hơn phút đang mở bị bỏ qua
    và không bao giờ kéo `close` lùi về phút trước.
    """

    def __init__(self) -> None:
        self._current: Candle | None = None
        self._last_closed: Candle | None = None

    def pop_closed(self) -> Candle | None:
        """Trả về và xóa nến của phút vừa khép lại khi tick bước sang phút mới (nếu có)."""
        closed = self._last_closed
        self._last_closed = None
        return closed

    def update(self, quote: TwelveDataQuote) -> Candle | None:
        """Cập nhật nến tạm với tick mới. Trả None nếu tick thuộc phút cũ hơn phút đang mở."""
        bucket = int(quote.time.timestamp())
        bucket -= bucket % 60
        price = quote.price

        if self._current is None:
            self._current = Candle(open_time=bucket, open=price, high=price, low=price, close=price, volume=_ZERO)
            return self._current

        if bucket < self._current.open_time:
            return None

        if bucket > self._current.open_time:
            self._last_closed = self._current
            self._current = Candle(open_time=bucket, open=price, high=price, low=price, close=price, volume=_ZERO)
            return self._current

        cur = self._current
        self._current = Candle(
            open_time=cur.open_time,
            open=cur.open,
            high=max(cur.high, price),
            low=min(cur.low, price),
            close=price,
            volume=_ZERO,
        )
        return self._current
