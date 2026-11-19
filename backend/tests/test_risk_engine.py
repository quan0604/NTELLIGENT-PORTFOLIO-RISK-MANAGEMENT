from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

import pytest

from app.analytics import (
    AccountingInputError,
    RiskMetric,
    calculate_allocation,
    calculate_concentration,
    calculate_pearson,
    calculate_performance,
    calculate_risk_metrics,
)

FIXTURES = Path(__file__).parent / "fixtures"
DEMO = [{"symbol": "DEMO", "asset_type": "stock", "sector": "Demo Sector"}]


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def metric_payload(metric: RiskMetric) -> dict:
    """Model the API boundary only for comparison against T03 hand calculations."""
    value = metric.value
    if value is not None:
        if metric.unit == "percent":
            value *= 100
        value = str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return {
        "value": value,
        "unit": metric.unit,
        "status": metric.status,
        "reason": metric.reason,
        "observations": metric.observations,
    }


def missing_payload(metric: RiskMetric) -> list[dict]:
    return [{"symbol": gap.symbol, "date": gap.date.isoformat()} for gap in metric.missing_prices]


def performance(case: dict, period: dict | None = None):
    sessions = case["sessions"]
    selected = period or case.get("period", {"start": sessions[0], "end": sessions[-1]})
    return calculate_performance(
        case["events"], xnys_sessions=sessions, prices=case["prices"],
        period_start=selected["start"], period_end=selected["end"],
    )


@pytest.mark.parametrize(
    "name",
    ["risk_sharpe_nonzero_mean_20", "risk_metrics_missing_gap_20", "risk_metrics_missing_gap_20_positive_variance"],
)
def test_volatility_and_sharpe(name: str) -> None:
    case = fixture(name)
    result = performance(case)
    expected = case["expected"]
    metrics = calculate_risk_metrics(result)

    assert [p.date.isoformat() for p in result.series if p.daily_return is not None] == expected["valid_return_dates"]
    assert [p.date.isoformat() for p in result.series if p.reason == "missing_prices"] == expected.get(
        "excluded_return_dates", []
    )
    for key in ("volatility", "sharpe"):
        metric = getattr(metrics, key)
        assert metric_payload(metric) == expected[key]
        assert missing_payload(metric) == expected.get("missing_prices", [])
        assert metric.period_start.isoformat() == case["period"]["start"]
        assert metric.period_end.isoformat() == case["period"]["end"]


def test_volatility_and_sharpe_reject_19_variable_returns() -> None:
    case = fixture("risk_sharpe_nonzero_mean_20")
    period = {**case["period"], "end": case["sessions"][-2]}
    result = performance(case, period)
    returns = [point.daily_return for point in result.series if point.daily_return is not None]
    assert len(returns) == 19
    assert len(set(returns)) > 1

    metrics = calculate_risk_metrics(result)
    for metric in (metrics.volatility, metrics.sharpe):
        assert (metric.value, metric.observations, metric.status, metric.reason) == (
            None, 19, "insufficient_data", "insufficient_observations",
        )


def test_missing_close_under_threshold_and_discontinuous_drawdown() -> None:
    case = fixture("missing_close")
    metrics = calculate_risk_metrics(performance(case))
    for key, expected in case["expected"]["risk"].items():
        metric = getattr(metrics, key)
        assert metric_payload(metric) == expected
        assert missing_payload(metric) == case["expected"]["missing_prices"]


def test_drawdown_from_100_120_90() -> None:
    case = fixture("max_drawdown")
    prices = [{"symbol": "DEMO", "date": row["date"], "close": row["index"]} for row in case["twr_index"]]
    events = [
        {"date": prices[0]["date"], "sequence": 1, "type": "deposit", "amount": "100"},
        {"date": prices[0]["date"], "sequence": 2, "type": "buy", "symbol": "DEMO", "quantity": "1", "price": "100"},
    ]
    result = performance({"sessions": [row["date"] for row in prices], "prices": prices, "events": events})
    metric = calculate_risk_metrics(result).max_drawdown
    assert metric.value == Decimal("0.25")
    assert metric_payload(metric) == case["expected"]["max_drawdown"]


@pytest.mark.parametrize("index", range(4))
def test_drawdown_at_recapitalization_boundary(index: int) -> None:
    case = fixture("period_boundary_recapitalization")
    period = case["periods"][index]
    metric = calculate_risk_metrics(performance(case, period)).max_drawdown
    assert metric_payload(metric) == case["expected"][period["name"]]["max_drawdown"]


def test_drawdown_in_period_with_recovered_nav_baseline() -> None:
    recovery = fixture("risk_drawdown_recovered_close")
    case = fixture(Path(recovery["extends"]).stem)
    case["sessions"].append(recovery["extra_session"])
    case["prices"].append(recovery["extra_close"])
    result = performance(case, recovery["period"])
    metric = calculate_risk_metrics(result).max_drawdown
    expected = recovery["expected"]
    assert result.baseline.nav == Decimal(expected["baseline_nav"])
    assert result.series[0].nav == Decimal(expected["end_nav"])
    assert abs(metric.value - Decimal(1) / Decimal(21)) < Decimal("1e-27")
    assert metric_payload(metric) == expected["max_drawdown"]
    assert metric.missing_prices == ()


@pytest.mark.parametrize(
    "name,diagonal_count",
    [
        ("pearson_missing_gap_19", 21),
        ("pearson_missing_gap_20_stationary", 22),
        ("pearson_missing_gap_20_positive_variance", 22),
        ("pearson_nonunit_correlation_20", 20),
    ],
)
def test_pearson_fixture(name: str, diagonal_count: int) -> None:
    case = fixture(name)
    expected = case["expected"]
    matrix = calculate_pearson(
        ["AAA", "BBB"], xnys_sessions=case["sessions"], prices=case["prices"],
        period_start=case["period"]["start"], period_end=case["period"]["end"],
    )
    aaa, cross = matrix[0]
    reverse, bbb = matrix[1]
    pair_expected = expected.get("correlation") or {
        "unit": "ratio", **{key: value for key, value in expected["pair"].items() if key != "symbols"}
    }
    assert metric_payload(cross) == metric_payload(reverse) == pair_expected
    assert cross.symbols == ("AAA", "BBB")
    assert reverse.symbols == ("BBB", "AAA")
    assert missing_payload(cross) == missing_payload(aaa) == expected["missing_prices"]
    assert missing_payload(reverse) == expected["missing_prices"]
    assert bbb.missing_prices == ()
    assert aaa.observations == cross.observations
    assert bbb.observations == diagonal_count
    assert aaa.status == cross.status
    assert bbb.status == ("undefined" if "stationary" in name or diagonal_count == 21 else "ok")
    if name == "pearson_nonunit_correlation_20":
        assert cross.value == Decimal("0.8")
        assert aaa.value == bbb.value == Decimal(1)


def test_pearson_baseline_missing_only_affects_its_pair_and_period() -> None:
    dates = ["2026-10-16", "2026-10-19", "2026-10-20", "2026-10-21"]
    prices = {
        (symbol, day): "100"
        for symbol in ("A", "B", "C")
        for day in dates
        if (symbol, day) not in {("A", dates[0]), ("C", dates[3])}
    }
    matrix = calculate_pearson(
        ["C", "A", "B"], xnys_sessions=dates, prices=prices,
        period_start=dates[1], period_end=dates[2],
    )
    c_b, a_b = matrix[0][2], matrix[1][2]
    assert c_b.symbols == ("C", "B")
    assert c_b.observations == 2
    assert a_b.observations == 1
    assert a_b.period_start == date.fromisoformat(dates[1])
    assert a_b.period_end == date.fromisoformat(dates[2])
    assert missing_payload(a_b) == [{"symbol": "A", "date": dates[0]}]
    assert c_b.missing_prices == ()


def test_pearson_accepts_price_generator_and_reports_both_gaps() -> None:
    dates = ["2026-10-16", "2026-10-19", "2026-10-20"]
    rows = (
        {"symbol": symbol, "session_date": day, "close": "100"}
        for symbol, day in [("B", dates[0]), ("A", dates[1]), ("B", dates[1]), ("A", dates[2])]
    )
    matrix = calculate_pearson(
        ["A", "B"], xnys_sessions=dates, prices=rows, period_start=dates[1], period_end=dates[2],
    )
    assert matrix[0][1].observations == 0
    assert missing_payload(matrix[0][1]) == [
        {"symbol": "A", "date": dates[0]}, {"symbol": "B", "date": dates[2]},
    ]


def test_pearson_rejects_duplicate_normalized_closes() -> None:
    dates = ["2026-10-16", "2026-10-19"]
    with pytest.raises(AccountingInputError) as error:
        calculate_pearson(
            ["A"], xnys_sessions=dates, prices={("A", dates[0]): "100", ("A", date.fromisoformat(dates[0])): "101"},
            period_start=dates[1], period_end=dates[1],
        )
    assert error.value.code == "duplicate_price_key"


def concentration(name: str, sessions: list[str] | None = None, as_of: str | None = None):
    case = fixture(name)
    sessions = sessions or case["sessions"]
    allocation = calculate_allocation(
        case["events"], xnys_sessions=sessions, prices=case.get("prices"), assets=case.get("assets", DEMO),
        as_of=as_of or case.get("as_of") or sessions[-1],
    )
    return calculate_concentration(allocation)


def test_basic_concentration() -> None:
    result = concentration("accounting_basic", ["2026-10-13", "2026-10-14", "2026-10-15"])
    assert result.largest_position_symbol == "DEMO"
    assert result.largest_position.value == Decimal(360) / Decimal(1097)
    assert result.cash_weight.value == Decimal(737) / Decimal(1097)
    assert metric_payload(result.largest_position)["value"] == "32.82"
    assert metric_payload(result.cash_weight)["value"] == "67.18"
    assert result.by_symbol["DEMO"] == result.by_sector["Demo Sector"] == result.largest_position
    assert result.cash_weight.period_start == result.cash_weight.period_end == date(2026, 10, 15)
    assert result.cash_weight.observations == 1


@pytest.mark.parametrize("symbols", [("AAA", "BBB"), ("BBB", "AAA")])
def test_concentration_breaks_equal_market_value_ties_by_symbol(symbols: tuple[str, str]) -> None:
    session = "2026-10-13"
    transactions = [{"sequence": 1, "date": session, "type": "deposit", "amount": "250"}]
    for sequence, symbol in enumerate(symbols, start=2):
        transactions.append({
            "sequence": sequence, "date": session, "type": "buy",
            "symbol": symbol, "quantity": "1", "price": "100",
        })
    allocation = calculate_allocation(
        transactions,
        xnys_sessions=[session],
        prices={(symbol, session): "100" for symbol in symbols},
        assets=[{"symbol": symbol, "asset_type": "stock"} for symbol in symbols],
        as_of=session,
    )
    # T12 already sorts allocations. Also exercise both orders at the T15 boundary.
    allocation = replace(allocation, by_symbol={symbol: allocation.by_symbol[symbol] for symbol in symbols})
    result = calculate_concentration(allocation)

    assert allocation.nav == Decimal("250")
    assert allocation.by_symbol["AAA"].value == allocation.by_symbol["BBB"].value == Decimal("100")
    assert result.largest_position_symbol == "AAA"
    assert result.largest_position.value == Decimal("0.4")


@pytest.mark.parametrize("name", ["allocation_cash_only", "allocation_sold_out_missing_metadata"])
def test_concentration_cash_only_and_sold_out(name: str) -> None:
    result = concentration(name, ["2026-10-13", "2026-10-14"])
    assert result.largest_position_symbol is None
    assert result.by_sector == result.by_symbol == {}
    assert result.largest_position.value is None
    assert (result.largest_position.status, result.largest_position.reason) == ("no_data", "no_positions")
    assert result.cash_weight.value == Decimal(1)


def test_zero_nav_concentration() -> None:
    result = concentration("allocation_zero_nav", ["2026-10-13", "2026-10-14"])
    for metric in (result.largest_position, result.cash_weight):
        assert (metric.value, metric.status, metric.reason, metric.observations) == (
            None, "no_data", "no_positions", None,
        )


def test_concentration_preserves_unclassified_sector() -> None:
    result = concentration(
        "allocation_three_asset_types_missing_sector", ["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"]
    )
    assert result.largest_position_symbol == "AAPL"
    assert result.by_sector["unclassified"].value == Decimal(180) / Decimal(1060)
    assert sum(metric.value for metric in result.by_sector.values()) + result.cash_weight.value == Decimal(1)


def test_concentration_missing_close_leaves_all_weights_unavailable() -> None:
    result = concentration("missing_close", as_of="2026-10-15")
    assert result.largest_position_symbol is None
    for metric in (result.largest_position, result.cash_weight, *result.by_symbol.values(), *result.by_sector.values()):
        assert (metric.value, metric.status, metric.reason) == (None, "missing_prices", "missing_prices")
        assert missing_payload(metric) == [{"symbol": "DEMO", "date": "2026-10-15"}]


def test_risk_is_independent_of_callers_precision() -> None:
    result = performance(fixture("risk_sharpe_nonzero_mean_20"))
    expected = calculate_risk_metrics(result)
    with localcontext() as context:
        context.prec = 2
        assert calculate_risk_metrics(result) == expected
    assert expected.volatility.value != Decimal("0.1222")
    assert expected.sharpe.value != Decimal("5.16")


def test_cash_only_performance_counts_return_after_funding() -> None:
    case = fixture("allocation_cash_only")
    case.update(sessions=["2026-10-13", "2026-10-14"], prices=[])
    metrics = calculate_risk_metrics(performance(case))
    assert metrics.volatility.observations == metrics.sharpe.observations == 1
    assert (metrics.max_drawdown.value, metrics.max_drawdown.observations, metrics.max_drawdown.status) == (
        Decimal(0), 2, "ok",
    )


def test_empty_ledger_keeps_no_transactions_drawdown_and_concentration() -> None:
    case = fixture("portfolio_no_transactions")
    result = performance(case)
    metrics = calculate_risk_metrics(result)
    allocation_weights = concentration("portfolio_no_transactions")

    assert (result.data_status, result.data_reason) == ("no_data", "no_transactions")
    for metric in (metrics.volatility, metrics.sharpe):
        assert (metric.value, metric.observations, metric.status, metric.reason) == (
            None, 0, "insufficient_data", "insufficient_observations",
        )
    for metric in (result.twr, metrics.max_drawdown):
        assert (metric.value, metric.observations, metric.status, metric.reason) == (
            None, 0, "no_data", "no_transactions",
        )
    for metric in (allocation_weights.largest_position, allocation_weights.cash_weight):
        assert (metric.value, metric.status, metric.reason) == (None, "no_data", "no_transactions")
