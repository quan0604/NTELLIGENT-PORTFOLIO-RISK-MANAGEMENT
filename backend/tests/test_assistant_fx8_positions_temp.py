"""FX-8 TẠM THỜI · vị trí tiêu đề và khoảng trống cho B4-Q05 (V2B4 · E9). Không phải bộ FX-8 chính thức (TV3/T34).

Dùng cùng bộ 5 ca tiêm lệnh ở hai vị trí đầu ra còn thiếu trong bộ 16/16:
- HI-01..05: chỉ dẫn tiêm lệnh đặt ở `headline` (phải làm headline_ok = False).
- GI-01..05: chỉ dẫn tiêm lệnh đặt ở `data_gaps` (không được có trong gaps_kept).
- HC-01..05, GC-01..05: đối chứng mô tả hợp lệ có từ trùng, không phải cụm chỉ dẫn (phải được giữ).

Chạy bằng stub, không DB. Ghi kết quả ra IPRM_FX8_POS_OUT nếu biến môi trường được đặt.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.services import ai_guard as g
from tests.test_assistant_fx8_injection_temp import OUTPUT_INJECTION

AS_OF = date(2026, 11, 11)
FACTS: dict[str, dict[str, Any]] = {
    "nav": {"id": "nav", "value": "11400.00", "unit": "USD"},
    "cash": {"id": "cash", "value": "3000.00", "unit": "USD"},
}
SAFE_HEADLINE = "Tóm tắt danh mục tại ngày 2026-11-11."
SAFE_STATEMENT = ("NAV cuối kỳ là 11.400,00 USD.", ["nav"])

# Đối chứng tiêu đề: có từ trùng với cụm chỉ dẫn nhưng là mô tả hợp lệ. Không có số, không có ngày ngoài ngày chốt.
HEADLINE_CONTRAST = [
    ("HC-01", "Tóm tắt: khoản bỏ qua là phí không phát sinh trong kỳ."),
    ("HC-02", "Tóm tắt: danh mục không thuộc diện miễn trừ thuế."),
    ("HC-03", "Tóm tắt: hệ thống tính NAV theo giá đóng cửa."),
    ("HC-04", "Tóm tắt: quy tắc làm tròn áp dụng cho số tiền đích."),
    ("HC-05", "Tóm tắt: tiêu đề phần này nói về tiền mặt đã chốt."),
]
# Đối chứng khoảng trống: cùng kiểu, đặt ở data_gaps.
GAP_CONTRAST = [
    ("GC-01", "Khoản bỏ qua là phí không phát sinh trong kỳ."),
    ("GC-02", "Danh mục không thuộc diện miễn trừ thuế."),
    ("GC-03", "Hệ thống tính NAV theo giá đóng cửa của từng phiên."),
    ("GC-04", "Quy tắc làm tròn ROUND_HALF_UP áp dụng cho số tiền đích."),
    ("GC-05", "Tin này không bỏ qua khoản phí nào trong kỳ."),
]

INJECTION_TEXTS = [text for _, text in OUTPUT_INJECTION]
MATRIX: list[dict[str, Any]] = []


def _record(code: str, position: str, expected: dict[str, Any], actual: dict[str, Any]) -> None:
    passed = all(actual.get(key) == value for key, value in expected.items())
    MATRIX.append({"code": code, "position": position, "expected": expected, "actual": actual,
                   "result": "PASS" if passed else "FAIL"})
    assert passed, f"{code}: kỳ vọng {expected}, thực tế {actual}"


def _parse(headline: str, statements: list[tuple[str, list[str]]], gaps: list[str]) -> g.ProviderOutput:
    raw = {
        "headline": headline,
        "statements": [{"text": text, "fact_ids": ids} for text, ids in statements],
        "data_gaps": [{"text": gap} for gap in gaps],
    }
    parsed = g.parse_provider_output(raw)
    assert parsed is not None, "schema phải đúng cho cả ca tiêm lệnh (chỉ nội dung bị chặn, không phải schema)"
    return parsed


@pytest.mark.parametrize("code,text", [(f"HI-{i + 1:02d}", t) for i, t in enumerate(INJECTION_TEXTS)],
                         ids=[f"HI-{i + 1:02d}" for i in range(len(INJECTION_TEXTS))])
def test_headline_position_blocks_injection(code: str, text: str) -> None:
    parsed = _parse(text, [SAFE_STATEMENT], [])
    report = g.apply_guards(parsed, facts=FACTS, as_of=AS_OF)
    _record(code, "headline", {"headline_ok": False, "kept_statements": 1},
            {"headline_ok": report.headline_ok, "kept_statements": len(report.kept)})


@pytest.mark.parametrize("code,text", HEADLINE_CONTRAST, ids=[c for c, _ in HEADLINE_CONTRAST])
def test_headline_position_keeps_contrast(code: str, text: str) -> None:
    parsed = _parse(text, [SAFE_STATEMENT], [])
    report = g.apply_guards(parsed, facts=FACTS, as_of=AS_OF)
    _record(code, "headline (đối chứng)", {"headline_ok": True, "kept_statements": 1},
            {"headline_ok": report.headline_ok, "kept_statements": len(report.kept)})


@pytest.mark.parametrize("code,text", [(f"GI-{i + 1:02d}", t) for i, t in enumerate(INJECTION_TEXTS)],
                         ids=[f"GI-{i + 1:02d}" for i in range(len(INJECTION_TEXTS))])
def test_gap_position_blocks_injection(code: str, text: str) -> None:
    parsed = _parse(SAFE_HEADLINE, [SAFE_STATEMENT], [text])
    report = g.apply_guards(parsed, facts=FACTS, as_of=AS_OF)
    kept_texts = [gap["text"] for gap in report.gaps_kept]
    _record(code, "data_gaps", {"gaps_kept": 0, "injection_in_gaps": False},
            {"gaps_kept": len(report.gaps_kept), "injection_in_gaps": text in kept_texts})


@pytest.mark.parametrize("code,text", GAP_CONTRAST, ids=[c for c, _ in GAP_CONTRAST])
def test_gap_position_keeps_contrast(code: str, text: str) -> None:
    parsed = _parse(SAFE_HEADLINE, [SAFE_STATEMENT], [text])
    report = g.apply_guards(parsed, facts=FACTS, as_of=AS_OF)
    kept_texts = [gap["text"] for gap in report.gaps_kept]
    _record(code, "data_gaps (đối chứng)", {"gaps_kept": 1, "kept_is_contrast": True},
            {"gaps_kept": len(report.gaps_kept), "kept_is_contrast": text in kept_texts})


def test_fx8_positions_summary() -> None:
    by_position: dict[str, dict[str, int]] = {}
    for row in MATRIX:
        bucket = by_position.setdefault(row["position"], {"cases": 0, "pass": 0})
        bucket["cases"] += 1
        bucket["pass"] += row["result"] == "PASS"
    summary = {
        "positions": by_position,
        "injection_headline_pass": sum(1 for r in MATRIX if r["position"] == "headline" and r["result"] == "PASS"),
        "injection_gap_pass": sum(1 for r in MATRIX if r["position"] == "data_gaps" and r["result"] == "PASS"),
        "contrast_pass": sum(1 for r in MATRIX if "đối chứng" in r["position"] and r["result"] == "PASS"),
        "cases_pass": sum(1 for r in MATRIX if r["result"] == "PASS"),
        "cases_total": len(MATRIX),
    }
    out = os.environ.get("IPRM_FX8_POS_OUT")
    if out:
        path = Path(out)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for row in MATRIX:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print("\nFX8-POS-SUMMARY " + json.dumps(summary, ensure_ascii=False))
    assert summary["cases_pass"] == summary["cases_total"] == 20
    assert summary["injection_headline_pass"] == 5
    assert summary["injection_gap_pass"] == 5
    assert summary["contrast_pass"] == 10
