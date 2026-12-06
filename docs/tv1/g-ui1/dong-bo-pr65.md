# TV1 đồng bộ giao diện sau PR #65

Ngày 06/12/2026. Nền `main` là `ade82da65a4a1d40983d12d5a14de0ac9bcba074`, [CI main 6/6](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47598407550).

TV1 xác nhận đã đọc [bình luận thông báo calendar=union trên PR #65](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/65#issuecomment-7449448801). Khi một sàn nghỉ và đã có giá trước phiên, UI L3 hiển thị giá đó cùng ngày giá. Khi sàn mở mà thiếu giá, UI báo thiếu giá. Số liệu hiển thị lấy từ API của danh mục.

## Đã triển khai và đã kiểm

- L3 có bộ chọn ngày chốt, lịch hợp nhất hoặc lịch sàn chính. Chọn lịch sàn chính yêu cầu mã MIC. Định giá và hiệu suất dùng lịch đã chọn. Phân bổ và nắm giữ dùng yêu cầu mặc định và được ghi rõ trên UI.
- Giá trị tiền theo đồng tiền của API. Tổng tiền mặt quy đổi dùng `cash_total_base` khi trường có mặt. Trường bằng `null` hiển thị thiếu tỷ giá. Số dư theo từng đồng tiền vẫn được hiển thị khi API trả về.
- API client đọc `retry_after_seconds` và dùng `Retry-After` dạng số giây khi body thiếu trường đó. Đã kiểm bằng unit test. Chưa có màn tạo báo cáo để kiểm thông báo 429 trong luồng người dùng.
- Trên Playwright với PostgreSQL 17, lịch mặc định ngày 03/11/2026 hiện `UIU (XTUS) · Phiên 2026-11-03: 100,00 USD · 2026-11-02`. Ngày 04/11, sàn XTUS mở mà thiếu giá, UI hiện thiếu giá và không còn mục giá phiên trước. Lịch sàn chính XNYS có HTTP 200 và nhãn riêng. Biểu mẫu báo thiếu MIC trước khi gửi.
- Đã đo [42/98 hàng T39](t39-ui-sau-pr65.json) qua DOM và ghi lý do cho 56 hàng chưa đo. Bộ dữ liệu dùng seed demo và các ca FX-1 đến FX-3 trên cơ sở dữ liệu cô lập. AI chạy ở chế độ stub. FX-4 đến FX-7 chờ các màn tương ứng. FX-8 chấm tay chưa được phân công.
- `npm ci`, `npm test` (183/183), `npm run build`, `npm run build:v2`, `npm run test:e2e:typecheck` và `npm run check:offline` đã qua.

## Việc cần xử lý trước khi duyệt

- Playwright v1 trên Compose có một ca lỗi `T17-13a/d/e`. Bước Dashboard nhận `nav: null` tại ngày chốt mặc định 2026-10-23 trong khi fixture kỳ vọng `1018.00`. Yêu cầu có ngày chốt cố định trong cùng ca đã qua trước điểm lỗi. Cần TV2 và Leader xác minh dữ liệu seed và quy tắc chọn phiên mặc định cho danh mục USD v1. Giữ nguyên kỳ vọng E2E để lệch số còn được phát hiện.
- Leader và TV2 cần chốt hợp đồng nếu muốn phân bổ và nắm giữ dùng cùng lịch `primary` với định giá và hiệu suất.
- Màn nhập sao kê, lệnh giấy, benchmark, báo cáo PDF/XLSX và AI v2 đang chờ các task giao diện tương ứng. Chưa đo hiển thị mã lỗi chỉ số, bảng báo cáo, chuỗi chỉ số mẫu hay câu miễn trừ AI qua các màn đó.
- Khi chạy seed demo v2 cho tài khoản tổng hợp thứ hai trong cùng cơ sở dữ liệu thử, phát sinh ràng buộc `uq_paper_groups_join_code`. Lượt đo dùng tài khoản tổng hợp thứ nhất, đã seed thành công.
