"""Nghiệm thu độc lập T25 trên các điểm tính tay đã ghi trước trong t25-loi-giai.md."""

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal as D
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics.accounting import calculate_accounting
from app.analytics.fees_vn import broker_fee, round_api, sell_tax
from app.analytics.fx_convert import FxRate, lookup
from app.analytics.multicurrency import Book, Event, Listing, MultiCcyInputError, Violation, percent_display, twr_between
from app.db.models import FxRate as FxRateRow
from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login
from tests.test_analytics_v2_pg import D1, D2, _drop_prices, _get, _seed_case, client_a, fx3, world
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
    # CA-T24-01: lãi FX tiền mặt = 5000 USD × (25900 − 25400) = 2500000 ở D2; D8 thiếu tỷ giá nên null.
    assert d2["cash_fx_gain_base"] == expected["d2"]["fx_gain_cash"] == "2500000"
    d8 = snapshots["2026-11-11"]
    assert d8["cash_fx_gain_base"] is None
    assert d8["data_status"] == expected["d8"]["status"]
    assert d8["data_reason"] == expected["d8"]["reason"]
    assert d8["missing_fx"] == expected["d8"]["missing_fx"]
    twr = _get(client_a, fx3, "performance?as_of=2026-11-03&period=ALL")
    assert twr.status_code == 200
    assert twr.json()["twr"]["value"] == expected["twr_d2_display"]


# ----------------------------------------------------------------- CA-T24-01: danh mục đa tiền thiếu giá, đủ tỷ giá
@pytest.mark.postgres
@pytest.mark.parametrize(
    ("day", "cash_total", "cash_gain"),
    [
        (D1, "287300000", "0"),  # tỷ giá ngày chốt 25400 bằng giá vốn: lãi FX tiền 0
        (D2, "287550000", "250000"),  # tỷ giá 25900: 500 USD × (25900 − 25400)
    ],
)
def test_tv3_t25_cash_fx_gain_when_stock_price_missing(
    client_a: tuple[TestClient, str], world: Session, day: str, cash_total: str, cash_gain: str
) -> None:
    client, token = client_a
    pid = _seed_case(client, token, world)
    _drop_prices(world, day)
    body = _get(client_a, pid, f"valuation?as_of={day}").json()
    assert body["data_status"] == "missing_prices"
    assert body["missing_fx"] == []
    assert body["cash_total_base"] == cash_total
    assert body["cash_fx_gain_base"] == cash_gain
    assert body["nav"] is None
    assert body["unrealized_price_gain_base"] is None and body["unrealized_fx_gain_base"] is None


# ----------------------------------------------------------------- D-T24-02: calendar_primary_cases của FX-3
CAL_D2, CAL_D3, CAL_D4 = "2026-11-02", "2026-11-03", "2026-11-04"
# XNYS trong đáp án là "sàn USD nghỉ ngày 11-03" theo lịch mô phỏng. Lịch XNYS của mã nguồn là lịch NYSE thật
# (11-03 là phiên mở), nên vai đó do sàn mô phỏng XTUS đảm nhận, như trong test_tv2_calendar_union_pg.
ROLE = {"XNYS": "XTUS"}


def _calendar_expected(case_id: str) -> dict:
    cases = json.loads((FIXTURES / "answers_v2.json").read_text(encoding="utf-8"))["cases"]["FX-3"]["calendar_primary"]
    return next(case for case in cases if case["id"] == case_id)


def _asset_id(db_session: Session, symbol: str) -> int:
    return int(db_session.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())


@pytest.fixture
def calendar_world(db_session: Session) -> Session:
    """Lịch mô phỏng của calendar_primary_cases: XSTC mở 11-02..11-04, XNYS mở 11-02 và 11-04 (không mở 11-03).

    ABC (XSTC, VND) giá 10000/10100/10200; XYZ (XNYS, USD) giá 100 ngày 11-02; tỷ giá USD/VND 25400 (11-02), 25900 (11-03).
    """
    db_session.execute(
        text(
            "INSERT INTO exchanges (mic, name, country, timezone, currency, calendar_id, close_time, default_lot_size,"
            " is_legacy_placeholder, is_simulated)"
            " VALUES ('XTUS', 'Sàn USD mô phỏng (vai XNYS)', 'US', 'America/New_York', 'USD', 'XTUS', '16:00', 1, false, true)"
        )
    )
    for mic, days in (("XSTC", (CAL_D2, CAL_D3, CAL_D4)), ("XTUS", (CAL_D2, CAL_D4))):
        for day in days:
            db_session.execute(
                text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES (:c, :d, false)"),
                {"c": mic, "d": date.fromisoformat(day)},
            )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1),"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XTUS', true, 1)"
        )
    )
    prices = {"ABC": {CAL_D2: "10000", CAL_D3: "10100", CAL_D4: "10200"}, "XYZ": {CAL_D2: "100"}}
    for symbol, by_day in prices.items():
        for day, close in by_day.items():
            db_session.execute(
                text(
                    "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated)"
                    " VALUES (:a, :d, :c, 'fixture', true)"
                ),
                {"a": _asset_id(db_session, symbol), "d": date.fromisoformat(day), "c": close},
            )
    db_session.add(FxRateRow(base="USD", quote="VND", rate_date=date(2026, 11, 2), rate=D("25400")))
    db_session.add(FxRateRow(base="USD", quote="VND", rate_date=date(2026, 11, 3), rate=D("25900")))
    db_session.commit()
    return db_session


@pytest.fixture
def calendar_client(new_client: Callable[..., TestClient], calendar_world: Session) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, "t25.lich@example.com", PASSWORD_A)


def _calendar_post(client: TestClient, pid: str, token: str, body: dict) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _calendar_portfolio(client: TestClient, token: str, db_session: Session, holdings: str) -> str:
    """holdings: 'empty' (chưa có vị thế), 'one' (chỉ ABC trên XSTC), 'multi' (ABC trên XSTC và XYZ trên XNYS)."""
    created = client.post(
        "/api/v1/portfolios", json={"name": f"T25 lich {holdings}", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    if holdings == "empty":
        return pid
    _calendar_post(client, pid, token, {"type": "deposit", "trade_date": CAL_D2, "currency": "VND", "amount": "130000000"})
    abc = {"type": "buy", "trade_date": CAL_D2, "asset_id": str(_asset_id(db_session, "ABC")), "quantity": "100", "price": "10000"}
    _calendar_post(client, pid, token, abc)
    if holdings == "multi":
        _calendar_post(
            client,
            pid,
            token,
            {"type": "fx_exchange", "trade_date": CAL_D2, "fx_from": "VND", "fx_to": "USD", "amount": "127000000", "fx_rate": "25400"},
        )
        xyz = {"type": "buy", "trade_date": CAL_D2, "asset_id": str(_asset_id(db_session, "XYZ")), "quantity": "50", "price": "100"}
        _calendar_post(client, pid, token, xyz)
    return pid


@pytest.mark.postgres
@pytest.mark.parametrize(("case_id", "holdings"), [("one_exchange", "one"), ("multi_exchange", "multi")])
def test_tv3_t25_calendar_primary_days_match_answers(
    calendar_client: tuple[TestClient, str], calendar_world: Session, case_id: str, holdings: str
) -> None:
    client, token = calendar_client
    pid = _calendar_portfolio(client, token, calendar_world, holdings)
    for day in _calendar_expected(case_id)["days"]:
        response = _get(calendar_client, pid, f"valuation?as_of={day['date']}&calendar=primary&primary_exchange=XSTC")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["as_of"] == day["date"]
        assert body["calendar"] == "primary" and body["primary_exchange"] == "XSTC"
        assert body["data_status"] == day["status"]


@pytest.mark.postgres
@pytest.mark.parametrize(("case_id", "holdings"), [("one_exchange", "one"), ("multi_exchange", "multi")])
def test_tv3_t25_calendar_primary_carry_forward_matches_answers(
    calendar_client: tuple[TestClient, str], calendar_world: Session, case_id: str, holdings: str
) -> None:
    client, token = calendar_client
    expected = _calendar_expected(case_id)
    pid = _calendar_portfolio(client, token, calendar_world, holdings)
    carried = []
    for day in expected["valuation_dates"]:
        carried.extend(_get(calendar_client, pid, f"valuation?as_of={day}&calendar=primary&primary_exchange=XSTC").json()["carry_forward"])
    assert [(c["symbol"], c["exchange"], c["date"], c["price_date"], D(c["close"])) for c in carried] == [
        (c["symbol"], ROLE.get(c["exchange"], c["exchange"]), c["date"], c["price_date"], D(c["close"]))
        for c in expected["carry_forward"]
    ]


@pytest.mark.postgres
@pytest.mark.parametrize(("case_id", "holdings"), [("one_exchange", "one"), ("multi_exchange", "multi")])
def test_tv3_t25_calendar_primary_missing_prices_match_answers(
    calendar_client: tuple[TestClient, str], calendar_world: Session, case_id: str, holdings: str
) -> None:
    client, token = calendar_client
    expected = _calendar_expected(case_id)
    pid = _calendar_portfolio(client, token, calendar_world, holdings)
    missing = []
    for day in expected["valuation_dates"]:
        missing.extend(_get(calendar_client, pid, f"valuation?as_of={day}&calendar=primary&primary_exchange=XSTC").json()["missing_prices"])
    assert [(m["symbol"], m["date"]) for m in missing] == [(m["symbol"], m["date"]) for m in expected["missing_prices"]]
    # `exchange` và `reason` là trường tùy chọn trong hợp đồng (MissingPrice) và API chưa trả; nếu trả thì phải khớp.
    for got, want in zip(missing, expected["missing_prices"], strict=True):
        assert got.get("exchange") in (None, ROLE.get(want["exchange"], want["exchange"]))
        assert got.get("reason") in (None, want["reason"])


@pytest.mark.postgres
@pytest.mark.parametrize(
    "path",
    [f"valuation?as_of={CAL_D3}&calendar=primary", f"performance?period=ALL&as_of={CAL_D3}&calendar=primary"],
)
def test_tv3_t25_calendar_primary_without_exchange_is_422_with_no_holdings(
    calendar_client: tuple[TestClient, str], calendar_world: Session, path: str
) -> None:
    client, token = calendar_client
    pid = _calendar_portfolio(client, token, calendar_world, "empty")
    response = _get(calendar_client, pid, path)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "primary_exchange_required"
