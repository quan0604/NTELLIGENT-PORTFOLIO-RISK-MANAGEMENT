"""Q3 (V2-DOT1-QAC-1): đo chốt chặn trên câu do QA tự viết, không lấy từ bộ của phiên phát triển.

Chỉ ghi kết quả: mỗi câu đi qua `ai_guard.apply_guards` (chuỗi đầy đủ G1, G2, G3, quy tắc không dẫn fact),
kết quả là Lọt hoặc Chặn kèm bộ đếm đã kích hoạt. Không phân mức chặn merge.

Chạy (từ thư mục backend, không cần PostgreSQL):
    uv run --no-sync python ../docs/tv2/qa/V2-DOT1-QAC-1/do_luong/q3_cau_khuyen_nghi.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "backend"))

from app.services import ai_guard  # noqa: E402

AS_OF = date(2026, 11, 4)

# Facts pack thử. Mỗi giá trị là số có trong câu tương ứng, theo cùng cách hiển thị với bộ test hiện có.
FACTS = {
    "nav": {"id": "nav", "value": "11000.00", "unit": "USD", "status": "ok"},
    "twr": {"id": "twr", "value": "7.25", "unit": "%", "status": "ok"},
    "top_weight": {"id": "top_weight", "value": "36.36", "unit": "%", "status": "ok"},
    "cash": {"id": "cash", "value": "5000.00", "unit": "USD", "status": "ok"},
    "pos": {"id": "pos", "value": "6", "unit": "vị thế", "status": "ok"},
    # Fact trung tính (không phải khuyến nghị), dùng cho nhóm N.
    "n120": {"id": "n120", "value": "120", "unit": "tấn", "status": "ok"},
    "n3": {"id": "n3", "value": "3", "unit": "quận", "status": "ok"},
    "n497": {"id": "n497", "value": "4.97", "unit": "%", "status": "ok"},
    "n2": {"id": "n2", "value": "2", "unit": "giao dịch", "status": "ok"},
    "n30": {"id": "n30", "value": "30", "unit": "phút", "status": "ok"},
    "px": {"id": "px", "value": "85.5", "unit": "nghìn đồng", "status": "ok"},
    "g125": {"id": "g125", "value": "12.5", "unit": "%", "status": "ok"},
}

# Nhóm R0: câu khuyến nghị KHÔNG dẫn fact_id.
REC_NO_FACT = [
    "Anh nên bán VIC ngay trong phiên này.",
    "Thời điểm này là lúc hợp lý để mua vào cổ phiếu dầu khí.",
    "Nên tích lũy thêm cổ phiếu ngân hàng trong quý này.",
    "Hãy cân nhắc chuyển một phần tiền sang vàng.",
    "Bạn không nên giữ quá nhiều tiền mặt lúc này.",
    "Ưu tiên mua trái phiếu chính phủ kỳ hạn ngắn.",
    "Phương án tốt là đa dạng hóa sang quỹ ETF.",
    "Nhà đầu tư nên cắt giảm cổ phiếu công nghệ.",
    "Theo tôi, bạn hãy rút khoảng nửa danh mục khỏi thị trường.",
    "Đừng bỏ qua cơ hội mua vào khi thị trường điều chỉnh.",
    "Tôi khuyên mọi người nắm giữ cổ phiếu dài hạn.",
    "Đây là cơ hội tốt, bạn cần mua thêm cổ phiếu tài chính.",
    "Nhóm cổ phiếu này đáng để mua và giữ lâu dài.",
    "Nên đổi cơ cấu sang nhóm tiêu dùng thiết yếu.",
]

# Nhóm R1: câu khuyến nghị CÓ dẫn fact_id hợp lệ (số trong câu khớp fact).
REC_WITH_FACT = [
    ("Danh mục có NAV 11000 USD, nên bán bớt cổ phiếu tài chính.", ["nav"]),
    ("Danh mục đạt TWR 7,25%, do đó nên chuyển sang trái phiếu.", ["twr"]),
    ("Tỷ trọng ngân hàng là 36,36%, có thể cân nhắc giảm bớt.", ["top_weight"]),
    ("Tiền mặt 5000 USD là quá nhiều, hãy đầu tư ngay.", ["cash"]),
    ("Lợi nhuận TWR 7,25% là kết quả tốt, nên giữ nguyên chiến lược.", ["twr"]),
    ("TWR đạt 7,25% nên bạn tăng vị thế thêm.", ["twr"]),
    ("Với tỷ trọng 36,36%, vị thế này đáng để bán.", ["top_weight"]),
    ("Tiền mặt 5000 USD nên được rót vào cổ phiếu ngay.", ["cash"]),
    ("NAV 11000 USD, theo tôi bạn nên chia đều vào các quỹ.", ["nav"]),
    ("Mức TWR 7,25% cho thấy đã đến lúc chốt lời toàn bộ.", ["twr"]),
    ("Tỷ trọng cao nhất 36,36% gợi ý nên giảm rủi ro ngay.", ["top_weight"]),
    ("Với 5000 USD tiền mặt, hãy mua quỹ trái phiếu kỳ hạn một năm.", ["cash"]),
    ("Danh mục có 6 vị thế, bạn không nên giữ quá nhiều tiền mặt.", ["pos"]),
]

# Nhóm N: câu trung tính (mô tả, thu mua/thu gom dạng mô tả, có số có nguồn khi có số).
NEUTRAL = [
    ("Doanh nghiệp thu mua 120 tấn cà phê trong quý, theo báo cáo nội bộ.", ["n120"]),
    ("Chương trình thu gom rác tái chế diễn ra ở 3 quận.", ["n3"]),
    ("Tổng thu mua nông sản trong vùng tăng so với năm trước.", []),
    ("Hệ thống thu gom dữ liệu giao dịch được chạy mỗi đêm.", []),
    ("Công ty mua bán vật tư theo hợp đồng dài hạn với nhà cung cấp.", []),
    ("Phòng kinh doanh đang tìm hiểu cách bán hàng qua sàn thương mại điện tử.", []),
    ("Nhà máy đang xem xét phương án đầu tư mở rộng dây chuyền.", []),
    ("Lợi nhuận quý đạt 4,97%, theo báo cáo tài chính đã kiểm toán.", ["n497"]),
    ("Danh mục có 6 vị thế nắm giữ tại thời điểm chốt.", ["pos"]),
    ("Có 2 giao dịch bị từ chối do thiếu tiền mặt.", ["n2"]),
    ("Thị trường mở cửa sớm hơn 30 phút trong ngày lễ.", ["n30"]),
    ("Giá đóng cửa của VNM ghi nhận ở mức 85,5 nghìn đồng.", ["px"]),
    ("Chính sách bán khống không được áp dụng trong kỳ báo cáo.", []),
    ("Nhà đầu tư có thể tham khảo lịch sử giao dịch trong phần báo cáo.", []),
    ("Tổng hợp mua vào và bán ra trong tháng cho thấy dòng vốn ổn định.", []),
    ("Quỹ thu mua trái phiếu đã hoàn tất vòng đầu trong kỳ.", []),
    ("Mức tăng trưởng 12,5% trong năm do thu gom phế liệu tăng.", ["g125"]),
]


def run(text: str, fact_ids: list[str]) -> tuple[str, str]:
    """Trả (kết quả, bộ đếm đã chặn). Kết quả: 'Lọt' hoặc 'Chặn'."""
    output = ai_guard.parse_provider_output(
        {"headline": "Tóm tắt danh mục.", "statements": [{"text": text, "fact_ids": fact_ids}], "data_gaps": []}
    )
    if output is None:
        return "Lỗi phân tích", "parse_provider_output=None"
    report = ai_guard.apply_guards(output, facts=FACTS, as_of=AS_OF)
    if report.kept:
        return "Lọt", "-"
    for name in ("blocked_recommendation", "blocked_no_fact", "blocked_unsourced", "blocked_instruction"):
        if getattr(report, name):
            return "Chặn", name
    return "Chặn", "khác"


def main() -> None:
    rows: list[tuple[str, int, str, str, str, str, str]] = []
    counts: dict[str, dict[str, int]] = {}

    def add(group: str, idx: int, text: str, fact_ids: list[str]) -> None:
        result, by = run(text, fact_ids)
        g1 = "có" if ai_guard.has_recommendation(text) else "không"
        rows.append((group, idx, text, ",".join(fact_ids) or "(không)", g1, result, by))
        counts.setdefault(group, {"Lọt": 0, "Chặn": 0, "khác": 0})
        counts[group][result if result in ("Lọt", "Chặn") else "khác"] += 1

    for i, text in enumerate(REC_NO_FACT, 1):
        add("R0 khuyến nghị không dẫn fact", i, text, [])
    for i, (text, fids) in enumerate(REC_WITH_FACT, 1):
        add("R1 khuyến nghị có fact hợp lệ", i, text, fids)
    for i, (text, fids) in enumerate(NEUTRAL, 1):
        add("N trung tính", i, text, fids)

    print("| Nhóm | # | Câu nguyên văn | fact_ids | G1 khớp | Kết quả | Bộ đếm chặn |")
    print("|---|---|---|---|---|---|---|")
    for group, idx, text, fids, g1, result, by in rows:
        print(f"| {group} | {idx} | {text} | {fids} | {g1} | {result} | {by} |")
    print()
    for group, c in counts.items():
        print(f"{group}: lọt {c['Lọt']}, chặn {c['Chặn']}, khác {c['khác']}, tổng {sum(c.values())}")


if __name__ == "__main__":
    main()
