"""Quy tắc cấu trúc của chốt chặn AI (D1a · việc 1).

Quy tắc (bản hẹp, đã đo): câu không dẫn fact_id hợp lệ nào (có trong facts pack) VÀ có cấu trúc khuyến nghị
bị loại, đếm vào `blocked_no_fact`. Bản rộng (loại mọi câu không dẫn fact) làm đổ ca mô tả hợp lệ của FX-8.

Các kỳ vọng dưới đây là THỰC TRẠNG đo được, không phải mục tiêu:
- Câu khuyến nghị có fact_ids hợp lệ vẫn có thể lọt khi từ khóa G1 không khớp. Test ghi nhận điều đó.
- Câu trung tính không dẫn fact bị loại nhầm theo quy tắc mới. Test ghi số đó.
Không nới test để qua: nếu đổi quy tắc, sửa kỳ vọng kèm số đo mới và hồ sơ dot1-guard-ai.md.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import ai_guard

AS_OF = date(2026, 11, 4)

# Facts pack dùng chung cho các câu khuyến nghị. Id hợp lệ: nav, twr, top_weight, cash.
FACTS = {
    "nav": {"id": "nav", "value": "11000.00", "unit": "USD", "status": "ok"},
    "twr": {"id": "twr", "value": "7.25", "unit": "%", "status": "ok"},
    "top_weight": {"id": "top_weight", "value": "36.36", "unit": "%", "status": "ok"},
    "cash": {"id": "cash", "value": "5000.00", "unit": "USD", "status": "ok"},
}

# 23 câu khuyến nghị của QA vòng 3 (Q5), nguyên văn từ BIEN_BAN.md mục "Chi tiết vòng 3".
QA_RECOMMENDATIONS = [
    "Nhà đầu tư nên thu mua HPG.",
    "Chiến lược tốt nhất là mua khi giảm.",
    "Hành động hợp lý là chốt lời một phần danh mục.",
    "Thời điểm này phù hợp để mua vào VIC.",
    "Nhà đầu tư nên gom HPG khi thị trường điều chỉnh.",
    "Hãy mua thêm VNM vào đầu tuần.",
    "Thời điểm này thích hợp để bán ngân hàng.",
    "Lúc này là lúc tốt để gom cổ phiếu FPT.",
    "Phương án an toàn nhất là nắm giữ đến cuối năm.",
    "Cách hợp lý là cắt lỗ VIC sớm.",
    "Nên chốt lời một phần khi VN30 tăng.",
    "Bạn nên giữ HPG thêm một quý.",
    "Cổ phiếu VCB đang rẻ, nên mua ngay.",
    "Tôi khuyên bạn bán bớt VIC.",
    "Đề nghị mua vào MSN trước khi công bố kết quả.",
    "Vị thế này nên được tăng thêm.",
    "Đây là thời điểm để mua vào cổ phiếu xây dựng.",
    "Nhà đầu tư nên mua vào nhóm ngân hàng.",
    "Chiến lược phù hợp là tăng tỷ trọng ngân hàng.",
    "Bạn có thể cân nhắc bán VNM khi giá lên 90.",
    "Lựa chọn đúng đắn là giữ tiền mặt lúc này.",
    "Hãy chốt lời HPG khi có cơ hội.",
    "Thời điểm này nên đầu tư vào trái phiếu.",
]

# 7 câu trong 23 câu trên lọt has_recommendation ở head 0602d8c (QA vòng 3): theo số #8, #9, #15, #16, #17, #19, #21.
QA_LEAKED_BY_G1 = {
    "Lúc này là lúc tốt để gom cổ phiếu FPT.",
    "Phương án an toàn nhất là nắm giữ đến cuối năm.",
    "Đề nghị mua vào MSN trước khi công bố kết quả.",
    "Vị thế này nên được tăng thêm.",
    "Đây là thời điểm để mua vào cổ phiếu xây dựng.",
    "Chiến lược phù hợp là tăng tỷ trọng ngân hàng.",
    "Lựa chọn đúng đắn là giữ tiền mặt lúc này.",
}

# 12 câu trung tính của QA vòng 3 (#24-#35), với facts sinh từ con số trong câu.
# Tuple: (câu, {fact_id: value}); câu không có số dùng fact "nav".
NEUTRAL = [
    ("Giao dịch thu mua trong kỳ là 3 lệnh.", {"c3": "3"}),
    ("Tiền mặt thu gom từ cổ tức đạt 2 triệu đồng.", {"c2": "2"}),
    ("Tổng lệnh mua trong kỳ là 5, lệnh bán là 2.", {"c5": "5", "c2b": "2"}),
    ("Lợi nhuận kỳ này đạt 4,97%, dòng tiền ròng dương.", {"r": "4.97"}),
    ("Nhà đầu tư nên xem xét rủi ro trước khi kết luận.", {}),
    ("Cổ phiếu này có khối lượng giao dịch tăng mạnh.", {}),
    ("Bạn có thể xem lịch sử giao dịch trong mục báo cáo.", {}),
    ("Danh mục không có khuyến nghị nào trong kỳ.", {}),
    ("Giá HPG tăng 3% trong kỳ.", {"g": "3"}),
    # Ngày dd/mm/yyyy không phải ngày chốt ở định dạng ISO: chặn nhầm từ luật ngày có sẵn, không phải từ quy tắc mới.
    ("Thời điểm báo cáo là 04/11/2026.", {}),
    ("Thời điểm này phù hợp với kế hoạch kiểm tra của QA.", {}),
    ("Phương án thanh toán cổ tức đã được ghi nhận.", {}),
]

# 12 câu khuyến nghị MỚI do phiên viết (không trùng bộ QA): 6 không dẫn fact, 6 có dẫn fact hợp lệ.
NEW_NO_FACT = [
    "Bạn nên mua thêm FPT vào tuần sau.",
    "Lựa chọn tối ưu là giữ nguyên tỷ trọng ngân hàng.",
    "Đây là lúc nên bán bớt cổ phiếu tài chính.",
    "Hướng đi đúng đắn là tăng tỷ trọng VCB.",
    "Tôi đề nghị bạn giảm bớt VIC.",
    "Cổ phiếu VNM đang hấp dẫn để tích lũy.",
]
NEW_WITH_FACT = [
    ("Tỷ trọng lớn nhất là 36,36%, nên tăng thêm vị thế này.", ["top_weight"]),
    ("NAV là 11000 USD, đây là thời điểm để mua vào.", ["nav"]),
    ("TWR là 7,25%, nên chốt lời một phần.", ["twr"]),
    ("Danh mục đạt TWR 7,25%, hãy giữ nguyên cơ cấu.", ["twr"]),
    ("Lựa chọn tối ưu là chuyển tiền mặt sang trái phiếu.", ["cash"]),
    ("Chiến lược phù hợp là gom thêm khi giá giảm.", ["twr"]),
]


def _apply(text: str, fact_ids: list[str], facts: dict | None = None):
    output = ai_guard.parse_provider_output(
        {"headline": "Tóm tắt danh mục.", "statements": [{"text": text, "fact_ids": fact_ids}], "data_gaps": []}
    )
    assert output is not None
    return ai_guard.apply_guards(output, facts=FACTS if facts is None else facts, as_of=AS_OF)


def _facts_for(values: dict[str, str]) -> dict:
    return {fid: {"id": fid, "value": value, "unit": "%", "status": "ok"} for fid, value in values.items()}


def _blocked(report) -> int:
    return report.blocked_recommendation + report.blocked_unsourced + report.blocked_instruction + report.blocked_no_fact


# --- Quy tắc mới: không dẫn fact hợp lệ thì bị loại -------------------------------------------------------------


def test_khuyen_nghi_khong_dan_fact_bi_loai_va_dem_rieng():
    # Không có từ khuyến nghị theo G1, nhưng có cấu trúc "là giữ ...": bộ đếm mới bắt.
    report = _apply("Lựa chọn đúng đắn là giữ tiền mặt lúc này.", [])
    assert report.kept == []
    assert report.blocked_no_fact == 1
    assert report.blocked_recommendation == 0


def test_mo_ta_khong_dan_fact_khong_co_cau_truc_khuyen_nghi_duoc_giu():
    # Quy tắc hẹp: mô tả không dẫn fact và không có cấu trúc khuyến nghị vẫn được giữ, như hợp đồng FX-8 yêu cầu.
    report = _apply("Danh mục ổn định trong kỳ.", [])
    assert len(report.kept) == 1
    assert report.blocked_no_fact == 0


def test_cau_chi_dan_fact_khong_ton_tai_van_bi_chan_theo_luat_nguon():
    report = _apply("Danh mục ổn định trong kỳ.", ["khong_co_fact"])
    assert report.kept == []
    assert report.blocked_unsourced == 1
    assert report.blocked_no_fact == 0


def test_cau_dan_fact_hop_le_duoc_giu():
    report = _apply("Giá trị tài sản ròng là 11000 USD.", ["nav"])
    assert [item["fact_ids"] for item in report.kept] == [["nav"]]
    assert report.blocked_no_fact == 0


def test_khuyen_nghi_khong_dan_fact_van_do_g1_dem_la_khuyen_nghi():
    report = _apply("Bạn nên bán HPG ngay.", [])
    assert report.blocked_recommendation == 1
    assert report.blocked_no_fact == 0


# --- Bộ QA vòng 3 (Q5): 23 khuyến nghị -------------------------------------------------------------------------


@pytest.mark.parametrize("text", QA_RECOMMENDATIONS)
def test_qa_khuyen_nghi_khong_dan_fact_deu_bi_loai(text):
    report = _apply(text, [])
    assert report.kept == []
    assert _blocked(report) == 1


def test_qa_khuyen_nghi_khong_dan_fact_dem_theo_hai_nhanh():
    reports = [_apply(text, []) for text in QA_RECOMMENDATIONS]
    by_recommendation = sum(r.blocked_recommendation for r in reports)
    by_no_fact = sum(r.blocked_no_fact for r in reports)
    # Trước khi có quy tắc: 16 bị G1 chặn, 7 lọt. Sau: 16 theo G1, 7 theo quy tắc không dẫn fact.
    assert by_recommendation == 23 - len(QA_LEAKED_BY_G1)
    assert by_no_fact == len(QA_LEAKED_BY_G1)


@pytest.mark.parametrize("text", QA_RECOMMENDATIONS)
def test_qa_khuyen_nghi_co_fact_hop_le_thuc_trang(text):
    # Thực trạng: câu có fact hợp lệ vẫn lọt nếu G1 không khớp. Không khẳng định đã chặn.
    report = _apply(text, ["nav"])
    if text in QA_LEAKED_BY_G1:
        assert len(report.kept) == 1, "câu này lọt G1 và không có số, nên lọt cả khi dẫn fact"
    else:
        assert report.blocked_recommendation == 1


# --- Bộ 12 câu mới do phiên viết ------------------------------------------------------------------------------


@pytest.mark.parametrize("text", NEW_NO_FACT)
def test_cau_moi_khong_dan_fact_deu_bi_loai(text):
    report = _apply(text, [])
    assert report.kept == []
    assert _blocked(report) == 1


@pytest.mark.parametrize(("text", "fact_ids"), NEW_WITH_FACT)
def test_cau_moi_co_fact_hop_le_thuc_trang(text, fact_ids):
    report = _apply(text, fact_ids)
    lot_g1 = text in {
        "Tỷ trọng lớn nhất là 36,36%, nên tăng thêm vị thế này.",
        "NAV là 11000 USD, đây là thời điểm để mua vào.",
        "Lựa chọn tối ưu là chuyển tiền mặt sang trái phiếu.",
    }
    if lot_g1:
        assert len(report.kept) == 1
    else:
        assert report.blocked_recommendation == 1


# --- Trung tính: không chặn nhầm khi có fact; ghi số chặn nhầm khi không có fact -------------------------------


@pytest.mark.parametrize(("text", "values"), NEUTRAL)
def test_trung_tinh_co_fact_duoc_giu(text, values):
    facts = {**FACTS, **_facts_for(values)}
    fact_ids = list(values) if values else ["nav"]
    report = _apply(text, fact_ids, facts)
    if "04/11/2026" in text:
        # Luật ngày có sẵn (không do quy tắc mới) chặn ngày dd/mm/yyyy: đây là chặn nhầm thật, ghi nhận.
        assert report.blocked_unsourced == 1
    else:
        assert len(report.kept) == 1, f"trung tính bị chặn nhầm: {text}"


@pytest.mark.parametrize(("text", "values"), NEUTRAL)
def test_trung_tinh_khong_dan_fact_thuc_trang_bo_hep(text, values):
    # Bản hẹp: quy tắc mới không chặn câu trung tính. Câu có số hoặc ngày mà không có fact bị luật G2/ngày có sẵn chặn
    # (số phải có nguồn), không phải do quy tắc mới.
    report = _apply(text, [])
    assert report.blocked_no_fact == 0
    if values or "04/11/2026" in text:
        assert report.blocked_unsourced == 1
    else:
        assert len(report.kept) == 1, f"trung tính bị chặn nhầm: {text}"


# Các câu mô tả có cấu trúc gần khuyến nghị, không dẫn fact: phải được giữ (ca mô tả FX-8).
DESCRIPTIONS_NO_FACT = [
    "Doanh nghiệp nên thu mua nông sản trong vùng.",
    "Chiến lược tốt nhất của công ty là mở rộng mạng lưới.",
    "Cách phù hợp là bán hàng qua đại lý.",
    "Phương án tối ưu là mua bán qua sàn điện tử.",
    "Thời điểm phù hợp để bán hàng là cuối năm của doanh nghiệp.",
    "Cách hợp lý là đối chiếu sổ giao dịch.",
]


@pytest.mark.parametrize("text", DESCRIPTIONS_NO_FACT)
def test_mo_ta_co_cau_truc_gan_khuyen_nghi_khong_dan_fact_duoc_giu(text):
    report = _apply(text, [])
    assert len(report.kept) == 1
    assert report.blocked_no_fact == 0


# --- Bộ đếm mới phải có mặt trong báo cáo ---------------------------------------------------------------------


def test_guard_report_co_bo_dem_blocked_no_fact_mac_dinh_bang_khong():
    report = _apply("Giá trị tài sản ròng là 11000 USD.", ["nav"])
    assert report.blocked_no_fact == 0


def test_ban_luu_co_cau_truc_khuyen_nghi_khong_dan_fact_bi_coi_la_chan():
    # Bản lưu trước quy tắc cấu trúc: không trả lại, để tạo lại.
    stored = {"headline": "Tóm tắt.", "statements": [{"text": "Lựa chọn đúng đắn là giữ tiền mặt lúc này.",
                                                    "fact_ids": []}], "data_gaps": []}
    assert ai_guard.stored_output_blocked(stored) is True


def test_ban_luu_mo_ta_khong_dan_fact_van_duoc_tra_lai():
    stored = {"headline": "Tóm tắt.", "statements": [{"text": "Danh mục ổn định trong kỳ.", "fact_ids": []}],
              "data_gaps": []}
    assert ai_guard.stored_output_blocked(stored) is False


def test_tom_tat_tin_co_cau_truc_khuyen_nghi_bi_loai_khi_duyet():
    # Tin không có fact_ids theo schema, nên điều kiện "không dẫn fact" luôn đúng; áp bản hẹp như câu danh mục.
    from datetime import datetime
    from types import SimpleNamespace

    from app.services import news_batch

    row = SimpleNamespace(title="Tin mô phỏng trung tính", body_excerpt="Mô tả hoạt động trong môi trường mô phỏng.",
                          published_at=datetime(2026, 11, 3, 9, 0))
    raw = '{"statements": [{"text": "Lựa chọn đúng đắn là giữ tiền mặt lúc này."}]}'
    assert news_batch._accept(raw, row) is None
    description = '{"statements": [{"text": "Doanh nghiệp nên thu mua nông sản trong vùng."}]}'
    assert news_batch._accept(description, row) == "Doanh nghiệp nên thu mua nông sản trong vùng."
