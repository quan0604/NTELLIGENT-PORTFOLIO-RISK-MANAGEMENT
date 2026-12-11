"""Đánh giá cảnh báo (V2B3 · E5, FX-7, đặc tả 02 mục 6).

Module thuần: không đọc cơ sở dữ liệu, không gửi thư. Đầu vào là quy tắc, các quan sát theo phiên và trạng thái
hiện tại của từng quy tắc; đầu ra là danh sách sự kiện theo thứ tự quan sát và trạng thái mới.

Điều kiện kích hoạt theo loại quy tắc:
- `weight_above`: giá trị > ngưỡng (bằng ngưỡng thì không kích hoạt).
- `drawdown_below`: giá trị ≥ ngưỡng (sụt giảm tính bằng %).
- `price_change`: |giá trị| ≥ ngưỡng (%).
- `missing_price`: giá trị là `true`.
- `sync_failed`: giá trị là `failed` hoặc `partial`.
- `price_above_sma`, `price_below_sma`: giá trị là % giá đóng cách đường trung bình; > 0 hoặc < 0 (v3 Task 13).
- `rsi_above`, `rsi_below`: giá trị là RSI 14; > ngưỡng hoặc < ngưỡng (v3 Task 13).

Chống gửi lặp, theo thứ tự kiểm:
1. `duplicate_dedupe_key`: đã có sự kiện bắn cho cùng `(rule_id, session)`.
2. `cooldown`: cách lần bắn gần nhất không quá `cooldown_hours` (tính theo ngày phiên, quy đổi ra giờ; biên bằng
   vẫn trong thời gian nghỉ).
3. `hysteresis`: quy tắc chưa quay về trạng thái bình thường kể từ lần bắn gần nhất.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal, InvalidOperation

SMA_KINDS = ("price_above_sma", "price_below_sma")
RSI_KINDS = ("rsi_above", "rsi_below")
KINDS = ("weight_above", "drawdown_below", "price_change", "missing_price", "sync_failed", *SMA_KINDS, *RSI_KINDS)
ACTIVE_SYNC_STATUSES = frozenset({"failed", "partial"})

REASON_CONDITION_FALSE = "condition_false"
REASON_DUPLICATE = "duplicate_dedupe_key"
REASON_COOLDOWN = "cooldown"
REASON_HYSTERESIS = "hysteresis"


class AlertInputError(ValueError):
    """Quy tắc hoặc giá trị quan sát không hợp lệ."""


@dataclass(frozen=True, slots=True)
class Rule:
    rule_id: str
    kind: str
    threshold: Decimal
    cooldown_hours: int | None = None  # None: dùng giá trị mặc định của evaluate()


@dataclass(frozen=True, slots=True)
class Observation:
    rule_id: str
    session: date
    value: str


@dataclass(frozen=True, slots=True)
class RuleState:
    armed: bool = True
    last_fired: date | None = None
    fired_keys: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class Event:
    rule_id: str
    session: date
    value: str
    status: str  # fired | suppressed | not_fired
    reason: str | None
    dedupe_key: str


def dedupe_key(rule_id: str, session: date) -> str:
    return f"{rule_id}:{session.isoformat()}"


def is_active(kind: str, threshold: Decimal, value: str) -> bool:
    if kind not in KINDS:
        raise AlertInputError(f"Loại quy tắc không hỗ trợ: {kind}")
    if kind == "missing_price":
        return _bool(value)
    if kind == "sync_failed":
        return value in ACTIVE_SYNC_STATUSES
    number = _decimal(value)
    # Chỉ báo: so sánh nghiêm ngặt. Bằng đường trung bình hoặc bằng mức RSI thì không kích hoạt.
    if kind == "price_above_sma":
        return number > 0
    if kind == "price_below_sma":
        return number < 0
    if kind == "rsi_above":
        return number > threshold
    if kind == "rsi_below":
        return number < threshold
    if kind == "weight_above":
        return number > threshold
    if kind == "drawdown_below":
        return number >= threshold
    return abs(number) >= threshold


def _decimal(value: str) -> Decimal:
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError):
        raise AlertInputError(f"Giá trị không phải số: {value!r}") from None
    if not number.is_finite():
        raise AlertInputError("Giá trị phải là số hữu hạn.")
    return number


def _bool(value: str) -> bool:
    if value in ("true", "false"):
        return value == "true"
    raise AlertInputError(f"Giá trị phải là true hoặc false: {value!r}")


def evaluate(
    rules: Iterable[Rule],
    observations: Sequence[Observation],
    states: dict[str, RuleState],
    *,
    cooldown_hours: int,
) -> tuple[list[Event], dict[str, RuleState]]:
    """Đánh giá theo thứ tự quan sát. `states` không bị sửa; trả về bản sao đã cập nhật."""
    by_id = {rule.rule_id: rule for rule in rules}
    current = {rule_id: states.get(rule_id, RuleState()) for rule_id in by_id}
    windows = {
        rule.rule_id: (rule.cooldown_hours if rule.cooldown_hours is not None else cooldown_hours) for rule in by_id.values()
    }
    events: list[Event] = []
    for observation in observations:
        rule = by_id.get(observation.rule_id)
        if rule is None:
            raise AlertInputError(f"Quan sát tham chiếu quy tắc không tồn tại: {observation.rule_id}")
        key = dedupe_key(rule.rule_id, observation.session)
        state = current[rule.rule_id]
        if not is_active(rule.kind, rule.threshold, observation.value):
            current[rule.rule_id] = replace(state, armed=True)
            events.append(Event(rule.rule_id, observation.session, observation.value, "not_fired",
                                REASON_CONDITION_FALSE, key))
            continue
        if key in state.fired_keys:
            events.append(Event(rule.rule_id, observation.session, observation.value, "suppressed",
                                REASON_DUPLICATE, key))
            continue
        if state.last_fired is not None and (observation.session - state.last_fired).days * 24 <= windows[rule.rule_id]:
            events.append(Event(rule.rule_id, observation.session, observation.value, "suppressed",
                                REASON_COOLDOWN, key))
            continue
        if state.last_fired is not None and not state.armed:
            events.append(Event(rule.rule_id, observation.session, observation.value, "suppressed",
                                REASON_HYSTERESIS, key))
            continue
        current[rule.rule_id] = RuleState(
            armed=False,
            last_fired=observation.session,
            fired_keys=state.fired_keys | {key},
        )
        events.append(Event(rule.rule_id, observation.session, observation.value, "fired", None, key))
    return events, current
