"""V2-T31 · bước giá, biên độ và lô cho lệnh giấy XSTC phiên thường (thuần, không DB).

Nguồn: docs/tv3/v2/nguon-t31.md (QĐ 22/QĐ-HĐTV ngày 16/03/2026, Điều 2, 30–34 và Phụ lục III mục 1.1–1.3).
Đáp án là các giá trị đã đọc từ văn bản: bước 10/50/100 theo ngưỡng 10.000 và 50.000, biên độ ±7%, lô 100.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.analytics.fees_vn import FeeSchedule
from app.analytics.paper_matching import (
    REJECT_INVALID_LOT,
    REJECT_INVALID_TICK,
    REJECT_MISSING_PRICE_RULE,
    REJECT_MISSING_REFERENCE_PRICE,
    REJECT_PRICE_OUT_OF_BAND,
    Cutoff,
    OrderIn,
    PriceRule,
    TickBand,
    applicable_rule,
    match,
    price_limits,
    price_rejection,
    tick_for,
)

VN = ZoneInfo("Asia/Ho_Chi_Minh")
BANDS = (
    TickBand(min_price=Decimal("0"), tick=Decimal("10")),
    TickBand(min_price=Decimal("10000"), tick=Decimal("50")),
    TickBand(min_price=Decimal("50000"), tick=Decimal("100")),
)
RULE = PriceRule(
    asset_type="stock",
    lot_size=100,
    band_pct=Decimal("0.07"),
    bands=BANDS,
    effective_from=date(2026, 3, 16),
    effective_to=None,
)
CUTOFF = Cutoff(timezone=VN, close=time(14, 45))
FEE = FeeSchedule(
    exchange_mic="XSTC",
    broker_code="T31",
    buy_rate=Decimal("0.0015"),
    sell_rate=Decimal("0.0015"),
    min_fee=Decimal("0"),
    sell_tax_rate=Decimal("0.001"),
    effective_from=date(2026, 3, 16),
)
REF_DAY = date(2026, 11, 2)
TARGET_DAY = date(2026, 11, 3)


def test_tick_follows_phu_luc_iii_bands() -> None:
    assert tick_for(Decimal("1"), BANDS) == Decimal("10")
    assert tick_for(Decimal("9990"), BANDS) == Decimal("10")
    assert tick_for(Decimal("10000"), BANDS) == Decimal("50")
    assert tick_for(Decimal("49950"), BANDS) == Decimal("50")
    assert tick_for(Decimal("50000"), BANDS) == Decimal("100")


def test_limits_at_10000_are_9300_and_10700() -> None:
    assert price_limits(Decimal("10000"), RULE) == (Decimal("9300"), Decimal("10700"))


def test_ceiling_rounds_down_and_floor_up_by_the_resulting_tick() -> None:
    # Trần thô 10.689,3 làm tròn xuống theo bước 50 → 10.650. Sàn thô 9.290,7 làm tròn lên theo bước 10 → 9.300.
    assert price_limits(Decimal("9990"), RULE) == (Decimal("9300"), Decimal("10650"))


def test_reference_equal_to_one_tick_uses_khoan_5() -> None:
    # Điều 32 khoản 5: giá tham chiếu bằng một đơn vị yết giá → trần = tham chiếu + 1 bước, sàn = tham chiếu.
    assert price_limits(Decimal("10"), RULE) == (Decimal("10"), Decimal("20"))


def test_wrong_tick_10101_is_rejected_as_invalid_tick() -> None:
    assert price_rejection(Decimal("10101"), Decimal("10000"), RULE) == REJECT_INVALID_TICK


def test_outside_band_11000_is_rejected_as_out_of_band() -> None:
    assert price_rejection(Decimal("11000"), Decimal("10000"), RULE) == REJECT_PRICE_OUT_OF_BAND


def test_exact_ceiling_and_floor_are_accepted() -> None:
    assert price_rejection(Decimal("10700"), Decimal("10000"), RULE) is None
    assert price_rejection(Decimal("9300"), Decimal("10000"), RULE) is None


def test_tick_boundary_at_10000_and_49950_and_50000() -> None:
    # Vùng 10.000–49.950 có bước 50: 10.050 đúng, 10.060 sai bước.
    assert price_rejection(Decimal("10050"), Decimal("10000"), RULE) is None
    assert price_rejection(Decimal("10060"), Decimal("10000"), RULE) == REJECT_INVALID_TICK
    # Giá 49.950 còn trong vùng bước 50 và đúng bước; 50.050 đã sang vùng bước 100 nên sai bước.
    assert price_rejection(Decimal("49950"), Decimal("49950"), RULE) is None
    assert price_rejection(Decimal("50000"), Decimal("49950"), RULE) is None
    assert price_rejection(Decimal("50050"), Decimal("49950"), RULE) == REJECT_INVALID_TICK


def test_lower_tick_boundary_below_10000_uses_step_10() -> None:
    assert price_rejection(Decimal("9990"), Decimal("10000"), RULE) is None
    assert price_rejection(Decimal("9995"), Decimal("10000"), RULE) == REJECT_INVALID_TICK


def test_rule_applies_only_from_effective_date() -> None:
    assert applicable_rule([RULE], date(2026, 3, 15)) is None
    assert applicable_rule([RULE], date(2026, 3, 16)) is RULE


def test_rule_stops_at_effective_to_exclusive() -> None:
    ended = PriceRule(
        asset_type="stock",
        lot_size=100,
        band_pct=Decimal("0.07"),
        bands=BANDS,
        effective_from=date(2026, 3, 16),
        effective_to=date(2026, 6, 1),
    )
    assert applicable_rule([ended], date(2026, 5, 31)) is ended
    assert applicable_rule([ended], date(2026, 6, 1)) is None


def _match_one(
    *,
    close: Decimal | None,
    reference: Decimal | None = Decimal("10000"),
    rules: tuple[PriceRule, ...] | None = (RULE,),
    quantity: Decimal = Decimal("100"),
    sessions: tuple[date, ...] = (REF_DAY, TARGET_DAY),
):
    closes: dict[tuple[str, date], Decimal] = {}
    if reference is not None:
        closes[("ABC", REF_DAY)] = reference
    if close is not None:
        closes[("ABC", TARGET_DAY)] = close
    order = OrderIn(
        order_id="o1",
        user="u1",
        asset="ABC",
        side="buy",
        quantity=quantity,
        placed_at=datetime(2026, 11, 3, 9, 0, tzinfo=VN),
        seq=1,
    )
    price_rules = None if rules is None else {"ABC": list(rules)}
    result = match(
        [order],
        sessions=list(sessions),
        closes=closes,
        lot_size={"ABC": 100},
        fee=FEE,
        cutoff=CUTOFF,
        start_cash=Decimal("100000000"),
        as_of=TARGET_DAY,
        price_rules=price_rules,
    )
    assert len(result.fills) == 1
    return result.fills[0]


def test_engine_rejects_10101_with_reason() -> None:
    fill = _match_one(close=Decimal("10101"))
    assert (fill.status, fill.reason) == ("rejected", REJECT_INVALID_TICK)


def test_engine_rejects_11000_with_reason() -> None:
    fill = _match_one(close=Decimal("11000"))
    assert (fill.status, fill.reason) == ("rejected", REJECT_PRICE_OUT_OF_BAND)


def test_engine_fills_at_exact_ceiling_and_floor() -> None:
    assert _match_one(close=Decimal("10700")).status == "filled"
    assert _match_one(close=Decimal("10700")).fill_price == Decimal("10700")
    assert _match_one(close=Decimal("9300")).status == "filled"


def test_engine_rejects_when_reference_close_is_missing() -> None:
    fill = _match_one(close=Decimal("10100"), reference=None)
    assert (fill.status, fill.reason) == ("rejected", REJECT_MISSING_REFERENCE_PRICE)


def test_engine_rejects_before_effective_date_as_missing_rule() -> None:
    early_sessions = (date(2026, 3, 2), date(2026, 3, 3))
    closes_day = date(2026, 3, 3)
    order = OrderIn(
        order_id="o1",
        user="u1",
        asset="ABC",
        side="buy",
        quantity=Decimal("100"),
        placed_at=datetime(2026, 3, 3, 9, 0, tzinfo=VN),
        seq=1,
    )
    result = match(
        [order],
        sessions=list(early_sessions),
        closes={("ABC", date(2026, 3, 2)): Decimal("10000"), ("ABC", closes_day): Decimal("10100")},
        lot_size={"ABC": 100},
        fee=FEE,
        cutoff=CUTOFF,
        start_cash=Decimal("100000000"),
        as_of=closes_day,
        price_rules={"ABC": [RULE]},
    )
    assert (result.fills[0].status, result.fills[0].reason) == ("rejected", REJECT_MISSING_PRICE_RULE)


def test_engine_rejects_odd_lot_against_rule_lot() -> None:
    fill = _match_one(close=Decimal("10100"), quantity=Decimal("150"))
    assert (fill.status, fill.reason) == ("rejected", REJECT_INVALID_LOT)


def test_asset_without_price_rules_keeps_legacy_behaviour() -> None:
    fill = _match_one(close=Decimal("10101"), rules=None)
    assert fill.status == "filled"
    assert fill.fill_price == Decimal("10101")
