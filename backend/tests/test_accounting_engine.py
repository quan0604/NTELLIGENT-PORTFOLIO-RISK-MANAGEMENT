from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, getcontext, localcontext
from pathlib import Path

import pytest

from app.analytics.accounting import (
    AccountingInputError,
    AccountingViolation,
    calculate_accounting,
    validate_transaction_insert,
)

FIXTURES = Path(__file__).parent / "fixtures"


@contextmanager
def engine_call_context():
    """Exercise exceptions crossing contextlib's generator context manager."""
    yield


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def D(value: str | int | Decimal) -> Decimal:
    return Decimal(str(value))


def sessions(case: dict) -> list[str] | None:
    return case.get("sessions")


def test_accounting_basic_buy_sell_fee_and_exact_valuation() -> None:
    case = fixture("accounting_basic.json")
    after_buy = calculate_accounting(
        case["events"][:2],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        valuation_date="2026-10-14",
        prices=case["prices"],
    )
    assert after_buy.cash == D("498.00")
    assert after_buy.positions["DEMO"].quantity == D("5")
    assert after_buy.positions["DEMO"].cost_basis == D("502.00")
    assert after_buy.positions["DEMO"].average_cost == D("100.40")

    result = calculate_accounting(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        valuation_date=case["valuation"]["date"],
        prices=case["prices"],
    )
    assert result.cash == D(case["expected"]["after_sell"]["cash"])
    assert result.positions["DEMO"].quantity == D("3")
    assert result.positions["DEMO"].cost_basis == D("301.20")
    assert result.positions["DEMO"].average_cost == D("100.40")
    assert result.realized_pnl == D("38.20")
    assert result.positions["DEMO"].unrealized_pnl == D("58.80")
    assert result.nav == D("1097.00")


def test_valuation_filters_other_sessions_before_validating_close() -> None:
    case = fixture("accounting_basic.json")
    valuation_date = case["valuation"]["date"]
    sessions = ["2026-10-13", "2026-10-14", valuation_date]
    valuation_price = case["prices"][-1]
    baseline = calculate_accounting(
        case["events"], xnys_sessions=sessions, valuation_date=valuation_date, prices=[valuation_price],
    )
    invalid_close = {"symbol": "DEMO", "date": "2026-10-14", "close": "not-a-number"}

    result = calculate_accounting(
        case["events"], xnys_sessions=sessions, valuation_date=valuation_date,
        prices=[invalid_close, valuation_price],
    )
    assert result == baseline

    with pytest.raises(AccountingInputError) as error:
        calculate_accounting(
            case["events"], xnys_sessions=sessions, valuation_date=valuation_date,
            prices=[{**invalid_close, "date": valuation_date}],
        )
    assert (error.value.field, error.value.code) == ("close", "invalid_format")


def test_cash_dividend_and_separate_fee_are_internal_accounting_events() -> None:
    case = fixture("cash_dividend_and_fee.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=sessions(case),
        valuation_date="2026-10-15",
        prices=case["prices"],
    )
    assert result.event_states[2].cash == D(case["expected"]["cash_after_dividend"])
    assert result.cash == D(case["expected"]["cash"])
    assert result.realized_pnl == D("0")
    assert result.unrealized_pnl == D("0")
    assert result.nav == D("104.00")


def test_off_session_internal_events_are_replayed_and_trade_is_rejected() -> None:
    case = fixture("off_session_events.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=sessions(case),
        valuation_date="2026-10-19",
        prices=case["prices"],
    )
    assert result.cash == D("504.00")
    assert result.nav == D("1004.00")
    assert result.realized_pnl == D("0")
    for rejected in case["rejected_trade_inputs"]:
        with pytest.raises(AccountingInputError) as caught:
            validate_transaction_insert(
                case["events"], rejected, xnys_sessions=sessions(case)
            )
        assert caught.value.code == "non_trading_session"
        assert caught.value.trade_date.isoformat() == rejected["date"]


def test_off_session_buy_error_escapes_contextmanager_as_accounting_input_error() -> None:
    transaction = {
        "sequence": 1,
        "date": "2026-10-17",
        "type": "buy",
        "symbol": "DEMO",
        "quantity": "1",
        "price": "100.00",
        "fee": "0.00",
    }
    with pytest.raises(AccountingInputError) as caught:
        with engine_call_context():
            calculate_accounting([transaction], xnys_sessions=["2026-10-16", "2026-10-19"])
    assert caught.value.code == "non_trading_session"
    assert caught.value.field == "trade_date"


def test_withdrawal_violation_escapes_contextmanager_with_shortfall() -> None:
    deposit = {"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "100.00"}
    withdrawal = {"sequence": 2, "date": "2026-10-14", "type": "withdrawal", "amount": "130.00"}
    with pytest.raises(AccountingViolation) as caught:
        with engine_call_context():
            validate_transaction_insert([deposit], withdrawal)
    assert caught.value.code == "insufficient_cash"
    assert caught.value.shortfall == D("30.00")


def test_accounting_operations_use_fixed_decimal_precision_and_restore_caller_context() -> None:
    case = fixture("fractional_cost_basis_partial_sale.json")
    events = case["events"]
    expected_by_precision: dict[int, tuple[tuple[Decimal, ...], tuple[Decimal, ...]]] = {}
    outer_precision = getcontext().prec

    for caller_precision in (8, 28):
        with localcontext() as caller_context:
            caller_context.prec = caller_precision
            calculated = calculate_accounting(
                events,
                xnys_sessions=sessions(case),
                valuation_date="2026-10-14",
                prices=case["prices"],
            )
            assert getcontext().prec == caller_precision
            position = calculated.positions["DEMO"]
            calculated_signature = (
                calculated.cash,
                position.quantity,
                position.cost_basis,
                position.average_cost,
                calculated.realized_pnl,
                position.unrealized_pnl,
                calculated.nav,
            )

            validated = validate_transaction_insert(
                events[:2], events[2], xnys_sessions=sessions(case)
            )
            assert getcontext().prec == caller_precision
            validated_position = validated.positions["DEMO"]
            validated_signature = (
                validated.cash,
                validated_position.quantity,
                validated_position.cost_basis,
                validated_position.average_cost,
                validated.realized_pnl,
            )
            expected_by_precision[caller_precision] = (calculated_signature, validated_signature)

        assert getcontext().prec == outer_precision

    assert expected_by_precision[8] == expected_by_precision[28]
    assert expected_by_precision[8][0][0] == D("81.975")
    assert expected_by_precision[8][0][4] == D("1.98166666666666666666666667")


def test_decimal_overflow_from_input_is_reported_as_accounting_input_error() -> None:
    huge_deposit = {
        "sequence": 1,
        "date": "2026-10-13",
        "type": "deposit",
        "amount": "1E+999999999",
    }
    with pytest.raises(AccountingInputError) as calculated_error:
        calculate_accounting([huge_deposit])
    assert calculated_error.value.code == "out_of_range"
    assert calculated_error.value.field == "calculation"

    with pytest.raises(AccountingInputError) as validated_error:
        validate_transaction_insert([], huge_deposit)
    assert validated_error.value.code == "out_of_range"
    assert validated_error.value.field == "calculation"


def test_missing_exact_as_of_close_keeps_ledger_values_but_nulls_valuation_totals() -> None:
    case = fixture("accounting_basic.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        valuation_date="2026-10-15",
        prices=[case["prices"][0]],
    )
    assert result.cash == D("737.00")
    assert result.realized_pnl == D("38.20")
    assert result.positions["DEMO"].quantity == D("3")
    assert result.positions["DEMO"].cost_basis == D("301.20")
    assert result.positions["DEMO"].unrealized_pnl is None
    assert result.market_value is None
    assert result.nav is None
    assert [(item.symbol, item.date.isoformat()) for item in result.missing_prices] == [("DEMO", "2026-10-15")]


@pytest.mark.parametrize(
    "prices",
    [
        {"DEMO": "100.00"},
        {"DEMO": {"close": "100.00"}},
        [{"symbol": "DEMO", "close": "100.00"}],
    ],
    ids=["symbol-to-close", "record-by-symbol-without-date", "row-without-date"],
)
def test_valuation_rejects_prices_without_session_date(prices: object) -> None:
    case = fixture("accounting_basic.json")
    with pytest.raises(AccountingInputError) as caught:
        calculate_accounting(
            case["events"],
            xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
            valuation_date="2026-10-15",
            prices=prices,  # type: ignore[arg-type]
        )
    assert caught.value.field == "session_date"
    assert caught.value.code == "required"
    assert "session date" in caught.value.message


@pytest.mark.parametrize(
    "prices",
    [
        [{"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"}],
        {("DEMO", "2026-10-15"): "120.00"},
        {"DEMO": {"date": "2026-10-15", "close": "120.00"}},
    ],
    ids=["session-date-row", "symbol-date-key", "record-by-symbol-with-date"],
)
def test_dated_price_forms_value_only_the_valuation_session(prices: object) -> None:
    case = fixture("accounting_basic.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        valuation_date="2026-10-15",
        prices=prices,  # type: ignore[arg-type]
    )
    assert result.cash == D("737.00")
    assert result.realized_pnl == D("38.20")
    assert result.positions["DEMO"].unrealized_pnl == D("58.80")
    assert result.nav == D("1097.00")


@pytest.mark.parametrize(
    "prices",
    [
        [
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "130.00"},
        ],
        [
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "130.00"},
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
        ],
    ],
    ids=["120-then-130", "130-then-120"],
)
def test_duplicate_price_rows_are_rejected_independent_of_order(prices: object) -> None:
    case = fixture("accounting_basic.json")
    with pytest.raises(AccountingInputError) as caught:
        calculate_accounting(
            case["events"],
            xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
            valuation_date="2026-10-15",
            prices=prices,  # type: ignore[arg-type]
        )
    assert caught.value.code == "duplicate_price_key"
    assert caught.value.field == "session_date"
    assert "DEMO" in caught.value.message
    assert "2026-10-15" in caught.value.message


def test_duplicate_rows_with_the_same_close_are_still_rejected() -> None:
    case = fixture("accounting_basic.json")
    prices = [
        {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
        {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
    ]
    with pytest.raises(AccountingInputError) as caught:
        calculate_accounting(
            case["events"],
            xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
            valuation_date="2026-10-15",
            prices=prices,
        )
    assert caught.value.code == "duplicate_price_key"
    assert "DEMO" in caught.value.message and "2026-10-15" in caught.value.message


@pytest.mark.parametrize(
    "prices",
    [
        {
            ("DEMO", "2026-10-15"): "120.00",
            ("DEMO", date(2026, 10, 15)): "130.00",
        },
        {
            ("DEMO", "2026-10-15"): "120.00",
            "DEMO": {"session_date": date(2026, 10, 15), "close": "120.00"},
        },
    ],
    ids=["tuple-keys-normalize-to-same-date", "tuple-key-and-symbol-record"],
)
def test_duplicate_keys_across_date_representations_are_rejected(prices: object) -> None:
    case = fixture("accounting_basic.json")
    with pytest.raises(AccountingInputError) as caught:
        calculate_accounting(
            case["events"],
            xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
            valuation_date="2026-10-15",
            prices=prices,  # type: ignore[arg-type]
        )
    assert caught.value.code == "duplicate_price_key"
    assert "DEMO" in caught.value.message and "2026-10-15" in caught.value.message


@pytest.mark.parametrize(
    "prices",
    [
        [
            {"symbol": "DEMO", "session_date": "2026-10-14", "close": "100.00"},
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
        ],
        [
            {"symbol": "DEMO", "session_date": "2026-10-15", "close": "120.00"},
            {"symbol": "DEMO", "session_date": "2026-10-14", "close": "100.00"},
        ],
    ],
    ids=["prior-then-current", "current-then-prior"],
)
def test_different_session_prices_are_not_duplicates_and_order_does_not_change_nav(prices: object) -> None:
    case = fixture("accounting_basic.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=["2026-10-13", "2026-10-14", "2026-10-15"],
        valuation_date="2026-10-15",
        prices=prices,  # type: ignore[arg-type]
    )
    assert result.positions["DEMO"].valuation_close == D("120.00")
    assert result.positions["DEMO"].unrealized_pnl == D("58.80")
    assert result.nav == D("1097.00")


def test_same_day_replay_reports_first_negative_event_by_date_and_sequence() -> None:
    case = fixture("insufficient_cash_same_day.json")
    with pytest.raises(AccountingViolation) as caught:
        calculate_accounting(case["events"], xnys_sessions=sessions(case), opening_cash=case["opening_cash"])
    error = caught.value
    assert error.code == case["expected"]["error_code"]
    assert error.trade_date.isoformat() == case["expected"]["first_negative_transaction"]["date"]
    assert error.sequence == case["expected"]["first_negative_transaction"]["sequence"]
    assert error.shortfall == D("502")
    assert error.to_error_detail()["sequence"] == 1


def test_withdrawal_shortfall_maps_to_b6_for_unpersisted_candidate() -> None:
    case = fixture("insufficient_cash_overwithdrawal.json")
    with pytest.raises(AccountingViolation) as caught:
        validate_transaction_insert(
            case["events"][:1],
            case["events"][1],
            xnys_sessions=sessions(case),
            opening_cash=case["opening_cash"],
        )
    error = caught.value
    assert error.code == "insufficient_cash"
    assert error.sequence == 2  # Internal sequence identifies the first bad replay event.
    assert error.shortfall == D("30.00")
    assert error.to_error_detail() == {
        "field": "amount",
        "code": "insufficient_cash",
        "message": "Không đủ tiền mặt vào ngày 2026-10-14.",
        "transaction_id": None,
        "sequence": None,
        "trade_date": "2026-10-14",
        "shortfall": "30.00",
    }


def test_candidate_without_storage_sequence_uses_ephemeral_max_plus_one() -> None:
    case = fixture("insufficient_cash_overwithdrawal.json")
    candidate = dict(case["events"][1])
    candidate.pop("sequence")
    with pytest.raises(AccountingViolation) as caught:
        validate_transaction_insert(case["events"][:1], candidate, xnys_sessions=sessions(case))
    assert caught.value.sequence == 2
    assert caught.value.to_error_detail()["sequence"] is None


def test_sell_quantity_shortfall_maps_symbol_and_does_not_change_inputs() -> None:
    case = fixture("insufficient_quantity.json")
    prior = case["events"][:2]
    candidate = case["events"][2]
    original_prior = json.loads(json.dumps(prior))
    original_candidate = json.loads(json.dumps(candidate))
    with pytest.raises(AccountingViolation) as caught:
        validate_transaction_insert(prior, candidate, xnys_sessions=sessions(case))
    error = caught.value
    assert error.code == "insufficient_quantity"
    assert error.field == "quantity"
    assert error.symbol == "DEMO"
    assert error.sequence == 3
    assert error.shortfall == D("1")
    assert error.to_error_detail()["symbol"] == "DEMO"
    assert error.to_error_detail()["transaction_id"] is None
    assert prior == original_prior
    assert candidate == original_candidate


def test_backdated_insert_identifies_existing_trade_first_made_negative() -> None:
    case = fixture("backdated_insert_existing_trade_first_negative.json")
    with pytest.raises(AccountingViolation) as caught:
        validate_transaction_insert(
            case["stored_events_before_attempt"],
            case["attempted_event"],
            xnys_sessions=sessions(case),
        )
    error = caught.value
    expected = case["expected"]["error"]
    assert error.code == expected["code"]
    assert error.transaction_id == expected["transaction_id"]
    assert error.sequence == expected["sequence"]
    assert error.trade_date.isoformat() == expected["trade_date"]
    assert error.shortfall == D(expected["shortfall"])
    assert error.to_error_detail()["sequence"] == 2
    assert error.to_error_detail()["transaction_id"] == "tx-buy-02"


def test_sell_all_then_rebuy_resets_basis_and_keeps_realized_pnl() -> None:
    case = fixture("sell_all_and_rebuy.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=sessions(case),
        valuation_date="2026-10-15",
        prices=case["prices"],
    )
    sold_out = result.event_states[2].positions["DEMO"]
    assert sold_out.quantity == D("0")
    assert sold_out.cost_basis == D("0")
    assert sold_out.average_cost is None
    assert sold_out.realized_pnl == D("76.00")
    assert result.event_states[3].cash == D("0.00")
    rebought = result.positions["DEMO"]
    assert rebought.quantity == D("2")
    assert rebought.cost_basis == D("304.00")
    assert rebought.average_cost == D("152.00")
    assert result.realized_pnl == D("76.00")
    assert rebought.unrealized_pnl == D("-4.00")
    assert result.nav == D("300.00")


def test_fractional_cost_basis_is_not_rounded_during_partial_sale() -> None:
    case = fixture("fractional_cost_basis_partial_sale.json")
    result = calculate_accounting(
        case["events"],
        xnys_sessions=sessions(case),
        valuation_date="2026-10-14",
        prices=case["prices"],
    )
    expected = case["expected"]["after_partial_sell"]
    assert result.cash == D(expected["cash_before_api_rounding"])
    assert result.positions["DEMO"].quantity == D("2")
    assert result.positions["DEMO"].cost_basis == D(expected["cost_basis_before_rounding"])
    assert result.positions["DEMO"].average_cost == result.positions["DEMO"].cost_basis / D("2")
    assert result.realized_pnl == D(expected["realized_pnl_before_rounding"])
    assert result.positions["DEMO"].unrealized_pnl == D(expected["unrealized_pnl_before_rounding"])
    assert result.nav == D(expected["nav_before_rounding"])
