import json
from datetime import date
from decimal import Decimal
from io import StringIO
from typing import Sequence

import pytest

from app.market_data.calendar import XNYSCalendar, load_demo_calendar
from app.market_data.catalog import Asset, DATA_DIR, load_demo_catalog
from app.market_data.csv_importer import import_price_csv, parse_price_csv
from app.market_data.types import PriceKey, PriceRecord, UpsertCounts


class InMemoryPriceRepository:
    """Test adapter for the future TV2 SQLAlchemy repository."""

    def __init__(self) -> None:
        self.rows: dict[PriceKey, PriceRecord] = {}

    def upsert_by_symbol_and_session_date(
        self, records: Sequence[PriceRecord]
    ) -> UpsertCounts:
        inserted = updated = unchanged = 0
        for record in records:
            previous = self.rows.get(record.key)
            if previous is None:
                self.rows[record.key] = record
                inserted += 1
            elif previous == record:
                unchanged += 1
            else:
                self.rows[record.key] = record
                updated += 1
        return UpsertCounts(inserted=inserted, updated=updated, unchanged=unchanged)


def _inputs() -> tuple[dict[str, Asset], XNYSCalendar, tuple[PriceKey, ...]]:
    catalog = load_demo_catalog()
    calendar = load_demo_calendar()
    expected = tuple(
        PriceKey(symbol=symbol, session_date=session)
        for symbol in catalog
        for session in sorted(calendar.sessions)
    )
    return catalog, calendar, expected


def _csv_text(name: str) -> str:
    return (DATA_DIR / name).read_text(encoding="utf-8")


def test_demo_csv_import_twice_and_corrected_price_upserts_same_key() -> None:
    catalog, calendar, expected = _inputs()
    repository = InMemoryPriceRepository()
    original_csv = _csv_text("price_history_demo.csv")

    first = import_price_csv(
        original_csv,
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert first.status == "success"
    assert first.counts == UpsertCounts(inserted=20, updated=0, unchanged=0)
    assert len(repository.rows) == 20
    assert all(record.is_simulated for record in repository.rows.values())

    second = import_price_csv(
        original_csv,
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert second.status == "success"
    assert second.counts == UpsertCounts(inserted=0, updated=0, unchanged=20)
    assert len(repository.rows) == 20

    corrected = import_price_csv(
        _csv_text("price_history_demo_corrected.csv"),
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        is_simulated=True,
        expected_pairs=expected,
    )
    key = PriceKey("AAPL", date(2026, 10, 14))
    assert corrected.status == "success"
    assert corrected.counts == UpsertCounts(inserted=0, updated=1, unchanged=19)
    assert len(repository.rows) == 20
    assert repository.rows[key].close == Decimal("102.50")


def test_bad_rows_report_symbol_date_and_nonfinite_or_nonpositive_prices() -> None:
    catalog, calendar, _ = _inputs()
    expected_bad_price_pairs = (
        PriceKey("AAPL", date(2026, 10, 14)),
        PriceKey("MSFT", date(2026, 10, 15)),
        PriceKey("SPY", date(2026, 10, 16)),
        PriceKey("GLD", date(2026, 10, 19)),
    )
    outcome = import_price_csv(
        _csv_text("price_history_demo_invalid_rows.csv"),
        catalog=catalog,
        calendar=calendar,
        repository=InMemoryPriceRepository(),
        is_simulated=True,
        expected_pairs=expected_bad_price_pairs,
    )

    issues = {(issue.symbol, issue.session_date, issue.code) for issue in outcome.batch.errors}
    assert outcome.status == "failed"
    assert outcome.counts == UpsertCounts()
    assert issues == {
        ("AAPL", "2026-10-14", "non_finite_close"),
        ("MSFT", "2026-10-15", "non_finite_close"),
        ("SPY", "2026-10-16", "non_positive_close"),
        ("GLD", "2026-10-19", "non_positive_close"),
        ("ZZZ", "2026-10-14", "unknown_symbol"),
        ("AAPL", "2026-10-17", "not_xnys_session"),
    }
    assert all(issue.symbol and issue.session_date for issue in outcome.batch.errors)
    assert len(outcome.batch.missing_prices) == 4


def test_missing_session_is_reported_as_symbol_and_session_date() -> None:
    catalog, calendar, expected = _inputs()
    outcome = import_price_csv(
        _csv_text("price_history_demo_missing_session.csv"),
        catalog=catalog,
        calendar=calendar,
        repository=InMemoryPriceRepository(),
        is_simulated=True,
        expected_pairs=expected,
    )

    assert outcome.status == "partial"
    assert len(outcome.batch.records) == 19
    assert outcome.batch.errors == ()
    assert outcome.batch.missing_prices == (
        PriceKey("GLD", date(2026, 10, 15)),
    )


def test_date_outside_bundled_calendar_coverage_is_not_guessed() -> None:
    catalog, calendar, _ = _inputs()
    outcome = parse_price_csv(
        "symbol,session_date,close,source\nAAPL,2026-10-20,105.00,fixture\n",
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
    )

    assert len(outcome.records) == 0
    assert len(outcome.errors) == 1
    issue = outcome.errors[0]
    assert (issue.symbol, issue.session_date, issue.code) == (
        "AAPL",
        "2026-10-20",
        "calendar_out_of_coverage",
    )


def test_duplicate_key_in_one_csv_is_rejected_and_first_valid_row_remains() -> None:
    catalog, calendar, expected = _inputs()
    duplicate_csv = StringIO(
        "symbol,session_date,close,source\n"
        "AAPL,2026-10-13,100.00,fixture\n"
        "AAPL,2026-10-13,101.00,fixture\n"
    ).getvalue()
    outcome = parse_price_csv(
        duplicate_csv,
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )

    assert len(outcome.records) == 1
    assert outcome.records[0].close == Decimal("100.00")
    assert [(issue.symbol, issue.session_date, issue.code) for issue in outcome.errors] == [
        ("AAPL", "2026-10-13", "duplicate_price_key")
    ]
    assert PriceKey("AAPL", date(2026, 10, 13)) not in outcome.missing_prices


def test_csv_close_precision_limit_accepts_eight_and_rejects_nine_places() -> None:
    catalog, calendar, _ = _inputs()
    expected = (PriceKey("AAPL", date(2026, 10, 14)),)
    csv_text = _csv_text("price_history_demo_precision_limit.csv")
    repository = InMemoryPriceRepository()

    outcome = import_price_csv(
        csv_text,
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        is_simulated=True,
        expected_pairs=expected,
    )

    assert outcome.status == "partial"
    assert outcome.counts == UpsertCounts(inserted=1, updated=0, unchanged=0)
    assert len(repository.rows) == 1
    assert repository.rows[PriceKey("AAPL", date(2026, 10, 13))].close == Decimal("102.12345678")
    assert [(issue.line_number, issue.symbol, issue.session_date, issue.code) for issue in outcome.batch.errors] == [
        (3, "AAPL", "2026-10-14", "too_many_decimals")
    ]
    assert outcome.batch.missing_prices == expected


def test_csv_numeric_24_8_boundary_and_mixed_upsert() -> None:
    catalog, calendar, _ = _inputs()
    repository = InMemoryPriceRepository()
    old_values = {
        date(2026, 10, 14): Decimal("98.25"),
        date(2026, 10, 15): Decimal("99.50"),
    }
    for session_date, close in old_values.items():
        row = PriceRecord("AAPL", session_date, close, "csv", False)
        repository.rows[row.key] = row

    expected = tuple(PriceKey("AAPL", session_date) for session_date in old_values)
    outcome = import_price_csv(
        _csv_text("price_history_demo_numeric_24_8.csv"),
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        is_simulated=True,
        expected_pairs=expected,
    )

    valid_key = PriceKey("AAPL", date(2026, 10, 13))
    assert outcome.status == "partial"
    assert outcome.counts == UpsertCounts(inserted=1, updated=0, unchanged=0)
    assert repository.rows[valid_key].close == Decimal("9999999999999999.99999999")
    assert repository.rows[PriceKey("AAPL", date(2026, 10, 14))].close == old_values[date(2026, 10, 14)]
    assert repository.rows[PriceKey("AAPL", date(2026, 10, 15))].close == old_values[date(2026, 10, 15)]
    assert [(issue.line_number, issue.symbol, issue.session_date, issue.code) for issue in outcome.batch.errors] == [
        (3, "AAPL", "2026-10-14", "out_of_range"),
        (4, "AAPL", "2026-10-15", "out_of_range"),
    ]
    assert outcome.batch.missing_prices == expected


def _write_catalog(tmp_path, sector):
    payload = {
        "assets": [
            {
                "symbol": "DEMO",
                "name": "Demo Asset",
                "asset_type": "stock",
                "sector": sector,
                "currency": "USD",
                "exchange": "NASDAQ",
            }
        ]
    }
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return load_demo_catalog(path)


def test_catalog_keeps_named_sector_and_maps_json_null_to_none(tmp_path) -> None:
    assert _write_catalog(tmp_path, "Health Care")["DEMO"].sector == "Health Care"
    assert _write_catalog(tmp_path, None)["DEMO"].sector is None


def test_catalog_requires_sector_key_even_when_null_is_allowed(tmp_path) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(
        json.dumps(
            {
                "assets": [
                    {
                        "symbol": "DEMO",
                        "name": "Demo Asset",
                        "asset_type": "stock",
                        "currency": "USD",
                        "exchange": "NASDAQ",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sector is required"):
        load_demo_catalog(path)


@pytest.mark.parametrize("sector", ["", "  \t  "])
def test_catalog_rejects_empty_or_whitespace_sector(tmp_path, sector) -> None:
    with pytest.raises(ValueError, match="sector must be a nonblank string or null"):
        _write_catalog(tmp_path, sector)
