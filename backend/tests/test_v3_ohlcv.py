from decimal import Decimal

import pytest

from app.market_data.calendar import load_demo_calendar
from app.market_data.catalog import load_demo_catalog
from app.market_data.csv_importer import parse_price_csv

OHLCV_HEADER = "symbol,session_date,close,source,open,high,low,volume\n"


def parse(text: str):
    return parse_price_csv(text, catalog=load_demo_catalog(), calendar=load_demo_calendar(), is_simulated=True)


def test_four_column_csv_still_works_with_null_ohlc():
    batch = parse("symbol,session_date,close,source\nAAPL,2026-10-13,100.00,fixture\n")
    [row] = batch.records
    assert (row.close, row.open, row.volume) == (Decimal("100.00"), None, None)


def test_eight_column_csv_reads_ohlcv():
    batch = parse(
        "symbol,session_date,close,source,open,high,low,volume\nAAPL,2026-10-13,100,fixture,99,101,98,1500000\n"
    )
    [row] = batch.records
    assert (row.open, row.high, row.low, row.volume) == (Decimal("99"), Decimal("101"), Decimal("98"), 1500000)


def test_inconsistent_or_partial_ohlc_is_rejected():
    header = "symbol,session_date,close,source,open,high,low,volume\n"
    for line, code in [
        ("AAPL,2026-10-13,100,fixture,99,97,98,1\n", "inconsistent_ohlc"),
        ("AAPL,2026-10-13,100,fixture,99,,,1\n", "incomplete_ohlc"),
        ("AAPL,2026-10-13,100,fixture,99,101,98,-5\n", "invalid_volume"),
    ]:
        batch = parse(header + line)
        assert batch.records == () and code in {issue.code for issue in batch.errors}, line


@pytest.mark.parametrize(
    ("tail", "code"),
    [
        ("99,101,98,9223372036854775808", "invalid_volume"),
        ("99,101,0.000000001,1", "invalid_ohlc"),
        ("99,101,98," + "9" * 4400, "invalid_volume"),
    ],
    ids=["volume-bigint-overflow", "low-rounds-to-zero", "volume-oversized-text"],
)
def test_ohlcv_overflow_and_precision_are_reported_not_raised(tail, code):
    batch = parse(OHLCV_HEADER + f"AAPL,2026-10-13,100,fixture,{tail}\n")
    assert batch.records == ()
    assert [issue.code for issue in batch.errors] == [code]


def test_volume_bounds_accept_zero_and_bigint_max():
    for volume in ("0", "9223372036854775807"):
        [row] = parse(OHLCV_HEADER + f"AAPL,2026-10-13,100,fixture,99,101,98,{volume}\n").records
        assert row.volume == int(volume)


def test_extra_columns_message_counts_values_beyond_header():
    batch = parse("symbol,session_date,close,source\nAAPL,2026-10-13,100,fixture,extra\n")
    [issue] = batch.errors
    assert issue.code == "extra_columns"
    assert "1 value" in issue.message and "4 header columns" in issue.message
