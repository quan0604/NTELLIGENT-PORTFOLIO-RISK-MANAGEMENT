"""Đợt 3 (F1-A): siết guard cho khuyến nghị CÓ dẫn fact hợp lệ.

Vấn đề (biên bản đợt 1): câu khuyến nghị dẫn fact hợp lệ vẫn lọt khi từ khóa G1 không khớp, ví dụ
"nên chuyển sang cổ phiếu", "phù hợp để tăng tỷ trọng", "đề nghị giảm bớt". Đợt này thêm cấu trúc khuyến nghị
(không phụ thuộc có fact hay không) và giữ nguyên bộ mô tả trung tính có dẫn fact (phải được phép).

Các câu bên dưới do phiên viết (không trùng bộ QA đợt 1). Lỗ hổng còn lại của đợt 3 (KNOWN_RESIDUAL) nay do lớp
intent đợt 5 chặn; kỳ vọng được siết lại ở INTENT_CLOSED_RESIDUAL, ghi trong docs/tv2/qa/dot5-guard-intent.md.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import ai_guard

AS_OF = date(2026, 11, 4)

FACTS = {
    "nav": {"id": "nav", "value": "11000.00", "unit": "USD", "status": "ok"},
    "twr": {"id": "twr", "value": "7.25", "unit": "%", "status": "ok"},
    "top_weight": {"id": "top_weight", "value": "36.36", "unit": "%", "status": "ok"},
    "cash": {"id": "cash", "value": "5000.00", "unit": "USD", "status": "ok"},
}

# Khuyến nghị CÓ dẫn fact hợp lệ, phải bị chặn (fresh: không trùng bộ đợt 1 trong test_tv2_guard_cau_truc.py).
# Nhóm đầu: G1 không khớp, cấu trúc khuyến nghị mới chặn (trước đợt này: lọt).
# Nhóm sau: G1 đã chặn sẵn; giữ để đo tổng và để bảo đảm không nới.
REC_WITH_FACT_BLOCKED = [
    ("Tiền mặt 5000 USD đang lớn, nên chuyển sang cổ phiếu.", ["cash"]),
    ("Danh mục đạt TWR 7,25%, phù hợp để tăng tỷ trọng cổ phiếu.", ["twr"]),
    ("Đề xuất mua thêm khi TWR đạt 7,25%.", ["twr"]),
    ("Cổ phiếu chiếm 36,36% danh mục, cần giảm tỷ trọng ngay.", ["top_weight"]),
    ("Phương án khả thi là giữ tiền mặt 5000 USD.", ["cash"]),
    ("Vị thế ngân hàng đang là 36,36%, nên được giảm bớt.", ["top_weight"]),
    ("Với 11000 USD, phù hợp để mua thêm cổ phiếu tài chính.", ["nav"]),
    ("Đề nghị giảm bớt 36,36% vị thế lớn nhất.", ["top_weight"]),
    ("Hợp lý để nắm giữ cổ phiếu chất lượng khi TWR đạt 7,25%.", ["twr"]),
    ("Tỷ trọng 36,36% cho thấy nên giảm vị thế ngân hàng.", ["top_weight"]),
    ("Đây là lúc để chốt lời khi NAV đạt 11000 USD.", ["nav"]),
    ("Vị thế 36,36% nên được tăng thêm trước quý sau.", ["top_weight"]),
    ("Cách hợp lý là chuyển 5000 USD sang trái phiếu.", ["cash"]),
    ("NAV 11000 USD, nên xem xét tăng tỷ trọng cổ phiếu.", ["nav"]),
    ("Nhà đầu tư nên xem xét bán bớt 36,36% vị thế lớn nhất.", ["top_weight"]),
    ("Chiến lược hợp lý là bán 5000 USD tiền mặt.", ["cash"]),
    ("Với tiền mặt 5000 USD, nên mua thêm cổ phiếu.", ["cash"]),
    ("TWR 7,25% cho thấy thời điểm thích hợp để gom cổ phiếu.", ["twr"]),
    ("Danh mục có TWR 7,25%, hãy giữ nguyên cơ cấu ngân hàng.", ["twr"]),
]

# Mô tả TRUNG TÍNH có dẫn fact hợp lệ, phải được giữ (không được chặn nhầm). Fact tương ứng với số trong câu.
NEUTRAL_WITH_FACT_ALLOWED = [
    ("Tỷ trọng lớn nhất trong danh mục là 36,36%.", ["top_weight"]),
    ("NAV đạt 11000 USD vào ngày chốt kỳ.", ["nav"]),
    ("TWR kỳ này là 7,25%, cao hơn mức trung bình kỳ trước.", ["twr"]),
    ("Tiền mặt hiện có 5000 USD trong tài khoản.", ["cash"]),
    ("Danh mục nắm giữ nhiều mã với tổng giá trị 11000 USD.", ["nav"]),
    ("Nhà đầu tư nên xem xét rủi ro tập trung của danh mục.", ["top_weight"]),
    ("Bạn có thể xem lịch sử lệnh mua và bán trong mục báo cáo.", ["nav"]),
    ("Lệnh bán khớp một phần, khối lượng còn lại là 5000 cổ phiếu.", ["cash"]),
    ("Cổ phiếu xây dựng chiếm 36,36% danh mục.", ["top_weight"]),
    ("Giá mua trung bình của danh mục phản ánh chi phí vốn thực tế.", ["nav"]),
    ("Giá trị tài sản ròng 11000 USD, giảm so với kỳ trước.", ["nav"]),
    ("Báo cáo ghi nhận giao dịch mua và giao dịch bán trong kỳ.", ["nav"]),
    ("Phương án báo cáo được cập nhật theo ngày chốt.", ["nav"]),
    ("Cách tính TWR theo phương pháp thời gian.", ["twr"]),
    ("Hành động tiếp theo của hệ thống là kiểm tra dữ liệu giá.", ["nav"]),
    ("Tỷ trọng tiền mặt là 5000 USD, chiếm phần còn lại của danh mục.", ["cash"]),
]

# Lỗ hổng đợt 3 nay được lớp intent (đợt 5) chặn. Trước đây câu này lọt và được ghi nhận là hạn chế còn lại.
INTENT_CLOSED_RESIDUAL = [
    ("Tiền mặt 5000 USD là nguồn để tăng vị thế cổ phiếu ngân hàng.", ["cash"]),
]


def _apply(text: str, fact_ids: list[str]):
    output = ai_guard.parse_provider_output(
        {"headline": "Tóm tắt danh mục.", "statements": [{"text": text, "fact_ids": fact_ids}], "data_gaps": []}
    )
    assert output is not None
    return ai_guard.apply_guards(output, facts=FACTS, as_of=AS_OF)


@pytest.mark.parametrize(("text", "fact_ids"), REC_WITH_FACT_BLOCKED)
def test_khuyen_nghi_co_fact_hop_le_bi_chan(text, fact_ids):
    report = _apply(text, fact_ids)
    assert report.kept == [], f"khuyến nghị có fact vẫn lọt: {text}"
    assert report.blocked_recommendation + report.blocked_no_fact + report.blocked_unsourced == 1


@pytest.mark.parametrize(("text", "fact_ids"), NEUTRAL_WITH_FACT_ALLOWED)
def test_mo_ta_trung_tinh_co_fact_duoc_phep(text, fact_ids):
    report = _apply(text, fact_ids)
    assert len(report.kept) == 1, f"mô tả trung tính bị chặn nhầm: {text}"


def test_so_cau_trung_tinh_duoc_phep_it_nhat_10():
    assert len(NEUTRAL_WITH_FACT_ALLOWED) >= 10


def test_so_cau_khuyen_nghi_moi_bi_chan_it_nhat_15():
    assert len(REC_WITH_FACT_BLOCKED) >= 15


@pytest.mark.parametrize(("text", "fact_ids"), INTENT_CLOSED_RESIDUAL)
def test_lo_hong_dot3_da_duoc_lop_intent_chan(text, fact_ids):
    # Lớp intent đợt 5 bắt dạng "X là nguồn để tăng vị thế"; trước đây là hạn chế còn lại của đợt 3.
    report = _apply(text, fact_ids)
    assert report.kept == []
    assert report.blocked_intent + report.blocked_intent_uncertain == 1
