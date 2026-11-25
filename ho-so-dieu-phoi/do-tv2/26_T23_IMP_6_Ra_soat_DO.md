# 26 · Quyết định DO TV2 · T23-IMP-6

**Đóng băng ứng viên để TV1 tái kiểm T23-QAC-3.** T23 `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`, tree `bf4adc90007561a8cac1d573559b9f0d20ba1cec`. Parent `8c265e39303672bf3914a25c0daa829ae0053fe8`. Nền `f72e384741c9ee42bb153a47376990457fc70141`. T23 chưa nghiệm thu.

- Đã xác minh kiểm local: đầu nhánh sạch, diff từ nền 15 tệp +10.327/−2.870, `git diff --check` exit 0. Manifest mới khớp 15/15 Git blob và 18/18 tệp bằng chứng. Gói đã khép thiếu sót manifest ghi trong hồ sơ 25.
- DO chạy lại checker exit 0, 65 thao tác, 161 ví dụ nhúng, 192 mẫu, 24 endpoint implemented. Đếm bảng T22 có 43 mã duy nhất, 15 dòng được đánh dấu bổ sung và 28 dòng còn chờ. Đây là trạng thái IMPLEMENT bàn giao, còn cần QA kiểm nguồn và điều kiện đóng ở từng dòng.
- Checker mới phân biệt `exchange`, `currency` với `industry`. Phép gọi độc lập hàm `tham_so_errors` cho thấy `{}` trả danh sách lỗi rỗng. Trong luồng chính, điều kiện bắt thiếu `tham_so.dimension` hiện chỉ chạy khi ví dụ thiếu toàn bộ khóa `tham_so`. Giao QA thử cả `tham_so={}` và trường hợp query lệch dimension của response trong hai ví dụ Allocation.
- Log IMPLEMENT ghi demo-flow 67/67. Backend chạy lại 1097 passed/11 skipped sau một lần `test_login_concurrency_pg` timeout. DO chưa tái chạy backend/frontend/stack và chưa xác minh CI qua remote trong lượt này. Giữ CI BLOCKED theo bàn giao.
- Giữ verdict lịch sử T23-QAC-1 và T23-QAC-2. T23-QAC-3 dùng T22 IMP-10 `92a3218776955553d184f27285340451e28d38f9` và T24 IMP-4 `1117aa60f74bda3733d65076c94ecb87a343a25d` cho hồi quy. T24 `86d91ded1c52284bed045ec0f67e831124d7627a` dùng đối chiếu delta cutoff FX-6 theo phiếu DO TV3. T24-QAC-3 vẫn giữ cặp hợp đồng `8c265e3` / fixture `1117aa6` cho 17 mục đã giao. Đổi mốc cho verdict tích hợp qua quyết định riêng.
