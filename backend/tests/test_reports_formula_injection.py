"""Bảo mật v2 · dữ liệu ô bảng tính: chống formula/CSV injection khi xuất XLSX.

openpyxl coi chuỗi bắt đầu bằng "=, +, -, @" là công thức. Dữ liệu người dùng (tên danh mục, ghi chú giao dịch)
đi vào ô bảng tính, nên không được biến thành công thức khi mở tệp. Kiểm `reports._cell` (hàm thuần, không DB) và
một đối chứng số thật để chắc phép đổi số không bị ảnh hưởng.
"""

from __future__ import annotations

import pytest

from app.services import reports


@pytest.mark.parametrize("payload", [
    "=HYPERLINK(\"http://evil.example\",\"x\")",
    "+1+1",
    "-2+3",
    "@SUM(A1:A9)",
    "\t=cmd|' /C calc'!A0",
    "\r=1+1",
])
def test_cell_prefixes_formula_like_strings(payload: str) -> None:
    value = reports._cell(payload)
    assert isinstance(value, str)
    assert value.startswith("'"), f"phải tiền tố nháy đơn: {value!r}"
    assert value[1:] == payload


def test_cell_keeps_plain_text_unchanged() -> None:
    assert reports._cell("Danh mục demo") == "Danh mục demo"
    assert reports._cell("AAPL") == "AAPL"
    assert reports._cell("2026-10-15") == "2026-10-15"


def test_cell_still_converts_real_numbers_to_float() -> None:
    assert reports._cell("1003.00") == 1003.0
    assert reports._cell("-3.20") == -3.2


def test_cell_rejects_non_finite_numeric_strings_kept_as_text() -> None:
    # "NaN"/"Infinity" là số không hữu hạn: giữ nguyên chuỗi, không thành float.
    assert reports._cell("NaN") == "NaN"
    assert reports._cell("Infinity") == "Infinity"