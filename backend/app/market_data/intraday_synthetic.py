"""Nến mô phỏng xác định cho bàn biểu đồ (v3 Task 15). Không phải dữ liệu thị trường.

- Cùng đầu vào cho cùng kết quả giữa các tiến trình: hạt giống là chuỗi (random.Random với str), không dùng băm.
- walk_candles: `end` là cận trên loại trừ, nến cuối mở tại end - step; giá đóng nến cuối bằng `anchor`.
  open của mỗi nến bằng close của nến trước, nên chuỗi liên tục.
- Mọi giá nằm trên lưới bước theo mức độ lớn của `anchor` (tối đa 5 chữ số có nghĩa), kẹp trong NUMERIC(24,8).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal

_MIN_STEP = Decimal("0.00000001")  # NUMERIC(24, 8)
_MAX_PRICE = Decimal("9999999999999999.99999999")  # trần NUMERIC(24, 8)


@dataclass(frozen=True, slots=True)
class Candle:
    open_time: int  # epoch giây UTC, đầu ô
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


def _step(price: Decimal) -> Decimal:
    """Bước lưới giữ 5 chữ số có nghĩa: 47000 → 1; 1.08 → 0,0001; 0,55 → 0,00001."""
    return max(Decimal(10) ** (price.adjusted() - 4), _MIN_STEP)


def _scale(step_seconds: int) -> float:
    """Biên độ biến động tương đối một ô: tăng theo căn bậc hai khung, chặn ở 2%."""
    return min(0.02, 0.0015 * math.sqrt(step_seconds / 60))


def _fit(value: Decimal, step: Decimal, rounding: str) -> Decimal:
    """Làm tròn theo bước rồi kẹp dưới trần NUMERIC(24, 8). Làm tròn lên có thể vượt trần, nên kẹp sau khi làm tròn."""
    return min(value.quantize(step, rounding=rounding), _MAX_PRICE)


def walk_candles(symbol: str, anchor: Decimal, end: datetime, count: int, step_seconds: int) -> list[Candle]:
    """`count` nến khung `step_seconds` kết thúc trước `end` (loại trừ), tăng dần theo open_time."""
    if count < 1:
        raise ValueError("count phải từ 1 trở lên")
    end_epoch = int(end.timestamp())
    if end_epoch % step_seconds != 0:
        raise ValueError("end phải thẳng hàng với khung giờ")
    step = _step(anchor)
    scale = _scale(step_seconds)

    out: list[Candle] = []
    carry = _fit(anchor, step, ROUND_HALF_UP)  # giá đóng của nến cuối, đã nằm trong giới hạn lưu trữ
    for index in range(count - 1, -1, -1):
        open_time = end_epoch - (count - index) * step_seconds
        rng = random.Random(f"candle:{symbol}:{step_seconds}:{open_time}")
        move = Decimal(str(round(1 + rng.uniform(-scale, scale), 8)))
        # Giá mở và đóng được làm tròn và kẹp trước; high và low chỉ tính từ hai giá này.
        close = carry
        open_ = max(_fit(close / move, step, ROUND_HALF_UP), step)
        body_high, body_low = max(open_, close), min(open_, close)
        high = _fit(body_high * Decimal(str(round(1 + rng.uniform(0, scale), 8))), step, ROUND_CEILING)
        low = max(_fit(body_low * Decimal(str(round(1 - rng.uniform(0, scale), 8))), step, ROUND_FLOOR), step)
        volume = (Decimal(rng.randrange(1_000, 500_000)) / Decimal(100)).quantize(_MIN_STEP)
        out.append(Candle(open_time=open_time, open=open_, high=max(high, body_high), low=min(low, body_low),
                          close=close, volume=volume))
        carry = open_
    return out[::-1]


def next_price(symbol: str, last: Decimal, ts: datetime) -> Decimal:
    """Giá kế tiếp cho một lần cập nhật tại `ts`. Cùng đầu vào cho cùng kết quả giữa các tiến trình."""
    step = _step(last)
    rng = random.Random(f"tick:{symbol}:{int(ts.timestamp())}")
    factor = Decimal(str(round(1 + rng.uniform(-0.0005, 0.0005), 8)))
    return min(max((last * factor).quantize(step, rounding=ROUND_HALF_UP), step), _MAX_PRICE)
