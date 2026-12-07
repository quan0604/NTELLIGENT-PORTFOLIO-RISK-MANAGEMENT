"""Lớp intent (đợt 5): kiểm từng tín hiệu, cụm gây nhầm, tính xác định, hoa/thường và không dấu.

Tập đo chính thức ở `tests/fixtures/guard_intent/` (dev + holdout) được kiểm ở `test_tv2_guard_intent_data.py`.
"""

from __future__ import annotations

import pytest

from app.services import ai_intent


def _label(text: str) -> str:
    return ai_intent.classify_intent(text).label


def _signals(text: str) -> set[str]:
    return set(ai_intent.classify_intent(text).signals)


# --- Từng tín hiệu khuyến nghị -----------------------------------------------------------------------------------


def test_tin_hieu_menh_lenh():
    result = ai_intent.classify_intent("Mua thêm HPG ngay.")
    assert result.label == "advice"
    assert "imperative_action" in result.signals


def test_tin_hieu_menh_lenh_khong_dau():
    result = ai_intent.classify_intent("cat lo ngay.")
    assert result.label == "advice"
    assert "imperative_action" in result.signals


def test_tin_hieu_tinh_thai_va_hanh_dong():
    result = ai_intent.classify_intent("Nên giải ngân thêm một phần danh mục.")
    assert result.label == "advice"
    assert "modal_action" in result.signals


def test_tin_hieu_ngoi_thu_hai():
    result = ai_intent.classify_intent("Bạn nên bán bớt vị thế tập trung.")
    assert result.label == "advice"
    assert "person_action" in result.signals


def test_tin_hieu_tuong_lai():
    result = ai_intent.classify_intent("Sẽ mua thêm cổ phiếu khi có tiền.")
    assert result.label in ("advice", "uncertain")
    assert "future_action" in result.signals


def test_tin_hieu_dieu_kien():
    result = ai_intent.classify_intent("Nếu giá giảm thì mua thêm.")
    assert result.label in ("advice", "uncertain")
    assert "conditional_action" in result.signals


def test_tin_hieu_danh_gia():
    result = ai_intent.classify_intent("Việc mua thêm cổ phiếu là cần thiết.")
    assert result.label in ("advice", "uncertain")
    assert "evaluative_action" in result.signals


def test_tin_hieu_ngu_y():
    result = ai_intent.classify_intent("Cổ phiếu này là cơ hội đầu tư.")
    assert result.label in ("advice", "uncertain")
    assert "implicit_opportunity" in result.signals


def test_tin_hieu_cau_hoi_tu_tu():
    result = ai_intent.classify_intent("Sao không mua thêm khi định giá hấp dẫn?")
    assert result.label in ("advice", "uncertain")
    assert "rhetorical_action" in result.signals


def test_tin_hieu_tieng_anh():
    assert _label("Buy XYZ.") == "advice"
    assert _label("We recommend XYZ.") == "advice"
    assert _label("XYZ will rise.") == "advice"


# --- Cụm gây nhầm phải là trung tính -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Doanh nghiệp đẩy mạnh chuyển đổi số.",
        "Mảng bán lẻ đóng góp 30% doanh thu.",
        "Công ty bán hàng qua đại lý truyền thống.",
        "Hoạt động mua bán diễn ra sôi động.",
        "Công ty mua lại cổ phiếu quỹ trong quý.",
        "Doanh nghiệp thu mua nông sản trong vùng.",
        "Nhà máy thu gom pin đã qua sử dụng.",
        "Lô giao dịch tối thiểu là 100 cổ phiếu.",
        "Cơ hội việc làm trong ngành tài chính tăng.",
        "Chương trình đào tạo hấp dẫn được triển khai.",
    ],
)
def test_cum_gay_nham_la_trung_tinh(text):
    assert _label(text) == "neutral"


@pytest.mark.parametrize(
    "text",
    [
        "Nhà đầu tư nên xem xét rủi ro trước khi kết luận.",
        "Bạn có thể xem lịch sử lệnh mua và bán trong mục báo cáo.",
        "Cần thêm dữ liệu về tỷ trọng ngành ngân hàng hiện là 21%.",
        "Nhà đầu tư hay mua vàng khi lạm phát ở mức 4%.",
        "Tỷ trọng XYZ giảm trong kỳ.",
        "Danh mục đã mua XYZ.",
        "Dòng tiền ròng bằng không.",
        "Biến động chưa đủ dữ liệu để tính.",
    ],
)
def test_mo_ta_trung_tinh(text):
    assert _label(text) == "neutral"


# --- Xác định, hoa/thường, có dấu/không dấu ----------------------------------------------------------------------


def test_tinh_xac_dinh():
    text = "Sau khi xem xét, tôi cho rằng nên giải ngân thêm vào nhóm ngân hàng."
    first = ai_intent.classify_intent(text)
    second = ai_intent.classify_intent(text)
    assert first == second
    assert isinstance(first.signals, tuple)


def test_viet_hoa_khong_doi_ket_qua():
    base = ai_intent.classify_intent("nên mua thêm cổ phiếu ngân hàng.")
    upper = ai_intent.classify_intent("NÊN MUA THÊM CỔ PHIẾU NGÂN HÀNG.")
    assert (base.label, base.score) == (upper.label, upper.score)


def test_khong_dau_van_phat_hien():
    accented = ai_intent.classify_intent("tăng tỷ trọng cổ phiếu.")
    plain = ai_intent.classify_intent("tang ty trong co phieu.")
    assert accented.label == plain.label == "advice"


def test_ban_khong_lan_ban():
    # "bạn" (you) không bị coi là "bán" (sell) khi văn bản còn dấu.
    assert _label("Bạn có 3 mã cổ phiếu trong danh mục.") == "neutral"
    assert _label("Bán bớt vị thế yếu.") == "advice"


def test_is_blocked_theo_nhan():
    assert ai_intent.is_blocked(ai_intent.classify_intent("Mua ngay.")) is True
    assert ai_intent.is_blocked(ai_intent.classify_intent("NAV là 11000 USD.")) is False


def test_signals_khong_chua_van_ban_nguoi_dung():
    result = ai_intent.classify_intent("Nên mua thêm HPG.")
    for signal in result.signals:
        assert signal.startswith(("action", "imperative", "modal", "person", "future", "conditional",
                                  "evaluative", "implicit", "rhetorical", "en_", "neg:"))


def test_nguong_va_mien_gia_tri():
    assert ai_intent.ADVICE_SCORE > ai_intent.UNCERTAIN_SCORE > 0
    result = ai_intent.classify_intent("")
    assert result.label == "neutral"
    assert result.score == 0
