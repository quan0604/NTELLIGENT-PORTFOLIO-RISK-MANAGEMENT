# Hướng dẫn sử dụng bản demo

Bản nháp T16-IMP-1 trên nền `8b8e987b418fe382237d929c5b08a66509e7312f`. Dùng stack thử nghiệm dựng theo [README, mục 2](../../README.md#2-chạy-bản-demo-từ-đầu). Phiên bản UI rủi ro, ảnh từ gói cuối và hướng dẫn bảo vệ cập nhật sau T13.

## Luồng nhà đầu tư

1. Mở địa chỉ HTTPS loopback của stack demo. Chọn **Đăng ký**, tạo tài khoản thử nghiệm rồi **Đăng nhập**.
2. Vào **Danh mục**, chọn **Tạo danh mục**, nhập tên và mở danh mục mới. Sổ lúc này chưa có giao dịch hoặc vị thế.
3. Bấm **Thêm giao dịch** cho từng dòng. Dùng ngày và dữ liệu bên dưới. Với lệnh mua/bán, chọn **AAPL** trong danh mục mã.
4. Sau lần mua, xem **Số dư và nắm giữ**, rồi chọn **Xem Dashboard**. Chọn **Tất cả** để xem TWR của kỳ. Đọc NAV và phân bổ theo ngày chốt hiển thị.
5. Quay lại **Chi tiết danh mục**, ghi lệnh bán rồi đối chiếu số dư và lãi/lỗ đã thực hiện.

| Thao tác | Ngày | Đầu vào | Kết quả kiểm |
| --- | --- | --- | --- |
| Nạp tiền | 2026-10-13 | 1000.00 USD | Tiền mặt 1.000,00 USD |
| Mua AAPL | 2026-10-14 | 5 cổ phần × 100.00 USD, phí 2.00 USD | Tiền mặt 498,00 USD, 5 cổ phần, giá vốn 100,40 USD/cổ phần |
| Xem Dashboard trước khi bán | Chốt 2026-10-19 với kho giá mẫu | Kỳ **Tất cả**, phân bổ theo mã | NAV 1.018,00 USD, TWR 1,80%, AAPL 51,08%, tiền mặt 48,92% |
| Bán AAPL | 2026-10-16 | 2 cổ phần × 120.00 USD, phí 1.00 USD | Tiền mặt 737,00 USD, 3 cổ phần, lãi đã thực hiện +38,20 USD |

Mốc API trong `deploy/demo-flow.ps1` là **2026-10-15**. Trước lần bán, NAV là 1.003,00 USD, TWR là 0,30%, tỷ trọng AAPL là 50,35% và tiền mặt là 49,65%. Dashboard tự chọn phiên có giá mới nhất và phải khớp API tại phiên đang hiển thị.

Khi màn hình báo **Chưa xác nhận được kết quả**, tải lại lịch sử và số dư. Kiểm tra giao dịch đã xuất hiện hay chưa, đánh dấu đã rà sổ và bấm **Gửi lại cùng yêu cầu**. Nếu lần trước đã ghi, API trả giao dịch cũ và sổ vẫn có một dòng tương ứng.

Ca ngoài phiên dùng lệnh mua ngày 2026-10-17. Ca thiếu giá dùng danh mục khác với nạp và mua AAPL cùng ngày 2026-10-12, rồi mở Dashboard kỳ **Tất cả**. Kho giá mẫu bắt đầu ngày 2026-10-13 nên hiệu suất của kỳ hiển thị dấu gạch và phiên thiếu giá.

## Luồng quản trị

Đăng nhập bằng tài khoản quản trị thử nghiệm đã tạo qua `demo-seed.ps1`. Mở **Quản trị** và kiểm ba phần **Tài khoản**, **Nhật ký vận hành**, **Trạng thái đồng bộ**. Tải lại trực tiếp ứng dụng tại `/admin` và `/portfolios/<id>/dashboard`. Dùng tài khoản thường để vào `/admin`, ứng dụng hiển thị **Không có quyền truy cập**. Sau khi đăng xuất, tải lại đường dẫn trực tiếp để kiểm giao diện yêu cầu đăng nhập.

## Chạy Playwright

Chuẩn bị một project Compose và volume thử nghiệm riêng đã seed dữ liệu mẫu. Chạy theo thứ tự với tên project nhất quán. Nếu máy có stack khác đang dùng ảnh `iprm-demo-*:local`, phối hợp cửa sổ chạy trước khi build vì các ảnh dùng cùng tên.

- Dùng Node theo `frontend/package.json`. Ở thư mục gốc ứng viên, chạy `npm --prefix frontend ci`, `npm --prefix frontend run build`, `npm --prefix frontend test -- --pool=vmThreads`.
- Chuyển vào `frontend`. Chạy `npx playwright install chromium`, `npm run test:e2e:typecheck` rồi `npm run test:e2e -- --list` để xác nhận cấu hình và danh sách ca.
- Nếu địa chỉ khác mặc định `https://localhost:8443`, đặt `IPRM_E2E_BASE_URL` bằng HTTPS loopback đã cấu hình. Cài đặt bỏ qua lỗi chứng chỉ chỉ áp dụng cho context Playwright của bộ kiểm.
- Đặt `IPRM_E2E_ADMIN_EMAIL` và `IPRM_E2E_ADMIN_PASSWORD` trong phiên shell bằng tài khoản thử nghiệm đã seed. Nhập mật khẩu qua cơ chế nhập ẩn của shell, giữ mật khẩu và các token ngoài lệnh hiển thị, log hoặc ảnh. Bộ kiểm tạo tài khoản người dùng ngẫu nhiên cho từng ca.
- Chạy `npm run test:e2e`. Chờ giới hạn đăng nhập khôi phục trước khi chạy lại ngay sau một lượt hoặc sau `demo-flow`. Báo cáo HTML nằm tại `frontend/playwright-report/index.html`.
- Đặt `IPRM_E2E_CAPTURE=1` khi cần ảnh theo các mốc có sẵn. Ảnh che trường nhập và các thông tin nhận diện trong giao diện. Soát ảnh và HTML trước khi chia sẻ. Trace thô tắt ở lượt khung vì có thể chứa đầu vào đăng nhập, cookie hoặc CSRF. Trace đã che và lượt chạy hai volume thuộc T16-IMP-3.

Trên nền hiện tại, stack đóng gói mặc định chưa cấp `VITE_DASHBOARD_DATA_SOURCE=api` cho bước build frontend. Các ca đối chiếu Dashboard sẽ báo thất bại nếu UI dùng mẫu thay cho API. Ghi rõ SHA, nguồn dữ liệu và kết quả thực tế. Phần tích hợp sẽ được xử lý ở lượt T16-IMP-2.
