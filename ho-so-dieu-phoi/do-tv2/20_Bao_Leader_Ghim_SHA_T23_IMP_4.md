# 20 · Báo Leader và DO TV3 · Ghim T23-IMP-4

DO TV2 → LEADER / DO TV3 · 13:01 +07, 23/11/2026  
main `f72e384741c9ee42bb153a47376990457fc70141`.

| Task | SHA ghim | Quyết định |
|---|---|---|
| T23-IMP-4 | `cacef6db1c0746c7174e29c5915e5adba0a6e6ff` / tree `e371aac4b6bb3bb8eb9709a04e53459fe0c2f0c5` | Đóng băng để QA. Checker exit 0, manifest 15/15 blob và 17/17 bằng chứng. Phiếu 19 sẵn cho Leader giao TV1. |
| T24-QAC-2 | T24 `1117aa60f74bda3733d65076c94ecb87a343a25d` + T23 `cacef6db1c0746c7174e29c5915e5adba0a6e6ff` | Xác nhận đầu vào T23 thay `796f4dc`. Tiếp tục phiếu 20 của DO TV3 theo cặp SHA này. |
| T22-IMP-9 | `4dbac6982bb6db322612396cb75e4addbb7ad78d` | Dùng ma trận mới nhất, kiểm lại delta OpenAPI trên `cacef6d`. |

Điểm cần QA ghi rõ gồm lãi FX tiền mặt/vị thế, khoảng trống ma trận T22, ca FX thay đổi ở T24-IMP-4. Chờ quyết định hợp đồng còn mở và ủy quyền push/CI trước nghiệm thu. Báo cáo sẵn chuyển, chưa gửi ra ngoài.
