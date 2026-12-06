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

- Playwright v2 trên Compose đạt 4/4 ca giữ danh mục, ở desktop và mobile, giao diện sáng và tối.
- Playwright v1 theo từng nhóm đạt 13/14 ca. Bổ sung đúng bốn dòng giá AAPL ngày 20–23/10 theo fixture L3, ca `T17-13a/d/e` đã qua. Chạy tách nhóm tránh hạn mức đăng nhập trên Nginx.

## Việc cần xử lý trước khi duyệt

- Ca Playwright v1 `T13 · thiếu giá hiện` còn lỗi. API `getRisk` trả `data_status=missing_prices` và cặp AAPL/2026-10-12. UI hiển thị MDD `0,50%` khớp API, trong khi tiêu chí E2E hiện hành yêu cầu `—` và lý do thiếu giá. Leader giữ Draft để TV2 xác nhận hợp đồng MDD khi chuỗi thiếu phiên.
- Leader và TV2 cần chốt hợp đồng nếu muốn phân bổ và nắm giữ dùng cùng lịch `primary` với định giá và hiệu suất.
- Màn nhập sao kê, lệnh giấy, benchmark, báo cáo PDF/XLSX và AI v2 đang chờ các task giao diện tương ứng. Chưa đo hiển thị mã lỗi chỉ số, bảng báo cáo, chuỗi chỉ số mẫu hay câu miễn trừ AI qua các màn đó.
- Khi chạy seed demo v2 cho tài khoản tổng hợp thứ hai trong cùng cơ sở dữ liệu thử, phát sinh ràng buộc `uq_paper_groups_join_code`. Lượt đo dùng tài khoản tổng hợp thứ nhất, đã seed thành công.
