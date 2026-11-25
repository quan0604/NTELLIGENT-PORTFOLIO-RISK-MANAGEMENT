# 19 · QA_TESTER · T23-QAC-1 · TV1 kiểm hợp đồng và tương thích

Phiếu sẵn chuyển Leader giao TV1. Kế thừa phương pháp hồ sơ 03. T23 `cacef6db1c0746c7174e29c5915e5adba0a6e6ff`, tree `e371aac4b6bb3bb8eb9709a04e53459fe0c2f0c5`. T22 `4dbac6982bb6db322612396cb75e4addbb7ad78d`. T24 `1117aa60f74bda3733d65076c94ecb87a343a25d`. Nền `f72e384741c9ee42bb153a47376990457fc70141`.

1. Kiểm SHA/tree và manifest trên checkout sạch. Chạy checker, đối chiếu phạm vi ví dụ và OpenAPI v2. Chạy lại checker T22 với OpenAPI cuối vì IMP-9 dùng `796f4dc`. Kiểm chuỗi VND 0 lẻ, USD 2 lẻ, số dư 0 và ca thiếu FX trả tổng null.
2. Rà ma trận theo method/path, JSON Path, kiểu, đơn vị, null, quyền và trạng thái. Báo từng dòng chờ ảnh hưởng phạm vi T23, gồm Position, Allocation và ReportJob. Đối chiếu ví dụ FX với kết quả TV2/T24-QAC-2, kể cả mô tả hai nguồn lãi FX.
3. Kiểm phần hợp đồng planned và runtime v1, gồm ngày chốt định giá, kiểu `cash` theo client cũ, lỗi khóa tiền cơ sở và opt-in theo đúng mức triển khai. Kiểm worker success/fail/SQL error trên DB QA riêng. Rà T03, T18 và demo-flow 67/67 theo SHA. Ghi trạng thái CI và SHA thực thi.
4. Trả bảng expected/actual, mã phát hiện, log đã che, manifest và verdict theo phạm vi. Ghi BLOCKED ở mục thiếu đầu vào/chứng cứ, báo sai lệch đã tái hiện bằng FAIL của điểm đo. Khi cần sửa, báo DO để định danh lượt/SHA mới.
