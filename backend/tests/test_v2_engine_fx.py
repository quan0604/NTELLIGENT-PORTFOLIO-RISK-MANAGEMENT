"""Engine v2 đa tiền tệ đối chiếu FX-1, FX-2, FX-3 và các ca biên (T26, đặc tả 02 mục 1–2).

Fixture nằm tại docs/tv3/v2/fixtures (đáp án T24). Trường `amount` của `fx_exchange` trong fixture FX-3
là số USD đích; engine nhận số tiền nguồn theo hợp đồng v2 nên bộ nạp đổi `amount_usd * rate` thành VND.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.analytics.fees_vn import FeeSchedule, round_api
from app.analytics.fx_convert import FxRate, lookup
from app.analytics.multicurrency import (
    Book,
    Event,
    Listing,
    MissingFxError,
    MultiCcyInputError,
    Violation,
    percent_display,
    twr_between,
)

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"
D = Decimal


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _schedule(exchange: str, case: dict) -> FeeSchedule:
    raw = case["fee_schedule"]
    return FeeSchedule(
        exchange_mic=exchange,
        broker_code="DEMO",
        buy_rate=D(raw["buy_rate"]),
        sell_rate=D(raw["sell_rate"]),
        min_fee=D(raw["min_fee"]),
        sell_tax_rate=D(raw["sell_tax_rate"]),
        effective_from=date.fromisoformat(raw["effective_from"]),
    )


def _events(case: dict) -> list[Event]:
    out: list[Event] = []
    base = case["base_currency"]
    for raw in case["events"]:
        day = date.fromisoformat(raw["date"])
        kind = raw["type"]
        if kind == "fx_exchange":
            usd_target = D(raw["amount"])
            rate = D(raw["rate"])
            out.append(
                Event(
                    sequence=raw["sequence"],
                    trade_date=day,
                    type="fx_exchange",
                    fx_from="VND",
                    fx_to="USD",
                    amount=usd_target * rate,
                    fx_rate=rate,
                )
            )
            continue
        out.append(
            Event(
                sequence=raw["sequence"],
                trade_date=day,
                type=kind,
                currency=raw.get("currency", base if kind in {"deposit", "withdrawal", "dividend", "fee"} else None),
                symbol=raw.get("symbol"),
                quantity=D(raw["quantity"]) if "quantity" in raw else None,
                price=D(raw["price"]) if "price" in raw else None,
                amount=D(raw["amount"]) if "amount" in raw else None,
            )
        )
    return out


def _prices(case: dict) -> dict[tuple[str, date], Decimal]:
    return {(item["symbol"], date.fromisoformat(item["date"])): D(item["close"]) for item in case["prices"]}


def _rates(case: dict) -> list[FxRate]:
    return [
        FxRate(item["base"], item["quote"], date.fromisoformat(item["date"]), D(item["rate"]))
        for item in case.get("fx_rates", [])
    ]


def _sessions(case: dict, mic: str) -> frozenset[date]:
    return frozenset(date.fromisoformat(item) for item in case["sessions"])


def test_fx1_fees_tax_and_average_cost_match_t24() -> None:
    case = load("fx1_fees_tax.json")
    book = Book(
        base_currency="VND",
        listings={"ABC": Listing("ABC", "XSTC", "VND")},
        fee_schedules=[_schedule("XSTC", case)],
        rates=[],
        sessions={"XSTC": _sessions(case, "XSTC")},
    ).replay(_events(case))
    exp = case["expect"]

    assert book.cash_units()["VND"] == D(exp["cash"])
    holding = book.position("ABC")
    assert holding is not None
    assert holding.quantity == D(exp["quantity"])
    assert holding.cost_basis_listing == D(exp["cost_basis"])
    assert book.realized_base == D(exp["realized_pnl"])
    assert book.fees["VND"] == D(exp["fee_total"])
    assert book.taxes["VND"] == D(exp["tax_total"])
    assert holding.average_cost_listing == D("15022500") / D("600")
    valuation = book.valuate(date(2026, 11, 4), _prices(case))
    assert valuation.status == "ok"
    assert valuation.nav == D(exp["nav"])
    assert valuation.unrealized_total == D(exp["unrealized_pnl"])
    assert round_api(valuation.nav, "VND") == D(exp["nav"])


def test_fx2_stock_dividend_keeps_total_basis_and_matches_t24() -> None:
    case = load("fx2_stock_dividend.json")
    book = Book(
        base_currency="VND",
        listings={"XYZ": Listing("XYZ", "XSTC", "VND")},
        fee_schedules=[_schedule("XSTC", case)],
        rates=[],
        sessions={"XSTC": _sessions(case, "XSTC")},
    ).replay(_events(case))
    exp = case["expect"]
    holding = book.position("XYZ")
    assert holding is not None

    # Sau cổ tức: số lượng 1250, tổng giá vốn 20.030.000 giữ nguyên, giá vốn đơn vị 16.024.
    assert holding.quantity == D(exp["quantity"]) == D("1000")
    assert holding.cost_basis_listing == D(exp["cost_basis"])
    assert book.realized_base == D(exp["realized_pnl"])
    assert book.fees["VND"] == D(exp["fee_total"])
    assert book.taxes["VND"] == D(exp["tax_total"])
    assert book.cash_units()["VND"] == D(exp["cash_after_sell"])
    dividend_row = next(row for row in book.applied if row.type == "stock_dividend")
    assert dividend_row.quantity_after == D(exp["quantity_after_dividend"])
    assert dividend_row.net is None and dividend_row.tax == D("0")
    valuation = book.valuate(date(2026, 11, 4), _prices(case))
    assert valuation.nav == D(exp["nav"])
    assert valuation.unrealized_total == D(exp["unrealized_pnl"])


def test_fx3_nav_split_gains_and_missing_fx_match_t24() -> None:
    case = load("fx3_nav_fx.json")
    book = Book(
        base_currency="VND",
        listings={"XYZ": Listing("XYZ", "XNYS", "USD")},
        fee_schedules=[],  # mã Mỹ không có biểu phí VN trong demo: phí và thuế bằng 0
        rates=_rates(case),
        sessions={"XNYS": _sessions(case, "XNYS")},
    ).replay(_events(case))
    exp = case["expect"]
    prices = _prices(case)
    d1, d2, d8 = (date.fromisoformat(item) for item in case["sessions"])

    v1 = book.valuate(d1, prices)
    v2 = book.valuate(d2, prices)
    v8 = book.valuate(d8, prices)
    assert v1.nav == D(exp["nav_d1"])
    assert v2.nav == D(exp["nav_d2"])
    assert v8.nav is None and v8.status == "missing_fx" and v8.reason == "missing_fx"
    assert list(v8.missing_fx) == exp["missing_fx"]
    assert twr_between(v1.nav, v2.nav) == D(exp["twr_d2"])
    assert percent_display(twr_between(v1.nav, v2.nav)) == D(exp["twr_d2_display"])
    assert v2.price_gain == D(exp["price_gain_d2"])
    assert v2.fx_gain_position == D(exp["fx_gain_position_d2"])
    assert v2.fx_gain_cash == D(exp["fx_gain_cash_d2"])
    assert v2.unrealized_total == D(exp["unrealized_total_d2"])


@pytest.mark.parametrize(
    ("case_id", "valuation_date", "status", "age"),
    [("age_5_days", date(2026, 11, 8), "ok", 5), ("age_6_days", date(2026, 11, 9), "missing_fx", 6)],
)
def test_fx_staleness_boundary_is_five_calendar_days(case_id: str, valuation_date: date, status: str, age: int) -> None:
    rates = _rates(load("fx3_nav_fx.json"))
    result = lookup(rates, "USD", "VND", valuation_date)
    assert result.status == status
    assert result.age_days == age
    assert result.rate_date == date(2026, 11, 3)


def test_missing_fx_for_trade_is_refused_not_silently_booked() -> None:
    """Ngày 11/11 cách tỷ giá gần nhất 8 ngày lịch: giao dịch USD không được ghi với tỷ giá cũ."""

    case = load("fx3_nav_fx.json")
    book = Book(
        base_currency="VND",
        listings={"XYZ": Listing("XYZ", "XNYS", "USD")},
        fee_schedules=[],
        rates=_rates(case),
        sessions={"XNYS": frozenset({date(2026, 11, 11)})},
    )
    with pytest.raises(MissingFxError):
        book.replay([
            Event(sequence=1, trade_date=date(2026, 11, 11), type="deposit", currency="USD", amount=D("10")),
        ])


def test_usd_buy_without_enough_cash_reports_currency_and_usd_shortfall() -> None:
    case = load("fx3_nav_fx.json")
    book = Book(
        base_currency="VND",
        listings={"XYZ": Listing("XYZ", "XNYS", "USD")},
        fee_schedules=[],
        rates=_rates(case),
        sessions={"XNYS": _sessions(case, "XNYS")},
    )
    events = [
        Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency="USD", amount=D("100.00")),
        Event(sequence=2, trade_date=date(2026, 11, 2), type="buy", symbol="XYZ", quantity=D("2"), price=D("60.50")),
    ]
    with pytest.raises(Violation) as info:
        book.replay(events)
    detail = info.value.to_error_detail()
    assert detail["code"] == "insufficient_cash"
    assert detail["currency"] == "USD"
    assert detail["field"] == "quantity"
    assert detail["shortfall"] == "21.00"


def test_sell_more_than_held_is_insufficient_quantity_with_null_currency() -> None:
    book = Book(
        base_currency="VND",
        listings={"ABC": Listing("ABC", "XSTC", "VND")},
        fee_schedules=[],
        rates=[],
        sessions={"XSTC": frozenset({date(2026, 11, 3), date(2026, 11, 4)})},
    )
    with pytest.raises(Violation) as info:
        book.replay([
            Event(sequence=1, trade_date=date(2026, 11, 3), type="deposit", currency="VND", amount=D("1000")),
            Event(sequence=2, trade_date=date(2026, 11, 4), type="sell", symbol="ABC", quantity=D("1"), price=D("10")),
        ])
    assert info.value.to_error_detail()["code"] == "insufficient_quantity"
    assert info.value.to_error_detail()["currency"] is None


def test_non_trading_session_is_rejected_for_buy() -> None:
    book = Book(
        base_currency="VND",
        listings={"ABC": Listing("ABC", "XSTC", "VND")},
        fee_schedules=[],
        rates=[],
        sessions={"XSTC": frozenset({date(2026, 11, 3)})},
    )
    with pytest.raises(MultiCcyInputError) as info:
        book.replay([
            Event(sequence=1, trade_date=date(2026, 11, 1), type="deposit", currency="VND", amount=D("100")),
            Event(sequence=2, trade_date=date(2026, 11, 1), type="buy", symbol="ABC", quantity=D("1"), price=D("1")),
        ])
    assert info.value.code == "non_trading_session"


@pytest.mark.parametrize(
    ("source", "fee", "amount", "rate", "valid"),
    [
        ("VND", "0", "254000000", "25400", True),
        ("VND", "1500", "254000000", "25400", True),
        ("VND", "0.50", "254000000", "25400", False),
        ("VND", "1.5", "254000000", "25400", False),
        ("USD", "0.00", "10000", "25400", True),
        ("USD", "0.50", "10000", "25400", True),
        ("USD", "0", "10000", "25400", False),
        ("USD", "0.5", "10000", "25400", False),
    ],
)
def test_fx_exchange_fee_format_follows_source_currency(source: str, fee: str, amount: str, rate: str, valid: bool) -> None:
    target = "USD" if source == "VND" else "VND"
    seed_amount = D(amount)
    rates = [FxRate("USD", "VND", date(2026, 11, 2), D("25400"))]
    book = Book(base_currency="VND", listings={}, fee_schedules=[], rates=rates, sessions={})
    deposit = Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency=source, amount=seed_amount * D("2"))
    exchange = Event(sequence=2, trade_date=date(2026, 11, 2), type="fx_exchange", fx_from=source, fx_to=target,
                     amount=seed_amount, fee=D(fee), fx_rate=D(rate))
    if valid:
        book.replay([deposit, exchange])
        assert book.fees[source] == D(fee)
        assert book.cash_units()[source] == seed_amount * D("2") - seed_amount - D(fee)
    else:
        with pytest.raises(MultiCcyInputError) as info:
            book.replay([deposit, exchange])
        assert info.value.field == "fee"
        assert info.value.code in {"too_many_decimals", "invalid_format"}


def test_fx_exchange_rounds_target_once_and_debits_amount_plus_fee() -> None:
    book = Book(base_currency="VND", listings={}, fee_schedules=[], rates=[], sessions={})  # VND→USD không cần tỷ giá thị trường
    book.replay([
        Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency="VND", amount=D("1000000")),
        Event(sequence=2, trade_date=date(2026, 11, 2), type="fx_exchange", fx_from="VND", fx_to="USD",
              amount=D("254000"), fee=D("0"), fx_rate=D("25400")),
    ])
    assert book.cash_units()["USD"] == D("10.00")
    assert book.cash_units()["VND"] == D("746000")
    assert book.fees.get("VND") == D("0")


def test_usd_to_vnd_target_rounds_to_zero_decimals_half_up() -> None:
    rates = [FxRate("USD", "VND", date(2026, 11, 2), D("25400"))]
    book = Book(base_currency="VND", listings={}, fee_schedules=[], rates=rates, sessions={})
    book.replay([
        Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency="USD", amount=D("1.00")),
        Event(sequence=2, trade_date=date(2026, 11, 2), type="fx_exchange", fx_from="USD", fx_to="VND",
              amount=D("1.00"), fee=D("0.00"), fx_rate=D("25400.5")),
    ])
    # 1 × 25400.5 = 25400.5 → ROUND_HALF_UP → 25401 (một lần, tại tiền đích VND).
    assert book.cash_units()["VND"] == D("25401")
    assert book.cash_units()["USD"] == D("0.00")


def test_duplicate_sequence_on_same_day_is_rejected() -> None:
    book = Book(base_currency="VND", listings={}, fee_schedules=[], rates=[], sessions={})
    with pytest.raises(MultiCcyInputError) as info:
        book.replay([
            Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency="VND", amount=D("1")),
            Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", currency="VND", amount=D("2")),
        ])
    assert info.value.code == "duplicate"


def test_deposit_without_currency_is_rejected() -> None:
    book = Book(base_currency="VND", listings={}, fee_schedules=[], rates=[], sessions={})
    with pytest.raises(MultiCcyInputError) as info:
        book.replay([Event(sequence=1, trade_date=date(2026, 11, 2), type="deposit", amount=D("1"))])
    assert info.value.field == "currency"


def test_stock_dividend_requires_held_position() -> None:
    book = Book(base_currency="VND", listings={"XYZ": Listing("XYZ", "XSTC", "VND")}, fee_schedules=[], rates=[],
                sessions={"XSTC": frozenset({date(2026, 11, 4)})})
    with pytest.raises(MultiCcyInputError) as info:
        book.replay([Event(sequence=1, trade_date=date(2026, 11, 4), type="stock_dividend", symbol="XYZ", quantity=D("5"))])
    assert info.value.code == "no_position"
