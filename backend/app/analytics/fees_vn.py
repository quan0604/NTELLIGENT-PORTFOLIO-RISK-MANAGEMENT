"""Phí môi giới và thuế bán cho thị trường Việt Nam (T26, đặc tả 02 mục 1.3).

Module thuần: không đọc DB, không gọi mạng. Mọi phép tính giữ Decimal đầy đủ;
làm tròn `ROUND_HALF_UP` một lần, tại biên API, qua `round_api`.

Biểu phí được chọn theo sàn niêm yết và `effective_from`. Sàn không có biểu phí
(ví dụ mã Mỹ trong demo) thì phí và thuế bằng 0.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
_DECIMAL_PLACES = {"VND": 0, "USD": 2}


class FeeScheduleNotFound(LookupError):
    """Không có biểu phí hiệu lực cho sàn và ngày giao dịch."""


@dataclass(frozen=True, slots=True)
class FeeSchedule:
    exchange_mic: str
    broker_code: str
    buy_rate: Decimal
    sell_rate: Decimal
    min_fee: Decimal
    sell_tax_rate: Decimal
    effective_from: date

    def __post_init__(self) -> None:
        for name in ("buy_rate", "sell_rate", "min_fee", "sell_tax_rate"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value < ZERO:
                raise ValueError(f"{name} phải là Decimal không âm.")


def select_schedule(
    schedules: Iterable[FeeSchedule],
    trade_date: date,
    *,
    exchange_mic: str,
    broker_code: str | None = None,
) -> FeeSchedule:
    """Chọn biểu phí mới nhất có `effective_from <= trade_date` cho sàn đã cho."""

    candidates = [
        item
        for item in schedules
        if item.exchange_mic == exchange_mic
        and item.effective_from <= trade_date
        and (broker_code is None or item.broker_code == broker_code)
    ]
    if not candidates:
        raise FeeScheduleNotFound(f"Không có biểu phí cho {exchange_mic} ngày {trade_date.isoformat()}.")
    return max(candidates, key=lambda item: item.effective_from)


def broker_fee(gross: Decimal, schedule: FeeSchedule, *, sell: bool) -> Decimal:
    """Phí môi giới = max(giá trị khớp × tỷ lệ, min_fee)."""

    rate = schedule.sell_rate if sell else schedule.buy_rate
    return max(gross * rate, schedule.min_fee)


def sell_tax(gross: Decimal, schedule: FeeSchedule) -> Decimal:
    """Thuế chuyển nhượng tính trên giá trị bán gộp (Điều 54 NĐ 253/2026/NĐ-CP)."""

    return gross * schedule.sell_tax_rate


def round_api(value: Decimal, currency: str) -> Decimal:
    """Làm tròn một lần tại biên API: VND 0 chữ số, USD 2 chữ số, ROUND_HALF_UP."""

    try:
        places = _DECIMAL_PLACES[currency]
    except KeyError as exc:
        raise ValueError(f"Tiền không hỗ trợ: {currency}") from exc
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
