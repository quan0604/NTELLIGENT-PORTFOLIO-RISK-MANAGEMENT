"""Độ biến động của tổ hợp cho "Thử trước khi mua" (v3). Thuần tính toán, không đụng database.

Quy ước:
- Lợi suất ngày là close(t) / close(t-1) - 1, chỉ tính trên các ngày mà mọi mã trong tổ hợp đều có giá.
- Biến động là độ lệch chuẩn mẫu của Σ tỷ trọng × lợi suất, quy ra năm (√252) và tính theo phần trăm.
- Tiền mặt là phần tỷ trọng còn lại với lợi suất 0, nên tổng tỷ trọng mã có thể nhỏ hơn 1.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MIN_RETURNS = 20
WINDOW = 60
TRADING_DAYS = 252
ZERO = Decimal(0)
PERCENT = Decimal("0.01")


def aligned_returns(
    closes: Mapping[str, Mapping[date, Decimal]], window: int = WINDOW
) -> dict[str, list[Decimal]]:
    """Lợi suất ngày trên các ngày mà mọi mã cùng có giá, lấy `window` lợi suất cuối."""
    if not closes:
        return {}
    common = sorted(set.intersection(*(set(series) for series in closes.values())))[-(window + 1) :]
    return {
        key: [series[after] / series[before] - 1 for before, after in zip(common, common[1:])]
        for key, series in closes.items()
    }


def weighted_volatility(
    returns: Mapping[str, Sequence[Decimal]], weights: Mapping[str, Decimal]
) -> Decimal | None:
    """Biến động năm (%) của tổ hợp. Không có mã nào thì 0.00. Dưới MIN_RETURNS lợi suất chung thì None."""
    if not weights:
        return Decimal("0.00")
    count = min(len(returns.get(key, ())) for key in weights)
    if count < MIN_RETURNS:
        return None
    series = [
        sum((weights[key] * returns[key][-count + index] for key in weights), ZERO) for index in range(count)
    ]
    mean = sum(series, ZERO) / count
    variance = sum(((value - mean) ** 2 for value in series), ZERO) / (count - 1)
    annual = variance.sqrt() * Decimal(TRADING_DAYS).sqrt() * 100
    return annual.quantize(PERCENT, rounding=ROUND_HALF_UP)
