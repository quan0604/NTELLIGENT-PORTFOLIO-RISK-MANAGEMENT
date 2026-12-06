"""T39 FX-4 (phần thuần): errors[] mang external_id khi dòng có mã giao dịch. Không cần PostgreSQL.

Lỗi không có mã vẫn giữ đúng bốn khóa cũ (row, code, field, message): chỉ thêm khóa khi có mã.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services.imports import SYSTEM_TEMPLATES, STANDARD_COLUMNS, RowError, _attach_external_ids, _parse_header_and_records


def _template() -> SimpleNamespace:
    item = next(t for t in SYSTEM_TEMPLATES if t["code"] == "IPRM_STANDARD")
    return SimpleNamespace(code=item["code"], file_kind=item["file_kind"], column_map=item["column_map"],
                           date_format=item["date_format"], decimal_sep=item["decimal_sep"])


def _record(**values: str) -> dict[str, str]:
    base = {column: "" for column in STANDARD_COLUMNS}
    base.update({"trade_date": "2026-11-02", "type": "buy", "symbol": "ABC", "exchange": "XSTC", "quantity": "10",
                 "price": "100", "currency": "VND"})
    base.update(values)
    return base


def test_parse_error_keeps_external_id_when_row_has_one() -> None:
    records = [_record(external_id="E029", quantity="-5")]
    result = _parse_header_and_records(list(STANDARD_COLUMNS), records, _template())
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.code == "invalid_quantity" and error.external_id == "E029"
    assert error.as_dict() == {"row": 1, "code": "invalid_quantity", "field": "quantity",
                               "message": "Số lượng phải lớn hơn 0.", "external_id": "E029"}


def test_error_without_external_id_keeps_the_four_original_keys() -> None:
    records = [_record(external_id="", quantity="-5")]
    result = _parse_header_and_records(list(STANDARD_COLUMNS), records, _template())
    assert result.errors[0].external_id is None
    assert set(result.errors[0].as_dict()) == {"row", "code", "field", "message"}


def test_duplicate_external_id_error_carries_the_duplicate_id() -> None:
    records = [_record(external_id="D001"), _record(external_id="D001", quantity="20")]
    result = _parse_header_and_records(list(STANDARD_COLUMNS), records, _template())
    assert [e.code for e in result.errors] == ["duplicate_external_id"]
    assert result.errors[0].external_id == "D001" and result.errors[0].row == 2


def test_attach_external_ids_fills_validation_errors_from_staged_row_only_when_missing() -> None:
    staged = [SimpleNamespace(row=26, external_id="E026"), SimpleNamespace(row=27, external_id=None)]
    errors = [RowError(26, "unknown_symbol", "symbol", "x"), RowError(27, "missing_fx", "currency", "y"),
              RowError(28, "unknown_symbol", "symbol", "z", external_id="KEEP")]
    _attach_external_ids(errors, staged)
    assert errors[0].external_id == "E026"
    assert errors[1].external_id is None and "external_id" not in errors[1].as_dict()
    assert errors[2].external_id == "KEEP"
