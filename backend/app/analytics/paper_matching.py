"""Khớp lệnh giấy và hiệu suất nhóm (V2B3 · E8, FX-6, đặc tả 02 mục 5).

Module thuần: không đọc cơ sở dữ liệu, không gọi mạng, không đọc đồng hồ. Mọi phép tính giữ `Decimal` đầy đủ; làm
tròn chỉ xảy ra tại biên API (`to_api_money`, `to_api_percent`).

Quy tắc chính:
- Lệnh đặt trước cutoff của sàn (theo múi giờ sàn) khớp ở phiên cùng ngày nếu ngày đó là phiên giao dịch; bằng hoặc
  sau cutoff, hoặc ngày không phải phiên, khớp ở phiên giao dịch kế tiếp sau ngày đặt.
- Khớp theo giá đóng cửa của phiên khớp. Không có khớp một phần.
- Kiểm theo thứ tự: lô (`quantity` dương và là bội số của lot_size), rồi tiền hoặc số lượng tại thời điểm khớp.
- Thiếu giá đóng cửa của phiên khớp: lệnh chờ; sau MAX_PENDING_SESSIONS phiên vẫn thiếu thì từ chối `missing_prices`.
- Phí và thuế lấy từ biểu phí của sàn (`fees_vn`).
- Hiệu suất: NAV tại phiên đầu của kỳ là gốc; TWR là tích các tỷ suất theo phiên kể từ phiên đầu; MDD là sụt giảm
  lớn nhất so với đỉnh NAV đã đạt, tính từ phiên đầu. Không có dòng vốn ngoài sau vốn ban đầu.
- Thứ hạng: TWR giảm dần, rồi MDD tăng dần, rồi thời điểm tham gia sớm hơn.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from app.analytics.fees_vn import FeeSchedule, broker_fee, round_api, sell_tax

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")
MAX_PENDING_SESSIONS = 3
PERCENT_PLACES = Decimal("0.01")

REJECT_INVALID_LOT = "invalid_lot_size"
REJECT_INSUFFICIENT_CASH = "insufficient_cash"
REJECT_INSUFFICIENT_QUANTITY = "insufficient_quantity"
REJECT_MISSING_PRICES = "missing_prices"
REJECT_INVALID_TICK = "invalid_price_tick"
REJECT_PRICE_OUT_OF_BAND = "price_out_of_band"
REJECT_MISSING_REFERENCE_PRICE = "missing_reference_price"
REJECT_MISSING_PRICE_RULE = "missing_price_rule"


class PaperInputError(ValueError):
    """Đầu vào engine không hợp lệ (lệch lịch, thiếu sàn, số lượng không dương)."""


@dataclass(frozen=True, slots=True)
class Cutoff:
    """Cutoff của sàn: giờ đóng theo múi giờ sàn. Đọc từ cấu hình sàn, không hard-code."""

    timezone: ZoneInfo
    close: time


@dataclass(frozen=True, slots=True)
class OrderIn:
    order_id: str
    user: str
    asset: str
    side: str
    quantity: Decimal
    placed_at: datetime
    seq: int = 0


@dataclass(frozen=True, slots=True)
class Fill:
    """Kết quả một lệnh. `status` là `filled`, `rejected` hoặc `pending` (chưa đến lúc quyết định)."""

    order_id: str
    user: str
    asset: str
    side: str
    quantity: Decimal
    status: str
    target_session: date | None
    fill_session: date | None = None
    fill_price: Decimal | None = None
    fee: Decimal | None = None
    tax: Decimal | None = None
    reason: str | None = None


@dataclass(slots=True)
class UserState:
    cash: Decimal
    positions: dict[str, Decimal] = field(default_factory=dict)

    def copy(self) -> UserState:
        return UserState(cash=self.cash, positions=dict(self.positions))


@dataclass(frozen=True, slots=True)
class MatchResult:
    fills: list[Fill]
    states: dict[str, UserState]


@dataclass(frozen=True, slots=True)
class TickBand:
    """Vùng bước giá: từ `min_price` (gồm) trở lên dùng bước `tick`, đến khi sang vùng kế tiếp."""

    min_price: Decimal
    tick: Decimal


@dataclass(frozen=True, slots=True)
class PriceRule:
    """Quy tắc giá của một loại chứng khoán trên sàn, phiên thường. Hiệu lực từ `effective_from` (gồm) đến
    `effective_to` (không gồm). `bands` sắp tăng theo `min_price`, vùng đầu có `min_price` bằng 0."""

    asset_type: str
    lot_size: int
    band_pct: Decimal
    bands: tuple[TickBand, ...]
    effective_from: date
    effective_to: date | None = None


def applicable_rule(rules: Iterable[PriceRule], session: date) -> PriceRule | None:
    """Quy tắc có hiệu lực tại phiên `session`, hoặc None nếu không có quy tắc nào."""
    for rule in rules:
        if rule.effective_from <= session and (rule.effective_to is None or session < rule.effective_to):
            return rule
    return None


def tick_for(price: Decimal, bands: Sequence[TickBand]) -> Decimal:
    """Bước giá áp dụng cho mức giá `price`."""
    tick = bands[0].tick
    for band in bands:
        if price >= band.min_price:
            tick = band.tick
    return tick


def _round_to_tick(value: Decimal, direction: str, bands: Sequence[TickBand]) -> Decimal:
    tick = tick_for(value, bands)
    return (value / tick).to_integral_value(rounding=direction) * tick


def price_limits(reference: Decimal, rule: PriceRule) -> tuple[Decimal, Decimal]:
    """Sàn và trần của phiên, theo QĐ 22 Điều 32: trần làm tròn xuống, sàn làm tròn lên theo bước của mức giá
    kết quả; khoản 3 và 4 xử lý khi trần hoặc sàn trùng giá tham chiếu; khoản 5 khi tham chiếu bằng một bước."""
    unit = tick_for(reference, rule.bands)
    if reference == unit:
        return reference, reference + unit
    ceiling = _round_to_tick(reference * (ONE + rule.band_pct), ROUND_FLOOR, rule.bands)
    floor = _round_to_tick(reference * (ONE - rule.band_pct), ROUND_CEILING, rule.bands)
    if ceiling == reference:
        ceiling = reference + unit
    if floor == reference:
        floor = reference - unit
    if floor <= ZERO:
        floor = reference
    return floor, ceiling


def price_rejection(price: Decimal, reference: Decimal, rule: PriceRule) -> str | None:
    """Lý do từ chối mức giá khớp `price`, hoặc None nếu giá đúng bước và trong sàn, trần."""
    tick = tick_for(price, rule.bands)
    steps = price / tick
    if steps != steps.to_integral_value():
        return REJECT_INVALID_TICK
    floor, ceiling = price_limits(reference, rule)
    if price < floor or price > ceiling:
        return REJECT_PRICE_OUT_OF_BAND
    return None


def target_session(placed_at: datetime, sessions: Sequence[date], cutoff: Cutoff) -> date | None:
    """Phiên mục tiêu của lệnh. Trả None nếu không còn phiên nào sau ngày đặt trong lịch."""
    if placed_at.tzinfo is None:
        raise PaperInputError("placed_at phải có múi giờ.")
    local = placed_at.astimezone(cutoff.timezone)
    day = local.date()
    if local.time() < cutoff.close and day in set(sessions):
        return day
    for session in sessions:
        if session > day:
            return session
    return None


def cutoff_rule(placed_at: datetime, sessions: Sequence[date], cutoff: Cutoff) -> str:
    """`current_session` khi đặt trước cutoff trong một ngày có phiên; ngược lại `next_session`."""
    local = placed_at.astimezone(cutoff.timezone)
    return "current_session" if local.time() < cutoff.close and local.date() in set(sessions) else "next_session"


def _sessions_from(target: date, as_of: date, sessions: Sequence[date]) -> int:
    return sum(1 for session in sessions if target <= session <= as_of)


def match(
    orders: Iterable[OrderIn],
    *,
    sessions: Sequence[date],
    closes: Mapping[tuple[str, date], Decimal],
    lot_size: Mapping[str, int],
    fee: FeeSchedule,
    cutoff: Cutoff,
    start_cash: Mapping[str, Decimal] | Decimal,
    as_of: date,
    states: Mapping[str, UserState] | None = None,
    price_rules: Mapping[str, Sequence[PriceRule]] | None = None,
) -> MatchResult:
    """Khớp các lệnh có phiên mục tiêu không sau `as_of`. `states` cho phép chạy tiếp từ trạng thái đã có.

    Trả về mọi kết quả đã quyết định (filled, rejected) và các lệnh còn `pending`. Lệnh pending ở đây là lệnh thiếu
    giá trong phạm vi MAX_PENDING_SESSIONS phiên; lệnh đặt sau phiên cuối trong lịch cũng pending.
    """
    if as_of not in set(sessions):
        raise PaperInputError("as_of phải là một phiên trong lịch.")
    ordered_sessions = sorted(set(sessions))
    working: dict[str, UserState] = {}
    for user, state in (states or {}).items():
        working[user] = state.copy()

    def state_for(user: str) -> UserState:
        if user not in working:
            base = start_cash if isinstance(start_cash, Decimal) else start_cash[user]
            working[user] = UserState(cash=base)
        return working[user]

    pending_queue: list[tuple[date, datetime, int, str, OrderIn]] = []
    out: list[Fill] = []
    for order in orders:
        if order.side not in ("buy", "sell"):
            raise PaperInputError("side phải là buy hoặc sell.")
        if order.quantity <= ZERO:
            raise PaperInputError("quantity phải dương.")
        target = target_session(order.placed_at, ordered_sessions, cutoff)
        if target is None or target > as_of:
            out.append(Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "pending", target))
            continue
        pending_queue.append((target, order.placed_at, order.seq, order.order_id, order))
    pending_queue.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    position = {session: index for index, session in enumerate(ordered_sessions)}

    def rejected(order: OrderIn, target: date, reason: str) -> Fill:
        return Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "rejected", target,
                    reason=reason)

    for target, _placed, _seq, _oid, order in pending_queue:
        size = lot_size.get(order.asset)
        if size is None or size <= 0:
            raise PaperInputError(f"Thiếu lot_size cho {order.asset}.")
        # Không truyền `price_rules` thì không kiểm bước giá; tài sản không có trong `price_rules` giữ hành vi cũ.
        rules = None if price_rules is None else price_rules.get(order.asset)
        rule: PriceRule | None = None
        if rules is not None:
            rule = applicable_rule(rules, target)
            if rule is None:
                out.append(rejected(order, target, REJECT_MISSING_PRICE_RULE))
                continue
        if order.quantity % size != 0 or (rule is not None and order.quantity % rule.lot_size != 0):
            out.append(rejected(order, target, REJECT_INVALID_LOT))
            continue
        price = closes.get((order.asset, target))
        if price is None:
            elapsed = _sessions_from(target, as_of, ordered_sessions)
            if elapsed >= MAX_PENDING_SESSIONS:
                out.append(
                    Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "rejected", target,
                         reason=REJECT_MISSING_PRICES)
                )
            else:
                out.append(
                    Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "pending", target)
                )
            continue
        if rule is not None:
            index = position[target]
            reference = closes.get((order.asset, ordered_sessions[index - 1])) if index > 0 else None
            if reference is None:
                out.append(rejected(order, target, REJECT_MISSING_REFERENCE_PRICE))
                continue
            reason = price_rejection(price, reference, rule)
            if reason is not None:
                out.append(rejected(order, target, reason))
                continue
        gross = order.quantity * price
        state = state_for(order.user)
        if order.side == "buy":
            cost = broker_fee(gross, fee, sell=False)
            if state.cash < gross + cost:
                out.append(
                    Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "rejected", target,
                         reason=REJECT_INSUFFICIENT_CASH)
                )
                continue
            state.cash -= gross + cost
            state.positions[order.asset] = state.positions.get(order.asset, ZERO) + order.quantity
            out.append(
                Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "filled", target,
                     fill_session=target, fill_price=price, fee=cost, tax=ZERO)
            )
        else:
            held = state.positions.get(order.asset, ZERO)
            if held < order.quantity:
                out.append(
                    Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "rejected", target,
                         reason=REJECT_INSUFFICIENT_QUANTITY)
                )
                continue
            cost = broker_fee(gross, fee, sell=True)
            tax = sell_tax(gross, fee)
            state.cash += gross - cost - tax
            state.positions[order.asset] = held - order.quantity
            out.append(
                Fill(order.order_id, order.user, order.asset, order.side, order.quantity, "filled", target,
                     fill_session=target, fill_price=price, fee=cost, tax=tax)
            )
    return MatchResult(fills=out, states=working)


def nav_series(
    *,
    sessions: Sequence[date],
    closes: Mapping[tuple[str, date], Decimal],
    fills: Sequence[Fill],
    start_cash: Decimal,
    start_session: date,
    as_of: date,
) -> list[tuple[date, Decimal | None]]:
    """NAV theo phiên từ `start_session` đến `as_of`. Phần None khi thiếu giá của một mã đang nắm giữ."""
    filled = sorted(
        (fill for fill in fills if fill.status == "filled" and fill.fill_session is not None),
        key=lambda fill: fill.fill_session,
    )
    cash = start_cash
    positions: dict[str, Decimal] = {}
    out: list[tuple[date, Decimal | None]] = []
    index = 0
    for session in sessions:
        if session < start_session:
            continue
        if session > as_of:
            break
        while index < len(filled) and filled[index].fill_session is not None and filled[index].fill_session <= session:
            fill = filled[index]
            assert fill.fill_price is not None and fill.fee is not None and fill.tax is not None
            gross = fill.quantity * fill.fill_price
            if fill.side == "buy":
                cash -= gross + fill.fee
                positions[fill.asset] = positions.get(fill.asset, ZERO) + fill.quantity
            else:
                cash += gross - fill.fee - fill.tax
                positions[fill.asset] = positions.get(fill.asset, ZERO) - fill.quantity
            index += 1
        value = cash
        complete = True
        for asset, qty in positions.items():
            if qty == ZERO:
                continue
            close = closes.get((asset, session))
            if close is None:
                complete = False
                break
            value += qty * close
        out.append((session, value if complete else None))
    return out


def performance(navs: Sequence[tuple[date, Decimal | None]]) -> tuple[Decimal | None, Decimal | None]:
    """TWR và MDD dạng tỷ lệ (không nhân 100). Trả (None, None) nếu thiếu NAV trong kỳ."""
    values = [nav for _session, nav in navs]
    if not values or any(value is None for value in values) or values[0] is None or values[0] == ZERO:
        return None, None
    base = values[0]
    growth = ONE
    previous = base
    peak = base
    worst = ZERO
    for value in values[1:]:
        assert value is not None
        growth *= value / previous
        previous = value
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak
        if drawdown > worst:
            worst = drawdown
    return growth - ONE, worst


def to_api_percent(ratio: Decimal | None) -> str | None:
    """Biên API: tỷ lệ → phần trăm, 2 chữ số, làm tròn ROUND_HALF_UP đúng một lần."""
    if ratio is None:
        return None
    return str((ratio * HUNDRED).quantize(PERCENT_PLACES, rounding=ROUND_HALF_UP))


def to_api_money(value: Decimal, currency: str) -> str:
    """Biên API cho tiền: làm tròn theo đồng tiền (VND 0 chữ số, USD 2 chữ số)."""
    return str(round_api(value, currency))


@dataclass(frozen=True, slots=True)
class Standing:
    user: str
    twr: Decimal | None
    mdd: Decimal | None
    trades: int
    joined_at: datetime


def rank(standings: Iterable[Standing]) -> list[tuple[int, Standing]]:
    """Xếp hạng: TWR giảm dần (thiếu TWR xếp cuối), MDD tăng dần, rồi thời điểm tham gia sớm hơn."""

    def key(item: Standing) -> tuple[int, Decimal, Decimal, datetime]:
        missing = item.twr is None
        return (
            1 if missing else 0,
            -(item.twr or ZERO),
            item.mdd if item.mdd is not None else ZERO,
            item.joined_at,
        )

    ordered = sorted(standings, key=key)
    return [(position + 1, item) for position, item in enumerate(ordered)]
