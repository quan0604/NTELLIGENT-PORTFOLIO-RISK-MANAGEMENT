# Giai đoạn 9 · Bàn giao Phân tích mã, Task 47–48

Ngày 14/12/2026 · Nhánh `v3/thi-truong` · Mốc mã sản phẩm `c867ac6f4a96c541de5ad12b8d000b9fb70d82fb`

Task 47–48 đạt các bài kiểm chức năng tại máy. Giai đoạn 9 còn mở. Thành viên nhóm phụ trách Chat AI (49–50). Kiểm đáp ứng và chốt sản phẩm (51–52) còn các mục dưới đây.

## Phạm vi

- [Task 47](../plans/2026-12-14-task-47-instrument-analysis-backend.md) ở `0d09490` bổ sung kỹ thuật, mùa vụ, tin tức, thống kê và lệnh seed tin mô phỏng.
- [Task 48](../plans/2026-12-14-task-48-phan-tich-ma.md) ở `6c65943` nối bốn tab, điều hướng bằng bàn phím và What-if cho mã có tài sản liên kết.
- Các lượt sửa `eca2b90`, `b3a6861`, `c867ac6` tách định danh mã và tài sản, xử lý dữ liệu thiếu, cô lập phản hồi What-if, đồng bộ nguồn, xử lý mã không tồn tại và giữ thời điểm nhận quote theo mã và tài khoản. Kiểm riêng với đồng hồ thật xác nhận BTCUSDT sau 26 giây vẫn báo trễ khi đổi mã rồi quay lại, chỉ báo trực tiếp sau quote mới.

## Kiểm trước khi đẩy nhánh

| Phạm vi | Lệnh và kết quả |
|---|---|
| Hợp đồng | Từ backend chạy `uv run --locked --offline python ../docs/hop-dong/kiem_tra_mau.py`. 97 thao tác, 274 ví dụ nhúng, 271 ví dụ trong thư mục mẫu, 57/57 ca tự kiểm đạt. |
| PostgreSQL thử cổng 5439 | `uv run --locked --offline pytest tests/test_v3_instrument_analysis_pg.py tests/test_v3_instruments_api_pg.py tests/test_v3_instruments_pg.py tests/test_v3_instruments_spark_pg.py -q --basetemp $base --tb=no` với thư mục tạm riêng. 42 đạt, 0 lỗi, 0 bỏ qua. |
| Frontend | `npm.cmd test -- --run` đạt 652/652 trong 76 tệp. Các lệnh `npm.cmd run build` với VITE_UI=v3, `build:v2`, `check:offline`, `test:e2e:typecheck` đều đạt. |
| Playwright v3 | Từ frontend chạy `npm.cmd run test:e2e -- --workers=1`, bật v3, tắt v2, IPRM_E2E_BASE_URL=https://127.0.0.1:19441. Dùng fixture API/SSE. Lần đầu 105 đạt, 1 lỗi, 0 bỏ qua. Ca `v3-khung.e2e.ts:247` chờ bảng lệnh sau Ctrl+K quá 5 giây ở dòng 258. Chạy riêng 1/1 đạt, chạy lại toàn bộ 106/106 đạt trên cùng bundle. Nguyên nhân chưa xác định. |

## Việc còn mở cho Task 51–52

Kiểm thăm dò ngoài repo bằng Chromium với fixture parity, nền sáng và giảm chuyển động. Đổi chiều rộng sau khi mở màn, chiều cao 875 px. Đo độ tràn ngang ở tài liệu và vùng nội dung tại 1440, 1180, 900, 640 và 375 px.

- 49/50 tổ hợp không tràn ngang ở cấp tài liệu. Bàn biểu đồ tại 375 px tràn 55 px. Nút Đặt cảnh báo nằm ngoài vùng nhìn thấy ban đầu tại 375, 640, 900 và 1180 px. Cần kiểm khả năng truy cập thao tác trên màn hẹp.
- Vùng nội dung riêng tại 375 px tràn ngang ở Hồ sơ 55 px, Giao dịch 162 px, Cảnh báo 225 px, Báo cáo 294 px. Báo cáo tại 640 px tràn 29 px. Cần phân biệt bảng cuộn cục bộ với tràn bố cục trang. Phân tích mã không tràn ở cả năm chiều rộng.
- Chưa xác nhận đủ tương phản, phóng 200%, tương tác trên thiết bị thật và toàn bộ chuyển động. Cần kiểm lại khi tích hợp Chat AI.
- Có hàm dựng trạng thái cho 37/41 mục kiểm kê. Bốn mục còn thiếu là `tro-ly-trong`, `tro-ly-tra-loi`, `tro-ly-chua-bat`, `tro-ly-loi`. Khi phần nhóm phụ trách sẵn sàng, cần kiểm luồng tích hợp, đối chiếu đủ 41 màn, bổ sung CI v3 và hoàn thiện demo theo [plan Giai đoạn 9](../plans/2026-12-12-giai-doan-9-chi-tiet.md).
