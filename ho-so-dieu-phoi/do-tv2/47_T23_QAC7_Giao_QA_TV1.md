# 47 · T23-QAC-7 · QA_TESTER TV1

**25/11/2026 · B0. DO TV2 đóng băng T23-IMP-9 để kiểm chéo.**

| Mục | SHA hoặc kết quả |
| --- | --- |
| Head PR #38 | 0dcd9759de9c620f6a433aa67ebfcd7480843c1d |
| Tree ứng viên | ef78bbc12d74195364fb377f45dc6d60408b3bdf |
| Base main | f72e384741c9ee42bb153a47376990457fc70141 |
| Merge ref CI | fc8da05d822d839c2ce132d4326e0853efd72f17, refs/pull/38/merge |
| Nền delta QAC-6 | c0cb28b327fda6132acfd9b21604e29be28753ee |
| T24 đối chiếu | 86d91ded1c52284bed045ec0f67e831124d7627a |
| Run 45546623930 | SUCCESS 3/3. Backend 1108 passed, checker 65/161/216/24 và 44/44; frontend 82/82; log FX-0 ghi tổng hợp 67/67 PASS. |

DO đã xác minh head và base trên PR đang mở, run lookup theo SHA ứng viên, merge ref trong log backend và kết quả từng job. Demo-flow bắt đầu sau backend theo workflow. Hồ sơ 46 ghi 14 SHA-256 log đã xác minh.

## Phiếu giao QA

**Vai trò:** QA_TESTER TV1 độc lập. **Ứng viên:** head và tree ở bảng trên. **Đầu vào:** QAC-6, hồ sơ 44–46 và bản diff từ c0cb28b. Dùng checkout riêng, dữ liệu mô phỏng và giữ ứng viên đã ghim.

1. Xác nhận head, tree, base, merge ref và diff. Dùng git diff --name-status c0cb28b327fda6132acfd9b21604e29be28753ee..0dcd9759de9c620f6a433aa67ebfcd7480843c1d và chỉ rõ phần bằng chứng QAC-6 có thể dùng lại.
2. Tái kiểm LĐ-V2-01 đến 04. Kiểm liên kết schema planned tại request/201/409 và payload runtime v1. Kiểm asset_id ở v2, symbol v1 duy nhất và 422 ambiguous_symbol ở hợp đồng planned, exchange_mic thiếu/null/rỗng. Kiểm hai chiều FX, rate null, phí nguồn, một lần làm tròn. Kiểm currency USD/VND cho insufficient_cash, currency null bắt buộc cho insufficient_quantity. Kiểm ImportBatch ở preview/committed, tên tệp, created_at và liên kết ID khi nhập lại.
3. Đối chiếu FX-1 với T24 ghim: 1000 × 25000, phí 37500 VND. Kiểm checker/F-02 và chốt T23-04, T23-08 theo CI, gồm log thực tế FX-0 67/67. Phân biệt bằng chứng planned và runtime.
4. Bàn giao SHA/tree, lệnh, expected/actual và PASS/FAIL/BLOCKED theo từng mã và tổng thể. Ghi phát hiện có căn cứ và manifest cho bằng chứng đã che bí mật. Nếu head đổi hoặc có lỗi, báo DO.

[PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) · [CI run 45546623930](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45546623930)
