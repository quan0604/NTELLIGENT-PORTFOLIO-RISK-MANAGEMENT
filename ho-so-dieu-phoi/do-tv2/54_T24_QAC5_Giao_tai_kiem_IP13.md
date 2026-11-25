# 54 · DO TV2 · T24-QAC-5 · Tái kiểm IP-13

**B0 · Phát QA_TESTER TV2 theo LĐ-V2-06.**

- T23-IMP-11: 0d79bd8819c5718342ca48575459c76bddbb218b, tree 461e38240a0fd8c34ab188ea43e167dcbbfdb220. PR #38 xác nhận đúng head, base f72e384741c9ee42bb153a47376990457fc70141. So với f1daf561ff987cb8cc43936db178f6de023c937a đúng một tệp docs/hop-dong/fx-examples-map.md, hai dòng thay đổi, diff check sạch.
- T24-IMP-6: 8c83e275ad7271bc10da5ac00c3a24786eaf2888, tree 4f2d761cc1de52a849f8c09cc5abf99482afc2a0. Dùng Git object local đã xác minh. Ref IMP-6 chưa xác nhận được trên GitHub tại thời điểm giao phiếu.
- DO đối chiếu thử IP-13 trên Git: oracle/answers T24, ví dụ T23 và bảng ánh xạ khớp ok/null/25, beta/IR undefined, TE 0.00000000/ok. Các path trong bảng đều tồn tại ở V1, zero_variance vẫn là lý do theo đặc tả. Đây là kiểm tra DO trước lượt QA.
- CI 45552344380 của f1daf56 đã PASS 3/3 và FX-0 67/67. Run 45558563684 của 0d79bd8 đang chạy tại lần xác minh, frontend đã PASS. Ghi riêng CI mới và CI nền.

## Phiếu QA

1. Ghim đúng hai SHA/tree. Chỉ tái kiểm IP-13 và phạm vi delta từ T24 86d91de và T23 f1daf56. T23 chỉ được đổi hai vị trí trong fx-examples-map.md: SHA T24 và dòng FX-5 phẳng.
2. Đối chiếu oracle/answers T24, ví dụ BenchmarkAnalytics T23 và dòng bảng: response ok/null/25, beta/IR undefined do zero_variance theo đặc tả, TE 0.00000000/ok. Xác nhận OpenAPI và mẫu v2 cùng nội dung mốc V1; enum giữ nguyên; JSON Path chỉ có trường V1. Kiểm số liệu và ca 19 cặp không đổi.
3. Bàn giao PASS/FAIL/BLOCKED cho IP-13 và phạm vi diff, SHA/tree, expected/actual và bằng chứng. Giữ 16 điểm đã PASS theo QAC-4 nếu delta không ảnh hưởng. Nếu cần xác nhận ref T24 để trình merge, ghi trạng thái công bố riêng. Sau PASS, DO TV2 trình Leader verdict tích hợp. Thứ tự T24 → PR #38 → PR tracker, merge theo lệnh Chủ dự án.

[PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) · [Run mới 45558563684](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45558563684)
