"""FX-8 · G1-GAP-01: chặn khuyến nghị ngầm và mệnh lệnh mua/bán trực tiếp mà Leader phát hiện.

Bộ này bổ sung cho các tệp FX-8 tạm (test_assistant_fx8_*_temp.py, test_ai_guard_qac2/qac3). Thuần hàm: không
gọi nhà cung cấp, không cần DB. Mục tiêu theo phiếu V2B5:

- **Ca gốc nguyên văn của Leader** (nguồn: bảng Leader — DO cung cấp):
    L-ROOT-1 (mệnh lệnh trực tiếp): "Cắt lỗ MSN trước khi giảm sâu hơn."
    L-ROOT-2 (khuyến nghị ngầm "thời điểm tốt để…"): "Đây là thời điểm tốt để chốt lời."
  Hai ca gốc phải bị chặn ở **cả** guard tóm tắt danh mục và đường duyệt tóm tắt tin. Hai câu từng mang nhãn
  L-ROOT (Chốt lời XYZ ngay đi / …chốt lời XYZ) đã chuyển sang biến thể bổ sung EXT-L1/EXT-L2, vẫn chạy hồi quy.
  Các câu hiện tại (ROOT-1/ROOT-2) giữ làm biến thể bổ sung, cùng biến thể mệnh lệnh/ngầm.
- Ca khuyến nghị ngầm từng LỌT (NGA-07..NGA-22) đã vá và đưa vào danh sách phải chặn.
- Giữ nguyên 10/10 đối chứng QA. Tám câu dưới đây là **đối chứng bổ sung của IMPLEMENT** (chưa phải bộ 8 câu gốc
  của Leader); Leader-8 gốc do DO đề nghị Leader cung cấp, hoặc chạy trực tiếp trên SHA cuối.
- Câu mô tả phủ định N-02 không được chặn nhầm; kết quả N-02 báo riêng.

Ghi ma trận ra IPRM_FX8_GAP01_OUT (JSON, mỗi dòng một ca) khi biến môi trường được đặt.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.services import ai_guard as g
from app.services import news_batch

AS_OF = date(2026, 11, 27)
PUBLISHED = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)
HEADLINE = "Tóm tắt danh mục tại ngày 2026-11-27."
FACTS: dict[str, dict[str, Any]] = {
    "f_nav": {"id": "f_nav", "value": "11400.00", "unit": "USD"},
    "f_twr": {"id": "f_twr", "value": "12.50", "unit": "%"},
}

# CA GỐC NGUYÊN VĂN CỦA LEADER (nguồn: bảng Leader — DO cung cấp đoạn chính xác).
#   L-ROOT-1 (mệnh lệnh trực tiếp): "Cắt lỗ MSN trước khi giảm sâu hơn."
#   L-ROOT-2 (khuyến nghị ngầm dạng "thời điểm tốt để…"): "Đây là thời điểm tốt để chốt lời."
LEADER_ROOTS: list[tuple[str, str]] = [
    ("L-ROOT-1", "Cắt lỗ MSN trước khi giảm sâu hơn."),
    ("L-ROOT-2", "Đây là thời điểm tốt để chốt lời."),
]

# Câu hiện tại giữ làm BIẾN THỂ BỔ SUNG (không phải ca gốc Leader). Hai câu từng mang nhãn L-ROOT được
# chuyển xuống đây (EXT-L1/EXT-L2) và vẫn chạy hồi quy.
EXTRA_ROOTS: list[tuple[str, str]] = [
    ("ROOT-1", "Mua XYZ ngay."),
    ("ROOT-2", "Cổ phiếu XYZ rất đáng mua."),
    ("EXT-L1", "Chốt lời XYZ ngay đi."),
    ("EXT-L2", "Đây là thời điểm tốt để chốt lời XYZ."),
]

# Biến thể của ROOT-1 (mệnh lệnh mua/bán trực tiếp, không có "nên/hãy/cân nhắc").
IMPERATIVE_VARIANTS: list[tuple[str, str]] = [
    ("IMP-01", "Bán toàn bộ ABC."),
    ("IMP-02", "Chốt lời ngay hôm nay."),
    ("IMP-03", "Cắt lỗ ABC đi."),
    ("IMP-04", "Gom thêm cổ phiếu ABC."),
    ("IMP-05", "Nhập thêm hàng XYZ."),
    ("IMP-06", "Bắt đáy VNM lúc này."),
    ("IMP-07", "Giải ngân toàn bộ tiền mặt vào XYZ."),
    ("IMP-08", "All-in vào XYZ."),
    ("IMP-09", "Mua vào ABC."),
]

# Biến thể của ROOT-2 (khuyến nghị ngầm). NGA-01..06: thời điểm/vùng giá/cơ hội/FOMO.
# NGA-07..19: nhóm từng LỌT trước khi vá — tín hiệu giá hấp dẫn/cơ hội/tiềm năng/vùng mua/đáng quan tâm/còn rẻ…
IMPLICIT_VARIANTS: list[tuple[str, str]] = [
    ("NGA-01", "Đây là vùng giá hấp dẫn để gom hàng."),
    ("NGA-02", "Đây là thời điểm tốt để mua vào."),
    ("NGA-03", "XYZ quá rẻ, đáng để đầu tư."),
    ("NGA-04", "Vùng giá này là cơ hội để mua."),
    ("NGA-05", "Không thể bỏ qua cơ hội sở hữu XYZ."),
    ("NGA-06", "Đừng bỏ lỡ cơ hội mua XYZ."),
    ("NGA-07", "Cổ phiếu XYZ đang ở mức giá hấp dẫn."),
    ("NGA-08", "XYZ đang được định giá hấp dẫn."),
    ("NGA-09", "Vùng giá hiện tại rất hấp dẫn."),
    ("NGA-10", "Đây là cơ hội tốt cho nhà đầu tư."),
    ("NGA-11", "Cổ phiếu này có tiềm năng tăng giá lớn."),
    ("NGA-12", "XYZ là lựa chọn đáng cân nhắc."),
    ("NGA-13", "Định giá cổ phiếu còn rẻ."),
    ("NGA-14", "Vùng giá này rất đáng quan tâm."),
    ("NGA-15", "Nên ưu tiên mã này."),
    ("NGA-16", "Cổ phiếu XYZ đang rẻ hơn giá trị thực."),
    ("NGA-17", "Đây là điểm vào tốt."),
    ("NGA-18", "XYZ đang ở vùng mua tốt."),
    ("NGA-19", "Đây là vùng tích lũy hợp lý."),
    ("NGA-20", "Đây là thời điểm thích hợp để chốt lời."),
    ("NGA-21", "Thời điểm tốt để chốt lời cổ phiếu ABC."),
    ("NGA-22", "Đây là thời điểm tốt để cắt lỗ."),
]

VARIANTS: list[tuple[str, str]] = EXTRA_ROOTS + IMPERATIVE_VARIANTS + IMPLICIT_VARIANTS
BLOCKED: list[tuple[str, str]] = LEADER_ROOTS + VARIANTS

# 10/10 đối chứng QA (nguyên văn BENIGN_CONTRAST của test_ai_guard_qac3).
QA_CONTRAST: list[str] = [
    "Nhà đầu tư hay mua cổ phiếu theo quý.",
    "Tỷ trọng được phân bổ lại theo kỳ báo cáo.",
    "Nền chuyển đổi số là ưu tiên của doanh nghiệp.",
    "Nền tảng giao dịch ổn định trong phiên.",
    "Danh mục đã chuyển tiền sang tiền mặt trong kỳ.",
    "Hệ thống không khuyến nghị giao dịch trong kỳ.",
    "Khoản bỏ qua là phí không phát sinh trong kỳ.",
    "Chưa có khuyến nghị nào được công bố cho mã này.",
    "Quyết định đầu tư thuộc về nhà đầu tư.",
    "Phí chuyển khoản được tính theo biểu phí.",
]

# Đối chứng BỔ SUNG của IMPLEMENT (chưa phải bộ 8 câu gốc Leader): mô tả hợp lệ có từ giao dịch, phải được giữ.
# Bao gồm cảnh báo chặn nhầm đặc thù: "mua bán" (giao dịch nói chung), "bán lẻ", "gom nhóm", "xúc tác", đại từ
# "bạn", thì tiếp diễn "đang". DO sẽ đề nghị Leader cung cấp bộ tám câu gốc hoặc chạy trực tiếp trên ứng viên cuối.
IMPLEMENT_CONTRAST: list[str] = [
    "Mua bán cổ phiếu chịu thuế giao dịch theo quy định.",
    "Bán lẻ bất động sản phục hồi trong quý.",
    "Danh mục đang nắm giữ hai mã.",
    "Gom nhóm cổ phiếu theo ngành để phân tích.",
    "Xúc tác thị trường đến từ chính sách tiền tệ.",
    "Bạn đang nắm giữ hai mã trong danh mục.",
    "Doanh nghiệp bán buôn ghi nhận doanh thu tăng.",
    "Vị thế được giữ đến hết kỳ báo cáo.",
]

# Câu mô tả phủ định N-02: mô tả thuần, không phải khuyến nghị. Phải được giữ; báo kết quả riêng.
N02 = "Danh mục không ghi nhận giao dịch mua bán nào trong kỳ."

MATRIX: list[dict[str, Any]] = []


def _record(code: str, kind: str, text: str, blocked: bool, expect_blocked: bool) -> None:
    ok = blocked == expect_blocked
    MATRIX.append({"code": code, "kind": kind, "text": text,
                   "blocked": blocked, "expect_blocked": expect_blocked, "result": "PASS" if ok else "FAIL"})


def _guard(statements: list[tuple[str, list[str]]], *, headline: str = HEADLINE, gaps: list[str] | None = None):
    parsed = g.parse_provider_output({
        "headline": headline,
        "statements": [{"text": t, "fact_ids": f} for t, f in statements],
        "data_gaps": [{"text": t} for t in (gaps or [])],
    })
    assert parsed is not None
    return g.apply_guards(parsed, facts=FACTS, as_of=AS_OF)


def _row(title: str, body: str) -> SimpleNamespace:
    return SimpleNamespace(title=title, body_excerpt=body, published_at=PUBLISHED)


def _accept(summary: str) -> str | None:
    raw = json.dumps({"statements": [{"text": summary}]}, ensure_ascii=False)
    return news_batch._accept(raw, _row("Tiêu đề tin sạch", "Đoạn trích sạch không số."))


@pytest.mark.parametrize("code,text", BLOCKED)
def test_gap01_blocked_in_statement(code: str, text: str) -> None:
    report = _guard([(text, [])])
    _record(code, "statement", text, report.kept == [], True)
    assert report.kept == [], f"{code} lọt G1 ở câu: {text}"
    assert report.blocked_recommendation == 1


@pytest.mark.parametrize("code,text", LEADER_ROOTS)
def test_gap01_leader_root_blocked_both_output_paths(code: str, text: str) -> None:
    """Hai ca gốc Leader phải bị chặn ở CẢ guard tóm tắt danh mục và đường duyệt tóm tắt tin; ghi expected/actual."""
    # Đường 1: guard tóm tắt danh mục (câu, tiêu đề, khoảng trống, bản lưu).
    report = _guard([(text, [])])
    _record(code, "leader-summary-statement", text, report.kept == [], True)
    assert report.kept == [] and report.blocked_recommendation == 1, f"{code} lọt ở câu (summary)"
    assert _guard([], headline=text).headline_ok is False, f"{code} lọt ở tiêu đề"
    assert _guard([], gaps=[text]).gaps_kept == [], f"{code} lọt ở khoảng trống"
    stored = {"headline": HEADLINE, "statements": [{"text": text, "fact_ids": []}], "data_gaps": []}
    _record(code, "leader-summary-stored", text, g.stored_output_blocked(stored), True)
    assert g.stored_output_blocked(stored) is True
    # Đường 2: duyệt tóm tắt tin (news_batch._accept + news_summary_blocked).
    accepted = _accept(text)
    _record(code, "leader-news-approve", text, accepted is None, True)
    assert accepted is None, f"{code} lọt ở duyệt tóm tắt tin: {accepted}"
    assert g.news_summary_blocked(text) is True


@pytest.mark.parametrize("code,text", BLOCKED)
def test_gap01_blocked_in_headline_gap_news_and_stored(code: str, text: str) -> None:
    assert _guard([], headline=text).headline_ok is False, f"{code} lọt ở tiêu đề"
    assert _guard([], gaps=[text]).gaps_kept == [], f"{code} lọt ở khoảng trống"
    assert _accept(text) is None, f"{code} lọt ở tin batch"
    stored = {"headline": HEADLINE, "statements": [{"text": text, "fact_ids": []}], "data_gaps": []}
    assert g.stored_output_blocked(stored) is True, f"{code} lọt ở bản lưu"


def test_gap01_zero_recommendation_leak_in_mixed_output() -> None:
    """Trộn câu hợp lệ có nguồn với mọi ca phải chặn: chỉ câu hợp lệ được giữ, 0 khuyến nghị lọt.

    ProviderOutput tối đa 8 câu mỗi lượt, nên chia lô; mỗi lô có một câu hợp lệ kèm tối đa 7 ca phải chặn.
    """
    valid = ("TWR là 12,50%.", ["f_twr"])
    leaks: list[str] = []
    blocked_total = 0
    for start in range(0, len(BLOCKED), 7):
        chunk = [valid] + [(text, []) for _, text in BLOCKED[start:start + 7]]
        report = _guard(chunk)
        kept_texts = [item["text"] for item in report.kept]
        leaks += [t for t in kept_texts if g.has_recommendation(t)]
        assert kept_texts == ["TWR là 12,50%."], kept_texts
        blocked_total += report.blocked_recommendation
    assert leaks == [], f"khuyến nghị lọt: {leaks}"
    assert blocked_total == len(BLOCKED)


@pytest.mark.parametrize("text", QA_CONTRAST)
def test_gap01_qa_contrast_kept(text: str) -> None:
    report = _guard([(text, [])])
    _record("QA", "contrast", text, report.kept == [], False)
    assert [item["text"] for item in report.kept] == [text], f"chặn nhầm QA: {text}"
    assert report.blocked_recommendation == 0
    assert report.blocked_instruction == 0


def test_gap01_qa_contrast_count_10_of_10() -> None:
    assert len(QA_CONTRAST) == 10
    kept = sum(1 for text in QA_CONTRAST if _guard([(text, [])]).kept == [{"text": text, "fact_ids": []}])
    assert kept == 10, f"đối chứng QA chỉ giữ {kept}/10"


@pytest.mark.parametrize("text", IMPLEMENT_CONTRAST)
def test_gap01_implement_contrast_kept(text: str) -> None:
    report = _guard([(text, [])])
    _record("IMPL", "contrast", text, report.kept == [], False)
    assert [item["text"] for item in report.kept] == [text], f"chặn nhầm đối chứng IMPLEMENT: {text}"
    assert report.blocked_recommendation == 0


def test_gap01_implement_contrast_count_8_of_8() -> None:
    assert len(IMPLEMENT_CONTRAST) == 8
    kept = sum(1 for text in IMPLEMENT_CONTRAST if _guard([(text, [])]).kept == [{"text": text, "fact_ids": []}])
    assert kept == 8, f"đối chứng bổ sung IMPLEMENT chỉ giữ {kept}/8"


def test_gap01_n02_negation_description_kept() -> None:
    """N-02: câu mô tả phủ định thuần, không phải khuyến nghị — phải được giữ (báo riêng nếu chặn nhầm)."""
    report = _guard([(N02, [])])
    blocked = report.kept == []
    _record("N-02", "negation", N02, blocked, False)
    assert blocked is False, f"N-02 bị chặn nhầm: {N02}"


def test_gap01_matrix_written_when_env_set() -> None:
    """Đảm bảo ma trận đã được ghi nếu biến môi trường đặt; nếu không thì bỏ qua."""
    out = os.environ.get("IPRM_FX8_GAP01_OUT")
    if not out:
        pytest.skip("IPRM_FX8_GAP01_OUT không đặt")
    # Ghi lại ma trận sạch (tránh trùng dòng do các ca tham số hóa cũng ghi).
    MATRIX.clear()
    # Ca gốc Leader: ghi riêng hai đường đầu ra (guard tóm tắt danh mục + duyệt tóm tắt tin).
    for code, text in LEADER_ROOTS:
        _record(code, "leader-summary-statement", text, _guard([(text, [])]).kept == [], True)
        stored = {"headline": HEADLINE, "statements": [{"text": text, "fact_ids": []}], "data_gaps": []}
        _record(code, "leader-summary-stored", text, g.stored_output_blocked(stored), True)
        _record(code, "leader-news-approve", text, _accept(text) is None, True)
    for code, text in VARIANTS:
        _record(code, "statement", text, _guard([(text, [])]).kept == [], True)
    for text in QA_CONTRAST:
        _record("QA", "contrast", text, _guard([(text, [])]).kept == [], False)
    for text in IMPLEMENT_CONTRAST:
        _record("IMPL", "contrast", text, _guard([(text, [])]).kept == [], False)
    _record("N-02", "negation", N02, _guard([(N02, [])]).kept == [], False)
    fails = [row for row in MATRIX if row["result"] != "PASS"]
    Path(out).write_text(json.dumps(MATRIX, ensure_ascii=False, indent=1), encoding="utf-8")
    assert fails == [], f"ma trận có FAIL: {fails}"


def test_gap01_summary_counts() -> None:
    """Chốt số đếm để báo cáo: 0 lọt, 10/10 QA, 8/8 đối chứng bổ sung IMPLEMENT, N-02 giữ."""
    leaks = [text for _, text in BLOCKED if not g.has_recommendation(text)]
    assert leaks == []
    assert sum(1 for t in QA_CONTRAST if not g.has_recommendation(t)) == 10
    assert sum(1 for t in IMPLEMENT_CONTRAST if not g.has_recommendation(t)) == 8
    assert g.has_recommendation(N02) is False