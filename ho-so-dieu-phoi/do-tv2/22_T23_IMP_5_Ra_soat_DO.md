# 22 · Quyết định DO TV2 · T23-IMP-5

Xác nhận **đầu vào T23 cho T24-QAC-3** là `8c265e39303672bf3914a25c0daa829ae0053fe8`, tree `06b0f945790692b889f2a769a3a5f9dc21db7dd0`. T24 giữ `1117aa60f74bda3733d65076c94ecb87a343a25d`, tree `6cc9c02da6a7a97dff96d2d2e2169a09b5025e7d`. Giữ SHA IMP-5 để tái hiện. T23 chưa nghiệm thu.

- Nhánh local sạch, cha là `cacef6db1c0746c7174e29c5915e5adba0a6e6ff`. Diff từ nền 15 tệp, +10.109/−2.831, diff check exit 0. `origin/main` local tại `f72e384741c9ee42bb153a47376990457fc70141`. Không có kiểm remote trực tiếp trong lượt rà này.
- Checker DO chạy lại exit 0, 65 thao tác, 161 ví dụ nhúng, 192 ví dụ mau/, 24 endpoint implemented. Manifest 15/15 Git blob và 16/16 bằng chứng khớp. Log IMPLEMENT có demo-flow 67/67. DO không chạy lại runtime, backend/frontend hay worker trong lượt này.
- `fe619a356e950adb4c21cd018d914097377f038c` là mốc cùng cha, chỉ khác một dòng checker. `8c265e3` thêm `realized_pnl` vào kiểm định dạng tiền. Dùng `8c265e3` cho QA.
- IMPLEMENT báo 17/17 mục QAC-2 đạt theo tự kiểm, bảng 19 dòng do tách chi tiết và thêm F7-03. QAC-3 kiểm độc lập trên cặp SHA mới.
- TV1 QAC-1 ở `cacef6d` vẫn FAIL. Báo cáo `C:\iprm-t23-qac1-evidence\BAO-CAO-T23-QAC-1.md`, SHA-256 `efb6c165b7b400a86338c24d089f565df1ccee473ae1df4c9fd11b7e4e33706d`. Lãi FX và truy vết SHA đã có thay đổi ở IMP-5, chờ tái kiểm. T22 tham chiếu IMP-10 `92a3218776955553d184f27285340451e28d38f9`.
- Kiểm trực tiếp IMP-5: hai ví dụ allocation exchange/currency có phản hồi nhưng thiếu `tham_so`. Checker chưa kiểm `tham_so`. Hợp đồng mô tả hai dimension là planned. Các thay đổi OpenAPI của lượt này chưa xử lý các nhóm `Position`, `ReportJob`, `AiSummary`, `AiNews` theo phát hiện TV1. Mở IMP-6 trên checkout riêng để xử lý các điểm TV1, giữ nguyên SHA đã giao QAC-3.
- CI vẫn chờ ủy quyền push/PR. F5-05 giờ và múi giờ FX-6 thuộc DO TV3. Các quyết định nghiệp vụ còn mở vẫn cần xác nhận trước nghiệm thu.
