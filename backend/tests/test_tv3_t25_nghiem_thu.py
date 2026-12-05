"""Nghiệm thu độc lập T25 trên các điểm tính tay đã ghi trước trong t25-loi-giai.md."""

from dataclasses import replace
from datetime import date
from decimal import Decimal as D
import json

import pytest

from app.analytics.accounting import calculate_accounting
from app.analytics.fees_vn import broker_fee, round_api, sell_tax
from app.analytics.fx_convert import FxRate, lookup
from app.analytics.multicurrency import Book, Event, Listing, MultiCcyInputError, Violation, percent_display, twr_between
from tests.test_analytics_v2_pg import _get, client_a, fx3, world
from tests.test_v2_engine_fx import FIXTURES, _events, _prices, _rates, _schedule, load

DAY = date(2026, 11, 2)


def fixture_book(case, mic, currency, symbol, events=None):
    days = frozenset(date.fromisoformat(value) for value in case["sessions"])
    fees = [_schedule(mic, case)] if currency == "VND" else []
    return Book("VND", {symbol: Listing(symbol, mic, currency)}, fees, _rates(case), {mic: days}).replay(
        _events(case) if events is None else events
    )


def test_tv3_t25_fx1_buy_and_sell_checkpoints():
    case = load("fx1_fees_tax.json")
    book = fixture_book(case, "XSTC", "VND", "ABC")
    buy, sale = book.applied[-2:]
    assert (buy.gross, buy.fee, buy.tax, buy.cash_after["VND"]) == (D("25000000"), D("37500"), D(0), D("74962500"))
    assert (sale.fee, sale.tax, sale.net, sale.realized_base) == (D("18000"), D("12000"), D("11970000"), D("1955000"))
    holding = book.position("ABC")
    assert (holding.quantity, holding.cost_basis_listing, holding.average_cost_listing) == (D(600), D("15022500"), D("25037.5"))
    assert book.cash_units()["VND"] == D("86932500")
    assert book.valuate(date(2026, 11, 4), _prices(case)).nav == D("104932500")


def test_tv3_t25_fx2_dividend_and_sale_checkpoints():
    case = load("fx2_stock_dividend.json")
    events = _events(case)
    before = fixture_book(case, "XSTC", "VND", "XYZ", events[:2])
    dividend = fixture_book(case, "XSTC", "VND", "XYZ", events[:3])
    after = fixture_book(case, "XSTC", "VND", "XYZ")
    assert (dividend.cash_units(), dividend.taxes, dividend.realized_base) == (
        before.cash_units(), before.taxes, before.realized_base
    )
    assert dividend.position("XYZ").quantity == D("1250")
    assert dividend.position("XYZ").cost_basis_listing == before.position("XYZ").cost_basis_listing == D("20030000")
    assert after.position("XYZ").quantity == D("1000")
    assert after.position("XYZ").cost_basis_listing == D("16024000")
    assert (after.applied[-1].fee, after.applied[-1].tax, after.realized_base) == (D("8250"), D("5500"), D("1480250"))
    assert after.valuate(date(2026, 11, 4), _prices(case)).nav == D("57456250")


def test_tv3_t25_fx3_valuation_and_fx_age():
    case = load("fx3_nav_fx.json")
    book = fixture_book(case, "XNYS", "USD", "XYZ")
    prices = _prices(case)
    d1, d2, d8 = (date.fromisoformat(value) for value in case["sessions"])
    v1, v2, v8 = [book.valuate(day, prices) for day in (d1, d2, d8)]
    assert (v1.nav, v2.nav, v8.nav) == (D("254000000"), D("271950000"), None)
    assert (v2.price_gain, v2.fx_gain_position, v2.fx_gain_cash) == (D("12950000"), D("2500000"), D("2500000"))
    assert percent_display(twr_between(v1.nav, v2.nav)) == D("7.07")
    assert (v8.status, v8.reason) == ("missing_fx", "missing_fx")
    assert lookup(_rates(case), "USD", "VND", date(2026, 11, 8)).rate == D("25900")
    assert lookup(_rates(case), "USD", "VND", date(2026, 11, 9)).is_missing


def test_tv3_t25_minimum_fee_and_api_rounding():
    schedule = replace(_schedule("XSTC", load("fx1_fees_tax.json")), min_fee=D("1000"))
    assert broker_fee(D("100000"), schedule, sell=False) == D("1000")
    assert broker_fee(D("100000"), schedule, sell=True) == D("1000")
    assert sell_tax(D("100000"), schedule) == D("100")
    assert round_api(D("25704.50"), "VND") == D("25705")
    assert round_api(D("0.015"), "USD") == D("0.02")


def test_tv3_t25_fx_exchange_both_directions():
    rates = [FxRate("USD", "VND", DAY, D("25450"))]
    book = Book("VND", {}, [], rates, {}).replay([
        Event(1, DAY, "deposit", currency="VND", amount=D("100000")),
        Event(2, DAY, "deposit", currency="USD", amount=D("100")),
        Event(3, DAY, "fx_exchange", fx_from="VND", fx_to="USD", amount=D("300"), fee=D("2"), fx_rate=D("20000")),
        Event(4, DAY, "fx_exchange", fx_from="USD", fx_to="VND", amount=D("1.01"), fee=D("0.01"), fx_rate=D("25450")),
    ])
    to_usd, to_vnd = book.applied[-2:]
    assert (to_usd.currency, to_usd.net, to_usd.target_amount) == ("VND", D("-302"), D("0.02"))
    assert (to_vnd.currency, to_vnd.net, to_vnd.target_amount) == ("USD", D("-1.02"), D("25705"))


def test_tv3_t25_odd_lot_and_non_trading_session():
    book = Book("VND", {"XYZ": Listing("XYZ", "XSTC", "VND")}, [], [], {"XSTC": frozenset({DAY})})
    book.replay([
        Event(1, DAY, "deposit", currency="VND", amount=D("200000")),
        Event(2, DAY, "buy", symbol="XYZ", quantity=D("17"), price=D("10000"), fee=D("0")),
    ])
    assert (book.cash_units()["VND"], book.position("XYZ").quantity) == (D("30000"), D("17"))
    with pytest.raises(MultiCcyInputError) as error:
        book.replay([Event(3, date(2026, 11, 3), "buy", symbol="XYZ", quantity=D("1"), price=D("100"))])
    assert error.value.code == "non_trading_session"


def test_tv3_t25_account_balance_by_currency_and_v1_accounting():
    sessions = {"XNYS": frozenset({DAY})}
    events = [Event(1, DAY, "deposit", currency="USD", amount=D("60"))]
    book = Book("USD", {"XYZ": Listing("XYZ", "XNYS", "USD")}, [], [], sessions)
    with pytest.raises(Violation) as error:
        book.replay(events + [Event(2, DAY, "buy", symbol="XYZ", quantity=D(1), price=D("100"))])
    assert (error.value.code, error.value.currency, error.value.shortfall) == ("insufficient_cash", "USD", D("40"))
    baseline = calculate_accounting(
        [{"date": DAY, "sequence": 1, "type": "deposit", "amount": "60.00"}], xnys_sessions={DAY}
    )
    assert baseline.cash == book.cash_units()["USD"] == D("60.00")


@pytest.mark.postgres
def test_tv3_t25_fx3_api_matches_supported_answer_fields(client_a, fx3):
    expected = json.loads((FIXTURES / "answers_v2.json").read_text(encoding="utf-8"))["cases"]["FX-3"]
    snapshots = {}
    for day, answer in expected["navs"].items():
        response = _get(client_a, fx3, f"valuation?as_of={day}")
        assert response.status_code == 200
        value = response.json()
        snapshots[day] = value
        assert value["nav"] == answer["nav"]
        assert value["cash"] == answer["cash_vnd"]
        assert next(row["amount"] for row in value["cash_by_currency"] if row["currency"] == "USD") == answer["cash_usd"]
        assert D(value["positions"][0]["quantity"]) == D(answer["quantity"])
        assert D(value["positions"][0]["price"]) == D(answer["price"])
    d2 = snapshots["2026-11-03"]
    assert d2["unrealized_price_gain_base"] == expected["d2"]["price_gain"]
    assert d2["unrealized_fx_gain_base"] == expected["d2"]["fx_gain_position"]
    assert d2["unrealized_pnl"] == expected["d2"]["unrealized_total"]
    d8 = snapshots["2026-11-11"]
    assert d8["data_status"] == expected["d8"]["status"]
    assert d8["data_reason"] == expected["d8"]["reason"]
    assert d8["missing_fx"] == expected["d8"]["missing_fx"]
    twr = _get(client_a, fx3, "performance?as_of=2026-11-03&period=ALL")
    assert twr.status_code == 200
    assert twr.json()["twr"]["value"] == expected["twr_d2_display"]
