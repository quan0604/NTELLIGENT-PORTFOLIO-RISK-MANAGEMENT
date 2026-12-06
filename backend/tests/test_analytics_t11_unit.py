"""T11 không cần PostgreSQL: kỳ tính (kẹp cuối tháng, YTD, ALL), làm tròn B5, nguồn giá, sắp xếp, ngưỡng 200."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.analytics.accounting import MissingPrice
from app.core.errors import ApiError
from app.services import analytics as svc
from app.services.prices import PriceRow
from app.schemas.analytics import AllocationItemOut, WeightOut


# ----------------------------------------------------------------- kỳ tính và start hiệu lực
@pytest.mark.parametrize(
    ("period", "as_of", "expected"),
    [
        ("1M", date(2026, 10, 15), date(2026, 9, 15)),
        ("3M", date(2026, 10, 15), date(2026, 7, 15)),
        ("6M", date(2026, 10, 15), date(2026, 4, 15)),
        ("1Y", date(2026, 10, 15), date(2025, 10, 15)),
        ("YTD", date(2026, 10, 15), date(2026, 1, 1)),
        ("1M", date(2026, 3, 31), date(2026, 2, 28)),  # tháng đích ngắn hơn: kẹp về 28/2
        ("1M", date(2024, 3, 31), date(2024, 2, 29)),  # năm nhuận
        ("3M", date(2026, 5, 31), date(2026, 2, 28)),
        ("1Y", date(2024, 2, 29), date(2023, 2, 28)),  # 29/2 năm nhuận lùi về năm không nhuận
        ("1M", date(2024, 1, 31), date(2023, 12, 31)),
        ("6M", date(2026, 8, 31), date(2026, 2, 28)),
    ],
)
def test_calendar_start_clamps_to_month_end(period: str, as_of: date, expected: date) -> None:
    assert svc.calendar_start(period, as_of) == expected


def test_effective_start_is_max_of_calendar_and_first_transaction() -> None:
    as_of = date(2026, 10, 15)
    first = date(2026, 10, 13)
    for period in ("1M", "3M", "6M", "1Y", "YTD"):
        assert svc.effective_start(period, as_of, first) == first
    assert svc.effective_start("ALL", as_of, first) == first


def test_effective_start_before_first_transaction_collapses_to_as_of() -> None:
    # as_of trước giao dịch đầu: start = end = as_of, mọi kỳ.
    as_of = date(2026, 10, 9)
    first = date(2026, 10, 13)
    for period in ("1M", "3M", "6M", "1Y", "YTD", "ALL"):
        assert svc.effective_start(period, as_of, first) == as_of


def test_effective_start_all_without_transactions_is_as_of() -> None:
    assert svc.effective_start("ALL", date(2026, 10, 15), None) == date(2026, 10, 15)


def test_effective_start_keeps_calendar_start_when_history_is_older() -> None:
    # Kỳ 1M ngắn hơn lịch sử: start theo lịch (17/10 là thứ Bảy, vẫn là start hiệu lực).
    assert svc.effective_start("1M", date(2026, 11, 17), date(2026, 10, 13)) == date(2026, 10, 17)


def test_previous_session_is_the_session_before_start() -> None:
    sessions = [date(2026, 10, 13), date(2026, 10, 14), date(2026, 10, 15)]
    assert svc._previous_session(sessions, date(2026, 10, 13)) is None
    assert svc._previous_session(sessions, date(2026, 10, 14)) == date(2026, 10, 13)
    assert svc._previous_session(sessions, date(2026, 10, 17)) == date(2026, 10, 15)


# ----------------------------------------------------------------- làm tròn B5
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("0.125"), "0.13"),
        (Decimal("2.345"), "2.35"),
        (Decimal("-0.125"), "-0.13"),
        (Decimal("-0.001"), "0.00"),
        (Decimal("0"), "0.00"),
        (Decimal("1097"), "1097.00"),
        (Decimal("1.005"), "1.01"),
    ],
)
def test_money_rounds_half_up_once_to_two_places(value: Decimal, expected: str) -> None:
    assert svc.money(value) == expected


@pytest.mark.parametrize(
    ("ratio", "expected"),
    [
        (Decimal("0.0970"), "9.70"),
        (Decimal("0.09698"), "9.70"),  # 9,698 làm tròn một lần
        (Decimal("0.00125"), "0.13"),  # 0,125 làm tròn HALF_UP
        (Decimal("-0.002"), "-0.20"),
        (Decimal("0.3282"), "32.82"),
    ],
)
def test_percent_multiplies_then_rounds_once(ratio: Decimal, expected: str) -> None:
    assert svc.percent(ratio) == expected


def test_money_or_none_and_percent_or_none_keep_null() -> None:
    assert svc.money_or_none(None) is None
    assert svc.percent_or_none(None) is None


def test_price_and_quantity_text_keep_precision() -> None:
    assert svc.price_text(Decimal("120")) == "120.00"
    assert svc.price_text(Decimal("100.5")) == "100.50"
    assert svc.price_text(Decimal("100.123456")) == "100.123456"
    assert svc.quantity_text(Decimal("3.00000000")) == "3"
    assert svc.quantity_text(Decimal("0.5")) == "0.5"


# ----------------------------------------------------------------- nguồn giá đã dùng
def _row(symbol: str, source: str, simulated: bool) -> PriceRow:
    return PriceRow(symbol=symbol, session_date=date(2026, 10, 15), close=Decimal("1"), source=source, is_simulated=simulated)


def test_source_summary_none_when_no_price_used() -> None:
    assert svc._source_summary(set(), {}) == (None, False)


def test_source_summary_single_source_and_simulated_flag() -> None:
    index = {("DEMO", date(2026, 10, 15)): _row("DEMO", "fixture", True)}
    assert svc._source_summary({("DEMO", date(2026, 10, 15))}, index) == ("fixture", True)


def test_source_summary_mixed_when_two_sources_and_any_simulated_is_true() -> None:
    index = {
        ("DEMO", date(2026, 10, 14)): _row("DEMO", "csv", False),
        ("DEMO", date(2026, 10, 15)): _row("DEMO", "fixture", True),
    }
    used = {("DEMO", date(2026, 10, 14)), ("DEMO", date(2026, 10, 15))}
    assert svc._source_summary(used, index) == ("mixed", True)


def test_source_summary_real_prices_only_is_not_simulated() -> None:
    index = {("DEMO", date(2026, 10, 14)): _row("DEMO", "csv", False), ("AAA", date(2026, 10, 14)): _row("AAA", "csv", False)}
    used = set(index)
    assert svc._source_summary(used, index) == ("csv", False)


def test_source_summary_ignores_used_keys_without_a_row() -> None:
    index = {("DEMO", date(2026, 10, 15)): _row("DEMO", "fixture", True)}
    assert svc._source_summary({("AAA", date(2026, 10, 15))}, index) == (None, False)


# ----------------------------------------------------------------- danh sách thiếu giá: 200 và tổng thật
def test_missing_prices_are_sorted_by_date_then_symbol_and_capped_at_200() -> None:
    items = [MissingPrice(symbol=f"S{n:03d}", date=date(2026, 10, 1 + n % 28)) for n in range(250)]
    listed, total = svc._missing(tuple(items))
    assert total == 250
    assert len(listed) == 200
    keys = [(item.date, item.symbol) for item in listed]
    assert keys == sorted(keys)


def test_missing_prices_small_list_is_complete() -> None:
    items = (MissingPrice(symbol="DEMO", date=date(2026, 10, 15)), MissingPrice(symbol="AAA", date=date(2026, 10, 14)))
    listed, total = svc._missing(items)
    assert total == 2
    assert [(item.symbol, item.date.isoformat()) for item in listed] == [("AAA", "2026-10-14"), ("DEMO", "2026-10-15")]


# ----------------------------------------------------------------- phân bổ: sắp xếp và nhãn
def test_allocation_items_sort_by_value_desc_then_key_asc_with_null_last() -> None:
    raw = [
        svc._RawItem(key="ZZZ", label="ZZZ", value=Decimal("100"), weight=Decimal("0.1")),
        svc._RawItem(key="AAA", label="AAA", value=Decimal("100"), weight=Decimal("0.1")),
        svc._RawItem(key="MMM", label="MMM", value=Decimal("250.5"), weight=Decimal("0.25")),
        svc._RawItem(key="NUL", label="NUL", value=None, weight=None),
    ]
    items = svc._sorted_items(raw)
    assert [item.key for item in items] == ["MMM", "AAA", "ZZZ", "NUL"]
    assert items[0].value == "250.50"
    assert items[0].weight == WeightOut(value="25.00", unit="percent")
    assert items[-1].value is None and items[-1].weight == WeightOut(value=None, unit="percent")


def test_allocation_item_model_accepts_null_value_and_weight() -> None:
    item = AllocationItemOut(key="DEMO", label="DEMO", value=None, weight=WeightOut(value=None))
    assert item.model_dump()["weight"] == {"value": None, "unit": "percent"}


def test_check_dimension_rejects_unknown_values_with_invalid_choice() -> None:
    assert svc.check_dimension("sector") == "sector"
    with pytest.raises(ApiError) as caught:
        svc.check_dimension("color")
    assert caught.value.status_code == 422
    assert caught.value.details == [
        {"field": "dimension", "code": "invalid_choice", "message": "Phân bổ phải là symbol, asset_type, sector, exchange hoặc currency."}
    ]


def test_period_code_defaults_to_all_and_rejects_unknown() -> None:
    assert svc._period_code(None) == "ALL"
    assert svc._period_code("1Y") == "1Y"
    with pytest.raises(ApiError) as caught:
        svc._period_code("2Y")
    assert caught.value.details[0]["code"] == "invalid_choice"
    assert caught.value.details[0]["field"] == "period"


def test_asset_type_labels_match_contract_example() -> None:
    assert svc.ASSET_TYPE_LABELS["stock"] == "Cổ phiếu"
    assert svc.UNCLASSIFIED_LABEL == "Chưa phân loại"
