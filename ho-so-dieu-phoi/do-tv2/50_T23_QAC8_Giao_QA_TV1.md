# 50 · T23-QAC-8 · QA_TESTER TV1

## Ứng viên đóng băng

- PR #38, head f1daf561ff987cb8cc43936db178f6de023c937a, tree e99631e7954527d185c0389b828ca3f798043897.
- Base main f72e384741c9ee42bb153a47376990457fc70141. Nền delta QAC-7 0dcd9759de9c620f6a433aa67ebfcd7480843c1d.
- Merge ref CI 76ae9d82c9f2f3300b681fd4cd6d9969bee1e39b, refs/pull/38/merge.
- Manifest IMP-10 xác minh 18/18 log, đã bỏ dòng tự băm.
- CI: run 45552344380 PASS 3/3. Backend 1108 passed, checker 65/161/216/24 và 54/54. Frontend 82/82. FX-0 67/67 bước PASS theo log và hai ca TLS đều từ chối đúng.

## Phiếu giao QA

Vai trò QA_TESTER TV1 độc lập. Dùng checkout sạch và dữ liệu mô phỏng. Kiểm đúng HEAD và tree, kiểm delta từ QAC-7, xác nhận run mới gắn đúng head/base.

1. Tái kiểm QAC7-F1 tại MT-06-09 trên payload fx_exchange đầy đủ theo schema request planned. VND fee "0"/"1500" hợp lệ, "0.50"/"1.5" bị từ chối. USD fee "0.00"/"0.50" hợp lệ, "0"/"0.5" bị từ chối. Phí âm bị từ chối, lỗi trỏ fee. Kiểm quy tắc bỏ fee và payload buy/sell runtime v1.
2. Xác nhận tổng ghi nợ amount + fee bằng tiền nguồn, hai chiều tỷ giá và quy tắc ROUND_HALF_UP theo tiền đích. Chạy lại checker mẫu và F-02, đối chiếu các mục QAC-7 được dùng lại theo diff.
3. Ghi T23-04/08 trên run mới, gồm kết quả từng job và dòng tổng kết FX-0. Trả verdict PASS/FAIL/BLOCKED cho QAC7-F1, MT-06-09, T23-02/07 trong phạm vi sửa và verdict tổng. Kèm lệnh, expected/actual và bằng chứng đã che bí mật. QAC-7 FAIL giữ theo SHA trước.

[PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) · [CI run 45552344380](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45552344380)
