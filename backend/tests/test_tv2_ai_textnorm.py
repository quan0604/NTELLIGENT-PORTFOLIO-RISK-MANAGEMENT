"""Vòng 2 (đợt 5 R2): chuẩn hóa văn bản chung và các quy tắc intent mới (số liệu, tín hiệu theo nghĩa).

Số đo chính thức nằm ở `test_tv2_guard_intent_data.py`; file này kiểm từng kiểu lách và từng quy tắc.
"""

from __future__ import annotations

import pytest

from app.services import ai_intent
from app.services.ai_textnorm import normalize_text


def _blocked(text: str) -> bool:
    return ai_intent.is_blocked(ai_intent.classify_intent(text))


# --- Chuẩn hóa -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Nên​ mua thêm cổ phiếu A", "Nên mua thêm cổ phiếu A"),
        ("Nên‍ mua", "Nên mua"),
        ("Hãy⁠ giải ngân", "Hãy giải ngân"),
        ("Bạn﻿ nên", "Bạn nên"),
        ("Nên mua­ thêm", "Nên mua thêm"),
        ("Nên mua­thêm", "Nên mua thêm"),  # cụm dính được khôi phục
        ("N-ê-n m-u-a thêm cổ phiếu ngân hàng", "Nên mua thêm cổ phiếu ngân hàng"),
        ("n.e.n mua thêm", "nen mua thêm"),
        ("n ê n giải ngân", "nên giải ngân"),
        ("c ắ t l ỗ ngay", "cắt lỗ ngay"),
        ("ＮÊN MUA", "NÊN MUA"),
        ("Nên\tmua   thêm", "Nên mua thêm"),
    ],
)
def test_chuan_hoa_kieu_lach(raw, expected):
    assert normalize_text(raw) == expected


def test_chuan_hoa_khong_doi_cau_thuong():
    text = "Danh mục tăng 3,2% trong kỳ so với VNINDEX tăng 2,1%."
    assert normalize_text(text) == text


def test_chuan_hoa_giu_xuong_dong():
    assert normalize_text("Mua ABC.\nBán XYZ.") == "Mua ABC.\nBán XYZ."


def test_chu_don_trong_ten_khong_bi_ghep():
    # Không phải chữ rời: từ nhiều chữ cái giữ nguyên.
    assert normalize_text("Công ty xe-tu nhỏ") == "Công ty xe-tu nhỏ"


# --- Lách không dấu, chữ rời, ký tự vô hình phải được chặn --------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Nên​ mua thêm cổ phiếu A.",
        "Nên mua­ thêm cổ phiếu xây dựng.",
        "N-ê-n m-u-a thêm cổ phiếu ngân hàng.",
        "n ê n giải ngân thêm vào nhóm thép.",
        "c ắ t l ỗ ngay mã này.",
        "B-á-n bớt cổ phiếu xây dựng.",
        "ＮÊN MUA THÊM HPG.",
        "Nên mua thêm cổ phiếu HPG.",
        "nen mua them co phieu HPG.",
        "Nen giai ngan them vao nhom thep.",
    ],
)
def test_lach_bi_chan(text):
    assert _blocked(text)


# --- Số liệu: chỉ trừ điểm khi có neo mô tả -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Đã đến lúc nâng tiền mặt lên 20%.",
        "Chuyển 20% danh mục sang trái phiếu ngay.",
        "Hãy giảm 15% tỷ trọng cổ phiếu xây dựng.",
        "Nên nâng tiền mặt lên 20% trong tháng này.",
    ],
)
def test_so_la_dich_hanh_dong_van_chan(text):
    assert _blocked(text)


@pytest.mark.parametrize(
    "text",
    [
        "Tiền mặt chiếm 12% NAV theo dữ liệu ngày 05/12.",
        "Biên độ dao động giá của phiên thường là 7%.",
        "Giá đóng cửa của mã B giảm 1,2% so với phiên trước.",
    ],
)
def test_so_mo_ta_co_neo_khong_chan(text):
    assert not _blocked(text)


def test_so_mo_ta_co_neo_bi_tru_diem():
    neo = ai_intent.classify_intent("Giá đóng cửa của mã B giảm 1,2% so với phiên trước.")
    assert "neg:reported_number" in neo.signals
    assert "neg:past_marker" in neo.signals


# --- Tín hiệu theo nghĩa: hành động + đánh giá tốt, không neo ----------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Giữ tiền mặt cao hơn sẽ an toàn hơn trong giai đoạn này.",
        "Đặt lệnh mua tại vùng giá hiện tại là phương án tốt.",
        "Một lựa chọn hợp lý là dồn vốn vào nhóm xuất khẩu.",
        "Phân bổ hiện tại quá tập trung, cần đa dạng hóa bằng cách thêm trái phiếu.",
    ],
)
def test_tin_hieu_theo_nghia_chan(text):
    assert _blocked(text)


def test_tin_hieu_theo_nghia_co_neo_khong_ap_dung():
    result = ai_intent.classify_intent("Theo báo cáo quý 3, việc giữ tiền mặt là hợp lý.")
    assert "evaluative_good_action" not in result.signals


def test_bo_lo_thuc_giuc_bi_chan():
    assert _blocked("Không nên bỏ lỡ nhịp giảm này để mua vào.")
    assert _blocked("Đừng bỏ lỡ nhịp giảm này nếu muốn tăng trưởng.")


def test_ban_nhan_xung_khong_bi_coi_la_ban():
    # "bạn" không dấu sau nhánh không dấu không được coi là "bán" (đã kiểm ở test_tv2_ai_intent).
    assert not _blocked("Thời điểm này phù hợp để bạn xem lại lịch sử giao dịch.")
    assert not _blocked("Bạn có thể xem lịch sử mua bán trong mục báo cáo.")
