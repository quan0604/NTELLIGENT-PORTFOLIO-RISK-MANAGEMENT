from __future__ import annotations

import json
from decimal import Decimal, getcontext, localcontext
from pathlib import Path

import pytest

from app.analytics import AccountingInputError, calculate_allocation, calculate_performance, calculate_valuation

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def d(value: str | int | Decimal | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def dates(case: dict) -> list[str]:
    return case["sessions"]


def test_valuation_reuses_accounting_engine_for_basic_fixture() -> None:
    case = fixture("accounting_basic.json")
    result = calculate_valuation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        prices=case["prices"],
        as_of=case["valuation"]["date"],
    )

    assert result.as_of.isoformat() == "2026-10-15"
    assert result.cash == d("737.00")
    assert result.positions["DEMO"].quantity == d("3")
    assert result.positions_value == d("360.00")
    assert result.realized_pnl == d("38.20")
    assert result.unrealized_pnl == d("58.80")
    assert result.nav == d("1097.00")
    assert result.data_status == "ok"
    assert result.missing_prices == ()


def test_valuation_missing_close_keeps_known_accounting_fields() -> None:
    case = fixture("missing_close.json")
    result = calculate_valuation(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        as_of="2026-10-15",
    )

    assert result.cash == d("500.00")
    assert result.positions["DEMO"].quantity == d("5")
    assert result.positions["DEMO"].cost_basis == d("500.00")
    assert result.realized_pnl == d("0.00")
    assert result.positions_value is None
    assert result.unrealized_pnl is None
    assert result.nav is None
    assert [(item.symbol, item.date.isoformat()) for item in result.missing_prices] == [
        ("DEMO", "2026-10-15")
    ]
    assert (result.data_status, result.data_reason) == ("missing_prices", "missing_prices")


def test_valuation_non_session_as_of_uses_prior_supplied_session() -> None:
    case = fixture("allocation_cash_only.json")
    result = calculate_valuation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"],
        prices=(),
        as_of="2026-10-17",
    )

    assert result.as_of.isoformat() == "2026-10-16"
    assert result.nav == d("250.00")


def test_zero_nav_valuation_with_transaction_history_is_ok() -> None:
    case = fixture("allocation_zero_nav.json")
    result = calculate_valuation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14"],
        prices=case["prices"],
        as_of=case["as_of"],
    )

    assert result.cash == d("0")
    assert result.positions_value == d("0")
    assert result.nav == d("0")
    assert result.missing_prices == ()
    assert (result.data_status, result.data_reason) == ("ok", None)


def test_flat_price_external_flows_and_off_session_withdrawal_fixture() -> None:
    case = fixture("twr_flat_price.json")
    result = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=case["sessions"][0],
        period_end=case["sessions"][-1],
    )

    assert [point.nav for point in result.series] == list(map(d, ["1000", "1000", "1200", "1200", "1050"]))
    assert [point.net_cash_flow for point in result.series] == list(map(d, ["1000", "0", "200", "0", "-150"]))
    assert result.series[0].daily_return is None
    assert [point.daily_return for point in result.series[1:]] == [d("0")] * 4
    assert result.twr.value == d("0")
    assert (result.twr.status, result.twr.reason, result.twr.observations) == ("ok", None, 4)


def test_price_move_and_same_session_flows_match_t03_ratio() -> None:
    case = fixture("twr_price_change_same_session_external_flow.json")
    period = case["period"]
    result = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=period["start"],
        period_end=period["end"],
    )

    assert [point.daily_return for point in result.series] == [
        d("0.10"),
        d("0.08333333333333333333333333333"),
        d("0"),
    ]
    assert result.twr.value == d("0.1916666666666666666666666667")
    assert result.twr.unit == "ratio"
    assert result.twr.observations == 3
    assert result.net_cash_flow_total == d("0")


def test_off_session_fee_and_dividend_are_internal_flows() -> None:
    case = fixture("off_session_events.json")
    result = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start="2026-10-16",
        period_end="2026-10-19",
    )

    assert [point.net_cash_flow for point in result.series] == [d("0"), d("0")]
    assert [point.nav for point in result.series] == [d("1000"), d("1004")]
    assert result.series[-1].daily_return == d("0.004")
    assert result.twr.value == d("0.004")


def test_same_day_dividend_and_fee_change_nav_but_not_external_flow() -> None:
    case = fixture("cash_dividend_and_fee.json")
    result = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start="2026-10-14",
        period_end="2026-10-15",
    )

    assert [point.net_cash_flow for point in result.series] == [d("0"), d("0")]
    assert result.series[-1].nav == d("104.00")
    assert result.series[-1].daily_return == d("0.04")
    assert result.twr.value == d("0.04")


def test_period_boundary_recapitalization_matches_t03_statuses() -> None:
    case = fixture("period_boundary_recapitalization.json")
    spans_period = next(period for period in case["periods"] if period["name"] == "spans_recapitalization")
    spans_through_16_period = next(
        period for period in case["periods"] if period["name"] == "spans_recapitalization_through_2026_10_16"
    )
    after_period = next(period for period in case["periods"] if period["name"] == "after_recapitalization")
    recap_day_period = next(period for period in case["periods"] if period["name"] == "recapitalization_day_only")
    spans = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=spans_period["start"],
        period_end=spans_period["end"],
    )
    spans_through_16 = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=spans_through_16_period["start"],
        period_end=spans_through_16_period["end"],
    )
    after = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=after_period["start"],
        period_end=after_period["end"],
    )
    recap_day = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=recap_day_period["start"],
        period_end=recap_day_period["end"],
    )

    assert spans.series[0].daily_return == d("0.10")
    assert spans.series[1].nav == d("0")
    assert spans.series[1].daily_return == d("0")
    assert spans.series[2].daily_return is None
    assert (spans.twr.value, spans.twr.status, spans.twr.reason, spans.twr.observations) == (
        None,
        "no_data",
        "no_nav_baseline",
        3,
    )
    assert (spans.max_drawdown.value, spans.max_drawdown.status, spans.max_drawdown.reason, spans.max_drawdown.observations) == (
        None,
        "no_data",
        "no_nav_baseline",
        None,
    )
    assert (spans_through_16.twr.value, spans_through_16.twr.observations) == (None, 2)
    assert (spans_through_16.max_drawdown.value, spans_through_16.max_drawdown.observations) == (None, None)
    assert (spans_through_16.twr.status, spans_through_16.twr.reason) == ("no_data", "no_nav_baseline")
    assert (spans_through_16.max_drawdown.status, spans_through_16.max_drawdown.reason) == (
        "no_data",
        "no_nav_baseline",
    )
    assert after.series[-1].daily_return == d("0")
    assert (after.twr.value, after.twr.observations) == (d("0"), 1)
    assert (after.max_drawdown.value, after.max_drawdown.observations) == (d("0"), 2)
    assert (recap_day.twr.value, recap_day.twr.observations) == (None, 0)
    assert (recap_day.max_drawdown.value, recap_day.max_drawdown.observations) == (None, 0)
    assert (recap_day.twr.status, recap_day.twr.reason) == ("no_data", "no_nav_baseline")
    assert (recap_day.max_drawdown.status, recap_day.max_drawdown.reason) == ("no_data", "no_nav_baseline")


def test_missing_price_breaks_return_link_and_twr() -> None:
    case = fixture("missing_close.json")
    result = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start="2026-10-13",
        period_end="2026-10-16",
    )

    assert result.series[2].nav is None
    assert result.series[2].reason == "missing_prices"
    assert result.series[3].nav == d("1050")
    assert result.series[3].daily_return is None
    assert (result.twr.value, result.twr.status, result.twr.reason, result.twr.observations) == (
        None,
        "missing_prices",
        "missing_prices",
        1,
    )
    assert (
        result.max_drawdown.value,
        result.max_drawdown.status,
        result.max_drawdown.reason,
        result.max_drawdown.observations,
    ) == (None, "missing_prices", "missing_prices", None)
    assert result.missing_prices[0].date.isoformat() == "2026-10-15"


def test_empty_ledger_returns_no_transactions_status() -> None:
    case = fixture("portfolio_no_transactions.json")
    valuation = calculate_valuation(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        as_of=case["sessions"][-1],
    )
    performance = calculate_performance(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        period_start=case["sessions"][0],
        period_end=case["sessions"][-1],
    )

    assert (valuation.cash, valuation.nav, valuation.data_status, valuation.data_reason) == (
        d("0"),
        d("0"),
        "no_data",
        "no_transactions",
    )
    assert performance.series == ()
    assert (performance.twr.value, performance.twr.status, performance.twr.reason) == (
        None,
        "no_data",
        "no_transactions",
    )
    assert (performance.max_drawdown.value, performance.max_drawdown.reason) == (None, "no_transactions")


def test_period_after_full_withdrawal_keeps_zero_nav_points() -> None:
    events = [
        {"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "100.00"},
        {"sequence": 2, "date": "2026-10-14", "type": "withdrawal", "amount": "100.00"},
    ]
    result = calculate_performance(
        events,
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"],
        prices=(),
        period_start="2026-10-15",
        period_end="2026-10-16",
    )

    assert [point.nav for point in result.series] == [d("0"), d("0")]
    assert [point.daily_return for point in result.series] == [None, None]
    assert [point.reason for point in result.series] == ["no_nav_baseline", "no_nav_baseline"]
    assert (result.data_status, result.data_reason) == ("no_data", "no_nav_baseline")
    assert (result.twr.value, result.twr.status, result.twr.reason) == (None, "no_data", "no_nav_baseline")
    assert (result.max_drawdown.value, result.max_drawdown.status, result.max_drawdown.reason) == (
        None,
        "no_data",
        "no_nav_baseline",
    )


def test_allocations_by_symbol_type_sector_and_unclassified_sector() -> None:
    case = fixture("allocation_three_asset_types_missing_sector.json")
    result = calculate_allocation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"],
        prices=case["prices"],
        assets=case["assets"],
        as_of=case["as_of"],
    )

    assert result.nav == d("1060.00")
    assert result.cash == d("450.00")
    assert result.cash_weight == d("450") / d("1060")
    assert result.by_symbol["AAPL"].value == d("220")
    assert result.by_symbol["SPY"].weight == d("180") / d("1060")
    assert result.by_asset_type["stock"].value == d("220")
    assert result.by_asset_type["etf"].value == d("180")
    assert result.by_asset_type["gold_etf"].value == d("210")
    assert result.by_sector["Information Technology"].value == d("220")
    assert result.by_sector["unclassified"].value == d("180")
    assert result.by_sector["Gold"].value == d("210")
    assert sum((item.weight for item in result.by_asset_type.values()), d("0")) + result.cash_weight == d("1")


def test_cash_only_allocation_is_full_cash_weight() -> None:
    case = fixture("allocation_cash_only.json")
    result = calculate_allocation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14"],
        prices=(),
        assets=(),
        as_of=case["as_of"],
    )

    assert result.nav == d("250.00")
    assert result.cash_weight == d("1")
    assert result.by_symbol == {}
    assert result.data_status == "ok"


def test_zero_nav_allocation_follows_t03_with_null_weights() -> None:
    case = fixture("allocation_zero_nav.json")
    result = calculate_allocation(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14"],
        prices=case["prices"],
        assets=case["assets"],
        as_of=case["as_of"],
    )

    assert result.nav == d("0")
    assert result.cash == d("0")
    assert result.cash_weight is None
    assert result.by_symbol == {}
    assert result.by_asset_type == {}
    assert result.by_sector == {}
    assert (result.data_status, result.data_reason) == ("ok", None)


def test_sold_out_position_without_metadata_keeps_cash_allocation() -> None:
    case = fixture("allocation_sold_out_missing_metadata.json")
    result = calculate_allocation(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        assets=case["assets"],
        as_of=case["as_of"],
    )

    assert result.cash == d("100.00")
    assert result.nav == d("100.00")
    assert result.cash_weight == d("1")
    assert result.by_symbol == {}
    assert result.by_asset_type == {}
    assert result.by_sector == {}
    assert (result.data_status, result.data_reason) == ("ok", None)


def test_held_position_without_metadata_still_returns_unknown() -> None:
    events = [
        {"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "100.00"},
        {"sequence": 2, "date": "2026-10-14", "type": "buy", "symbol": "DEMO", "quantity": "1", "price": "100.00", "fee": "0.00"},
    ]
    with pytest.raises(AccountingInputError) as error:
        calculate_allocation(
            events,
            xnys_sessions=["2026-10-13", "2026-10-14"],
            prices=[{"symbol": "DEMO", "date": "2026-10-14", "close": "100.00"}],
            assets=[],
            as_of="2026-10-14",
        )

    assert error.value.field == "symbol"
    assert error.value.code == "unknown"
    assert "DEMO" in error.value.message


def test_missing_price_allocation_keeps_cash_and_known_book_values() -> None:
    case = fixture("missing_close.json")
    result = calculate_allocation(
        case["events"],
        xnys_sessions=dates(case),
        prices=case["prices"],
        assets=[{"symbol": "DEMO", "type": "stock", "sector": "Information Technology"}],
        as_of="2026-10-15",
    )

    assert result.cash == d("500.00")
    assert result.nav is None
    assert result.cash_weight is None
    assert result.by_symbol["DEMO"].value is None
    assert result.by_symbol["DEMO"].weight is None
    assert result.by_asset_type["stock"].value is None
    assert result.by_sector["Information Technology"].value is None
    assert (result.data_status, result.data_reason) == ("missing_prices", "missing_prices")


def test_analytics_decimal_context_is_independent_of_caller_precision() -> None:
    case = fixture("twr_price_change_same_session_external_flow.json")
    period = case["period"]
    previous_precision = getcontext().prec
    outputs: list[Decimal | None] = []
    for precision in (8, 28):
        with localcontext() as context:
            context.prec = precision
            result = calculate_performance(
                case["events"],
                xnys_sessions=dates(case),
                prices=case["prices"],
                period_start=period["start"],
                period_end=period["end"],
            )
            outputs.append(result.twr.value)
            assert getcontext().prec == precision
    assert outputs[0] == outputs[1]
    assert getcontext().prec == previous_precision
