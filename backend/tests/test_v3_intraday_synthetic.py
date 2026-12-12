"""Nến mô phỏng xác định (v3 Task 15). Thuần, không cần PostgreSQL.

- Cùng đầu vào cho cùng kết quả, kể cả giữa các tiến trình khác hạt giống băm.
- Cận UTC: end là cận trên loại trừ, nến cuối mở tại end - step, end không thẳng hàng thì từ chối.
- Thứ tự tăng dần, OHLCV hợp lệ, giá đóng của nến cuối bằng neo.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.market_data.intraday_synthetic import Candle, next_price, walk_candles

BACKEND_DIR = Path(__file__).resolve().parents[1]
END = datetime(2026, 12, 12, 8, 0, tzinfo=UTC)
END_EPOCH = int(END.timestamp())
ANCHOR = Decimal("47000")


def _as_rows(candles: list[Candle]) -> list[list[object]]:
    return [
        [c.open_time, str(c.open), str(c.high), str(c.low), str(c.close), str(c.volume)] for c in candles
    ]


def test_walk_candles_is_repeatable_in_process() -> None:
    first = walk_candles("BTCUSDT", ANCHOR, END, 50, 60)
    assert first == walk_candles("BTCUSDT", ANCHOR, END, 50, 60)


def test_walk_candles_matches_across_processes_with_other_hash_seed() -> None:
    code = (
        "import json;from datetime import UTC,datetime;from decimal import Decimal;"
        "from app.market_data.intraday_synthetic import walk_candles;"
        "out=walk_candles('BTCUSDT',Decimal('47000'),datetime(2026,12,12,8,0,tzinfo=UTC),50,60);"
        "print(json.dumps([[c.open_time,str(c.open),str(c.high),str(c.low),str(c.close),str(c.volume)] for c in out]))"
    )
    env = {**os.environ, "PYTHONHASHSEED": "20260412", "PYTHONUTF8": "1"}
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND_DIR, env=env, capture_output=True, text=True, check=True
    )
    assert json.loads(done.stdout) == _as_rows(walk_candles("BTCUSDT", ANCHOR, END, 50, 60))


def test_walk_candles_open_times_are_ascending_and_end_is_exclusive() -> None:
    candles = walk_candles("BTCUSDT", ANCHOR, END, 50, 60)
    assert len(candles) == 50
    assert [c.open_time for c in candles] == [END_EPOCH - (50 - i) * 60 for i in range(50)]
    assert candles[-1].open_time == END_EPOCH - 60
    assert all(c.open_time < END_EPOCH for c in candles)


def test_walk_candles_rejects_end_not_aligned_to_step() -> None:
    misaligned = datetime(2026, 12, 12, 8, 0, 30, tzinfo=UTC)
    with pytest.raises(ValueError):
        walk_candles("BTCUSDT", ANCHOR, misaligned, 10, 60)


def test_walk_candles_last_close_is_anchor_and_open_continues_previous_close() -> None:
    candles = walk_candles("XAUUSD", Decimal("3730"), END, 30, 3600)
    assert candles[-1].close == Decimal("3730")
    assert all(candles[i].open == candles[i - 1].close for i in range(1, len(candles)))


def test_walk_candles_ohlcv_is_valid_for_every_candle() -> None:
    for symbol, anchor in (("BTCUSDT", ANCHOR), ("EURUSD", Decimal("1.08")), ("SPX", Decimal("5800"))):
        for c in walk_candles(symbol, anchor, END, 200, 60):
            assert all(isinstance(v, Decimal) for v in (c.open, c.high, c.low, c.close, c.volume))
            assert c.low > 0
            assert c.low <= min(c.open, c.close)
            assert max(c.open, c.close) <= c.high
            assert c.volume >= 0


def test_walk_candles_differs_by_symbol() -> None:
    btc = walk_candles("BTCUSDT", ANCHOR, END, 20, 60)
    eth = walk_candles("ETHUSDT", ANCHOR, END, 20, 60)
    assert [c.close for c in btc] != [c.close for c in eth]


def test_next_price_is_repeatable_and_positive() -> None:
    price = next_price("BTCUSDT", ANCHOR, END)
    assert isinstance(price, Decimal)
    assert price == next_price("BTCUSDT", ANCHOR, END)
    assert price > 0


MAX_PRICE = Decimal("9999999999999999.99999999")  # trần NUMERIC(24, 8)


def _assert_fits_numeric_24_8(c: Candle) -> None:
    for value in (c.open, c.high, c.low, c.close):
        assert value <= MAX_PRICE
        assert value.as_tuple().exponent >= -8  # không quá 8 chữ số lẻ
    assert 0 < c.low <= min(c.open, c.close) <= max(c.open, c.close) <= c.high <= MAX_PRICE
    assert c.volume >= 0


def test_walk_candles_anchor_at_storage_ceiling_stays_within_numeric() -> None:
    # Hồi quy: giá neo sát trần làm tròn lên 10000000000000000, vượt NUMERIC(24, 8).
    (candle,) = walk_candles("BTCUSDT", MAX_PRICE, datetime(2026, 12, 12, tzinfo=UTC), 1, 60)
    _assert_fits_numeric_24_8(candle)


@pytest.mark.parametrize("step", [60, 3600, 86400])
def test_walk_candles_chain_at_storage_ceiling_links_open_to_previous_close(step: int) -> None:
    candles = walk_candles("BTCUSDT", MAX_PRICE, datetime(2026, 12, 12, tzinfo=UTC), 60, step)
    for c in candles:
        _assert_fits_numeric_24_8(c)
    assert all(candles[i].open == candles[i - 1].close for i in range(1, len(candles)))


def test_next_price_moves_little_and_depends_on_timestamp() -> None:
    seen = set()
    for minute in range(5):
        ts = datetime(2026, 12, 12, 8, minute, tzinfo=UTC)
        price = next_price("BTCUSDT", ANCHOR, ts)
        assert abs(price - ANCHOR) / ANCHOR <= Decimal("0.01")
        seen.add(price)
    assert len(seen) > 1
