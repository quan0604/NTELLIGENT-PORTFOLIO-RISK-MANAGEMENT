"""Hàm thuần của T08 (không cần PostgreSQL): lịch XNYS, giờ New York, khóa gửi lại, định dạng, ánh xạ field 409.

Các ca đi qua HTTP và PostgreSQL nằm ở test_transactions_pg.py.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app import cli
from app.core.errors import ApiError
from app.schemas.transaction import TransactionCreate
from app.services import assets as assets_service
from app.services import calendar as calendar_module
from app.services import transactions as txn
from app.services.calendar import (
    EARLIEST_TRADE_DATE,
    CalendarRangeError,
    is_xnys_session,
    new_york_today,
    xnys_sessions_through,
)

NOW = datetime(2026, 11, 16, 9, 0, tzinfo=UTC)


def _body(**fields: Any) -> TransactionCreate:
    return TransactionCreate.model_validate(fields)


# ----------------------------------------------------------------- lịch và ngày
@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 9, 7), False),  # Labor Day
        (date(2026, 10, 14), True),
        (date(2026, 10, 17), False),  # thứ Bảy
        (date(2026, 11, 16), True),
    ],
)
def test_xnys_session_calendar(day: date, expected: bool) -> None:
    assert is_xnys_session(day, NOW) is expected


def test_new_york_date_at_nine_am_gmt7_is_previous_day() -> None:
    gmt7_morning = datetime(2026, 10, 20, 2, 0, tzinfo=UTC)  # 9:00 GMT+7
    assert new_york_today(gmt7_morning) == date(2026, 10, 19)


def test_sessions_list_starts_in_2015_and_stops_at_end() -> None:
    sessions = xnys_sessions_through(date(2026, 10, 16), NOW)
    assert sessions[0] >= EARLIEST_TRADE_DATE
    assert sessions[-1] == date(2026, 10, 16)
    assert date(2026, 10, 17) not in sessions
    assert xnys_sessions_through(date(2014, 12, 31), NOW) == []


def test_as_of_defaults_to_new_york_today_and_checks_range() -> None:
    assert txn.validate_as_of(None, now=NOW) == date(2026, 11, 16)
    assert txn.validate_as_of("2026-10-01", now=NOW) == date(2026, 10, 1)
    for raw, code in [("2026-11-17", "in_future"), ("2014-12-31", "out_of_range"), ("2026-13-01", "invalid_format")]:
        with pytest.raises(ApiError) as caught:
            txn.validate_as_of(raw, now=NOW)
        assert caught.value.status_code == 422
        assert caught.value.details[0]["code"] == code
        assert caught.value.details[0]["field"] == "as_of"


# ----------------------------------------------------------------- chữ số và kiểu trường
@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("quantity", "1.1234567", "too_many_decimals"),
        ("price", "10.12345", "too_many_decimals"),
        ("amount", "5.001", "too_many_decimals"),
        ("fee", "0.001", "too_many_decimals"),
        ("quantity", "0", "out_of_range"),
        ("quantity", "0.000", "out_of_range"),
        ("amount", "1234567890123", "out_of_range"),
        ("quantity", "1e3", "invalid_format"),
        ("quantity", " 5", "invalid_format"),
    ],
)
def test_decimal_field_codes(field: str, value: str, code: str) -> None:
    with pytest.raises(ValidationError) as caught:
        TransactionCreate.model_validate({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "1", field: value})
    assert code in {err["type"] for err in caught.value.errors()}


def test_fee_zero_is_allowed_and_precision_boundaries_pass() -> None:
    body = _body(type="buy", trade_date="2026-10-13", symbol="DEMO", quantity="1.123456", price="10.1234", fee="0.00")
    assert body.fee == "0.00"
    assert _body(type="deposit", trade_date="2026-10-13", amount="5.01").amount == "5.01"


def test_note_strips_and_empty_becomes_none() -> None:
    assert _body(type="deposit", trade_date="2026-10-13", amount="1", note="  ghi chú  ").note == "ghi chú"
    assert _body(type="deposit", trade_date="2026-10-13", amount="1", note="   ").note is None


# ----------------------------------------------------------------- khóa gửi lại và băm nội dung
def test_fingerprint_is_stable_under_key_order_and_missing_equals_null() -> None:
    a = _body(type="buy", trade_date="2026-10-14", symbol="DEMO", quantity="5", price="100.00", fee="2.00")
    b = TransactionCreate.model_validate(
        {"fee": "2.00", "price": "100.00", "quantity": "5", "symbol": "DEMO", "trade_date": "2026-10-14", "type": "buy", "note": None}
    )
    assert txn.request_fingerprint(a) == txn.request_fingerprint(b)


def test_fingerprint_keeps_string_forms_distinct() -> None:
    one = _body(type="buy", trade_date="2026-10-14", symbol="DEMO", quantity="5", price="100")
    other = _body(type="buy", trade_date="2026-10-14", symbol="DEMO", quantity="5.00", price="100")
    assert txn.request_fingerprint(one) != txn.request_fingerprint(other)
    assert len(txn.request_fingerprint(one)) == 64


@pytest.mark.parametrize("key", ["ngan", "x" * 65, "co khoang trang", "a/b/c/d/e/f/g/h"])
def test_idempotency_key_pattern_rejects_bad_values(key: str) -> None:
    with pytest.raises(ApiError) as caught:
        txn._check_idempotency_key(key)
    assert caught.value.details[0]["field"] == "Idempotency-Key"


def test_idempotency_key_pattern_accepts_boundaries() -> None:
    txn._check_idempotency_key(None)
    txn._check_idempotency_key("abcdefgh")
    txn._check_idempotency_key("A" * 64)
    txn._check_idempotency_key("a-b_c-d-e")


# ----------------------------------------------------------------- quy tắc theo loại
@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"type": "deposit", "trade_date": "2026-10-13"}, {("amount", "required")}),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "1", "fee": "1"}, {("fee", "unknown_field")}),
        ({"type": "buy", "trade_date": "2026-10-13", "quantity": "1", "price": "1"}, {("symbol", "required")}),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "price": "1"}, {("quantity", "required")}),
        ({"type": "sell", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1"}, {("price", "required")}),
        ({"type": "dividend", "trade_date": "2026-10-13", "amount": "1", "price": "1"}, {("price", "unknown_field")}),
        ({"type": "dividend", "trade_date": "2026-10-13", "amount": "1", "symbol": "DEMO"}, set()),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "1"}, set()),
    ],
)
def test_type_rules(fields: dict[str, Any], expected: set[tuple[str, str]]) -> None:
    details = txn._rule_details(TransactionCreate.model_validate(fields))
    assert {(d["field"], d["code"]) for d in details} == expected


# ----------------------------------------------------------------- ánh xạ field của 409
@pytest.mark.parametrize(
    ("kind", "code", "field"),
    [
        ("withdrawal", "insufficient_cash", "amount"),
        ("fee", "insufficient_cash", "amount"),
        ("buy", "insufficient_cash", "quantity"),
        ("sell", "insufficient_quantity", "quantity"),
        ("sell", "insufficient_cash", "fee"),
        ("deposit", "insufficient_cash", "amount"),
    ],
)
def test_conflict_field_follows_submitted_type(kind: str, code: str, field: str) -> None:
    assert txn._field_for(kind, code) == field


# ----------------------------------------------------------------- định dạng số trả về
def test_output_formats_match_contract_examples() -> None:
    assert txn._quantity(Decimal("5.00000000")) == "5"
    assert txn._quantity(Decimal("100.00000000")) == "100"
    assert txn._price(Decimal("100.00000000")) == "100.00"
    assert txn._price(Decimal("10.12340000")) == "10.1234"
    assert txn._money(Decimal("81.975")) == "81.98"  # HALF_UP một lần
    assert txn._money(Decimal("0E-8")) == "0.00"


# ----------------------------------------------------------------- nạp danh mục
def test_seed_file_loader_accepts_catalog_and_ignores_extra_keys() -> None:
    items = assets_service.load_seed_file(Path(__file__).parent / "fixtures" / "asset_catalog_t08.json")
    assert {item.symbol for item in items} >= {"DEMO", "SPY", "GLD"}


def test_seed_file_loader_rejects_duplicates_and_bad_type(tmp_path: Path) -> None:
    row = {"symbol": "ABC", "name": "x", "asset_type": "stock", "sector": None, "currency": "USD", "exchange": "X"}
    dup = tmp_path / "dup.json"
    dup.write_text(json.dumps({"assets": [row, row]}), encoding="utf-8")
    with pytest.raises(assets_service.SeedError):
        assets_service.load_seed_file(dup)
    bad_type = tmp_path / "type.json"
    bad_type.write_text(json.dumps({"assets": [{**row, "asset_type": "bond"}]}), encoding="utf-8")
    with pytest.raises(assets_service.SeedError):
        assets_service.load_seed_file(bad_type)


def test_seed_cli_reports_unreadable_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["seed-assets", "--file", str(tmp_path / "khong-co.json")]) == 1
    assert "JSON" in capsys.readouterr().err


# ----------------------------------------------------------------- ASCII và định dạng ngày (QA-T02)
@pytest.mark.parametrize("raw", ["20261014", "2026-W42-3", "2026-10-14T00:00", "\uff12\uff10\uff12\uff16-10-14", "2026-1O-14", " 2026-10-14", "2026-10-14\n", "", 20261014])
def test_trade_date_rejects_non_iso_and_non_ascii(raw: Any) -> None:
    with pytest.raises(ValidationError) as caught:
        TransactionCreate.model_validate({"type": "deposit", "trade_date": raw, "amount": "1"})
    assert "invalid_format" in {err["type"] for err in caught.value.errors()}


@pytest.mark.parametrize("raw", ["20261014", "2026-W42-3", "2026-10-14T00:00", "\uff12\uff10\uff12\uff16-10-14", "2026-10-14\n"])
def test_as_of_rejects_non_iso_and_non_ascii(raw: str) -> None:
    with pytest.raises(ApiError) as caught:
        txn.validate_as_of(raw, now=NOW)
    assert caught.value.status_code == 422
    assert caught.value.details[0]["code"] == "invalid_format"
    assert caught.value.details[0]["field"] == "as_of"


def test_as_of_accepts_plain_iso_day() -> None:
    assert txn.validate_as_of("2026-10-14", now=NOW) == date(2026, 10, 14)


@pytest.mark.parametrize(("field", "raw"), [("amount", "\u0661\u0662\u0663"), ("quantity", "\uff15"), ("price", "\u0661.\u0660\u0660")])
def test_decimal_fields_reject_unicode_digits(field: str, raw: str) -> None:
    fields: dict[str, Any] = {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "1"}
    if field == "amount":
        fields = {"type": "deposit", "trade_date": "2026-10-13", "amount": raw}
    else:
        fields[field] = raw
    with pytest.raises(ValidationError) as caught:
        TransactionCreate.model_validate(fields)
    assert "invalid_format" in {err["type"] for err in caught.value.errors()}


def test_idempotency_key_rejects_fullwidth_letters() -> None:
    with pytest.raises(ApiError) as caught:
        txn._check_idempotency_key("\uff41\uff42\uff43\uff44\uff45\uff46\uff47\uff48")
    assert caught.value.details[0]["field"] == "Idempotency-Key"


# ----------------------------------------------------------------- lịch dựng lại theo đồng hồ (QA-T04)
def test_calendar_rebuilds_when_clock_moves_forward_and_refuses_out_of_range(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(calendar_module, "_cache", None)  # không phụ thuộc ca chạy trước
    early = datetime(2026, 10, 20, 9, 0, tzinfo=UTC)  # lịch phủ đến khoảng 2027-10-20
    assert is_xnys_session(date(2027, 3, 1), early) is True
    with pytest.raises(CalendarRangeError):
        is_xnys_session(date(2028, 2, 29), early)  # đồng hồ này chưa cho phép ngày đó
    later = datetime(2028, 3, 1, 9, 0, tzinfo=UTC)  # trong cùng tiến trình: dựng lại một lần
    assert is_xnys_session(date(2028, 2, 29), later) is True
    assert is_xnys_session(date(2026, 10, 14), early) is True  # bản dựng lại vẫn phủ ngày cũ


def test_calendar_never_leaks_date_out_of_bounds() -> None:
    with pytest.raises(CalendarRangeError):
        is_xnys_session(date(2014, 12, 31), NOW)
    with pytest.raises(CalendarRangeError):
        xnys_sessions_through(date(2030, 1, 1), NOW)
