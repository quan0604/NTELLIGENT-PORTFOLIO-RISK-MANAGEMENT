"""Tỷ giá cuối ngày, tuổi tối đa 5 ngày lịch và trạng thái `missing_fx` (đặc tả 02 mục 2.2).

Bảng `fx_rates` chỉ lưu một chiều gốc `(base, quote, rate_date)`: `rate` là số
đơn vị `quote` cho 1 đơn vị `base`. Chiều ngược tính từ cặp gốc, giữ 12 chữ số
thập phân. Module thuần, không I/O.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext

ZERO = Decimal("0")
ONE = Decimal("1")
MAX_STALE_DAYS = 5
INVERSE_PLACES = 12
STATUS_OK = "ok"
STATUS_MISSING_FX = "missing_fx"


@dataclass(frozen=True, slots=True)
class FxRate:
    base: str
    quote: str
    rate_date: date
    rate: Decimal
    is_simulated: bool = True

    def __post_init__(self) -> None:
        if self.base == self.quote:
            raise ValueError("Cặp tỷ giá phải có hai đồng tiền khác nhau.")
        if not self.rate.is_finite() or self.rate <= ZERO:
            raise ValueError("Tỷ giá phải dương.")


@dataclass(frozen=True, slots=True)
class FxLookup:
    """Kết quả tra tỷ giá cho `base → quote` tại một ngày định giá."""

    base: str
    quote: str
    valuation_date: date
    status: str
    rate: Decimal | None
    rate_date: date | None
    age_days: int | None
    inverted: bool = False

    @property
    def is_missing(self) -> bool:
        return self.status != STATUS_OK

    def missing_entry(self) -> dict[str, str]:
        return {"base": self.base, "quote": self.quote, "date": self.valuation_date.isoformat()}


def _inverse(rate: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        value = ONE / rate
    return value.quantize(Decimal(1).scaleb(-INVERSE_PLACES))


def lookup(
    rates: Iterable[FxRate],
    base: str,
    quote: str,
    valuation_date: date,
    *,
    max_stale_days: int = MAX_STALE_DAYS,
) -> FxLookup:
    """Tra `base → quote` tại `valuation_date`: bản ghi gần nhất có `rate_date <= ngày`.

    Ngày thứ `max_stale_days` vẫn hợp lệ; quá hạn thì trả `missing_fx`, kèm
    `rate_date` của bản ghi quá hạn để báo cáo.
    """

    if base == quote:
        return FxLookup(base, quote, valuation_date, STATUS_OK, ONE, valuation_date, 0)

    direct: list[FxRate] = []
    reverse: list[FxRate] = []
    for item in rates:
        if item.rate_date > valuation_date:
            continue
        if item.base == base and item.quote == quote:
            direct.append(item)
        elif item.base == quote and item.quote == base:
            reverse.append(item)

    candidates = [(item, False) for item in direct] + [(item, True) for item in reverse]
    if not candidates:
        return FxLookup(base, quote, valuation_date, STATUS_MISSING_FX, None, None, None)

    # Bản ghi mới nhất thắng; khi trùng ngày, cặp trực tiếp được ưu tiên.
    chosen, inverted = max(candidates, key=lambda pair: (pair[0].rate_date, not pair[1]))
    age = (valuation_date - chosen.rate_date).days
    if age > max_stale_days:
        return FxLookup(base, quote, valuation_date, STATUS_MISSING_FX, None, chosen.rate_date, age)
    rate = _inverse(chosen.rate) if inverted else chosen.rate
    return FxLookup(base, quote, valuation_date, STATUS_OK, rate, chosen.rate_date, age, inverted)
