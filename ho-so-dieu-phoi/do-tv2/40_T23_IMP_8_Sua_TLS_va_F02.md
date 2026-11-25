# 40 · T23-IMP-8 · Khắc phục QAC-5 và hoàn tất F-02

Giao IMPLEMENT TV2. DO TV2 nhận bàn giao. Nền rà soát a39ca187b400793cf3d2614a889fba5e58993c13, tree 320f9ba1d0f8e5afd80c7c56881f7084f5371e79, parent 0507b795dd2947d26c980c3372feb3697c4df530. Dùng checkout riêng. QAC-5 tổng FAIL ở 0507b79 do phạm vi bỏ xác thực chứng chỉ. T23-04/08 PASS trên chính head đó theo run 45396477635.

1. TLS. Gỡ cấu hình bỏ xác thực chứng chỉ có phạm vi rộng trong deploy/demo-flow.ps1. Ưu tiên cấp trust cho CA/chứng chỉ demo trong môi trường CI cô lập, giữ xác thực hostname và chuỗi TLS. Kiểm demo-flow Linux/PowerShell 7 với chứng chỉ demo được tin cậy, kiểm chứng chỉ không tin cậy và sai hostname bị từ chối, kể cả khi đích đổi qua redirect nếu script theo redirect. Ghi rõ trust được tạo, giới hạn và dọn ở đâu.
2. F-02. Hoàn tất MT-16-04 bằng portfolio_id liên kết đúng group_id trong phản hồi join hoặc cơ chế tra cứu xác định theo group_id và người gọi. Gỡ hướng dẫn chọn danh mục mới nhất. Cập nhật OpenAPI, ví dụ và bảng ánh xạ. Kiểm người gọi có hai nhóm, nhiều danh mục giấy và join lặp. Giữ phần triển khai runtime theo phạm vi đã duyệt của T23.
3. MT-17-05. Đồng bộ kế hoạch T23 và hợp đồng theo hồ sơ 39. FX-6 B2 lượng 150, lô 100, trả 201 với status=rejected và reject_reason=invalid_lot_size, giá khớp và transaction_id null. Rà lại mô tả 201/422 để tránh tự mở rộng sang lỗi nghiệp vụ khác. Giữ bằng chứng MT-08-02 và MT-16-03.
4. Bàn giao SHA/tree mới, diff, manifest Git blob/log và kết quả checker, ca TLS, ca F-02, hồi quy FX-0. Khi được ủy quyền cập nhật PR #38, push fast-forward, lấy CI backend/frontend/fx0-demo-flow đúng head và ghi URL run, base/head, kết quả 67/67. Giữ PR mở và lịch sử verdict theo SHA.

QA_TESTER TV1 tái kiểm phát hiện TLS, CI T23-04/08 và ma trận liên quan sau khi nhận head mới. TV3 tái kiểm F-02 trên bộ SHA đã được xác nhận.
