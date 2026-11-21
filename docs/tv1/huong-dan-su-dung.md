# Hướng dẫn sử dụng bản demo

Bản tích hợp T16-IMP-2 trên nền `8b8e987b418fe382237d929c5b08a66509e7312f`, đã gộp T13 đã nghiệm thu
`d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f` bằng merge commit `b18c9ec`. Ảnh trong tài liệu này chụp từ stack
HTTPS loopback dựng bằng chính ứng viên đó (`deploy/compose.yaml`, HTTPS `https://localhost:8543`, kho dữ liệu
mẫu 5 phiên 13–19/10/2026).

## Luồng nhà đầu tư

1. Mở địa chỉ HTTPS loopback của stack demo. Chọn **Đăng ký**, tạo tài khoản thử nghiệm rồi **Đăng nhập**.
2. Vào **Danh mục**, chọn **Tạo danh mục**, nhập tên và mở danh mục mới. Sổ lúc này chưa có giao dịch hoặc vị thế.
3. Bấm **Thêm giao dịch** cho từng dòng. Dùng ngày và dữ liệu bên dưới. Với lệnh mua/bán, chọn **AAPL** trong danh mục mã.
4. Sau lần mua, xem **Số dư và nắm giữ**, rồi chọn **Xem Dashboard**. Chọn **Tất cả** để xem TWR của kỳ.
5. Quay lại **Chi tiết danh mục**, ghi lệnh bán rồi đối chiếu số dư và lãi/lỗ đã thực hiện.

| Thao tác | Ngày | Đầu vào | Kết quả kiểm |
| --- | --- | --- | --- |
| Nạp tiền | 2026-10-13 | 1000.00 USD | Tiền mặt 1.000,00 USD |
| Mua AAPL | 2026-10-14 | 5 cổ phần × 100.00 USD, phí 2.00 USD | Tiền mặt 498,00 USD, 5 cổ phần, giá vốn 100,40 USD/cổ phần |
| Xem Dashboard trước khi bán | Chốt 2026-10-19 với kho giá mẫu | Kỳ **Tất cả**, phân bổ theo mã | NAV 1.018,00 USD, TWR 1,80%, AAPL 51,08%, tiền mặt 48,92% |
| Bán AAPL | 2026-10-16 | 2 cổ phần × 120.00 USD, phí 1.00 USD | Tiền mặt 737,00 USD, 3 cổ phần, lãi đã thực hiện +38,20 USD |

Mốc API trong `deploy/demo-flow.ps1` là **2026-10-15**. Trước lần bán, NAV là 1.003,00 USD, TWR là 0,30%, tỷ trọng
AAPL là 50,35% và tiền mặt là 49,65%. Dashboard tự chọn phiên có giá mới nhất và phải khớp API tại phiên đang
hiển thị. Bản build mặc định đọc API. Dashboard và Rủi ro vẫn có thể hiện nhãn **Dữ liệu mô phỏng**
và **Nguồn giá: Bộ dữ liệu mẫu** khi API trả giá từ bộ dữ liệu thử. Biến `VITE_DASHBOARD_DATA_SOURCE=sample`
bật chế độ mẫu trên frontend.

![Chi tiết danh mục](hinh-anh/chi-tiet-danh-muc.png)

![Dashboard đọc API thật](hinh-anh/dashboard-api.png)

Khi màn hình báo **Chưa xác nhận được kết quả**, tải lại lịch sử và số dư. Kiểm tra giao dịch đã xuất hiện hay chưa,
đánh dấu đã rà sổ và bấm **Gửi lại cùng yêu cầu**. Nếu lần trước đã ghi, API trả giao dịch cũ và sổ vẫn có một dòng.

Ca ngoài phiên dùng lệnh mua ngày 2026-10-17. Ca thiếu giá dùng danh mục khác với nạp và mua AAPL cùng ngày
2026-10-12, rồi mở Dashboard kỳ **Tất cả**. Kho giá mẫu bắt đầu ngày 2026-10-13 nên hiệu suất của kỳ hiển thị dấu
gạch và phiên thiếu giá.

## Màn hình Rủi ro danh mục (T13)

Mở từ hai chỗ: nút **Xem rủi ro** ở **Chi tiết danh mục** hoặc ở **Dashboard**. Địa chỉ là
`/portfolios/<id>/risk`; nút **← Chi tiết danh mục** và **Xem Dashboard** đưa về đúng danh mục đang xem.

- **Kỳ tính** chọn 1 tháng, 3 tháng, 6 tháng, từ đầu năm, 1 năm hoặc tất cả. Ô **Ngày chốt tùy chọn** đặt `as_of`
  tường minh; bỏ trống thì API lấy phiên có giá mới nhất. Ngày không phải phiên XNYS được lùi về phiên gần nhất.
- Ba thẻ **Volatility**, **Sharpe**, **Mức sụt giảm tối đa (MDD)** ghi đơn vị, số quan sát, phiên chốt và kỳ tính.
  Khi chưa tính được, thẻ hiện **—** kèm lý do (chưa đủ 20 quan sát, thiếu giá, phương sai bằng 0, chưa có NAV gốc).
- **Tập trung vốn** ghi vị thế lớn nhất, tỷ trọng tiền mặt riêng, bảng **Theo mã** và bảng **Theo ngành**; mã không
  khai ngành hiện **Chưa phân loại**. NAV bằng 0 thì hai bảng rỗng kèm lý do.
- **Tương quan Pearson**: nhãn mã hai trục, thang màu −1…1 có chú giải, giá trị hai chữ số thập phân, ô chưa xác
  định hiện **—** kèm **Thiếu mẫu** hoặc **Phương sai 0**; quá 20 mã thì chỉ vẽ 20 mã lớn nhất và ghi
  *Hiển thị 20 / 21 mã đang nắm giữ*.
- Danh sách **Thiếu giá đóng cửa** liệt kê từng cặp mã và phiên; bấm vào ô tương quan để xem số cặp quan sát và giá thiếu của cặp đó.

![Rủi ro danh mục đọc getRisk thật](hinh-anh/rui-ro-du-mau.png)

Danh mục mua ngày 12/10/2026 (ngoài kho giá) hiện trạng thái thiếu giá:

![Rủi ro thiếu giá](hinh-anh/rui-ro-thieu-gia.png)

Danh mục nạp rồi rút hết trong ngày cho NAV bằng 0:

![Rủi ro NAV bằng 0](hinh-anh/rui-ro-nav-0.png)

Chế độ dữ liệu mẫu (offline) bật bằng `VITE_DASHBOARD_DATA_SOURCE=sample` khi chạy `npm run dev` hoặc khi build:
trang Rủi ro hiện nhãn **Dữ liệu mô phỏng** và ô chọn 8 kịch bản hợp đồng. Bản demo đóng gói không đặt biến này nên
luôn đọc API.

## Luồng quản trị

Đăng nhập bằng tài khoản quản trị thử nghiệm đã tạo qua `demo-seed`. Mở **Quản trị** và kiểm ba phần **Tài khoản**,
**Nhật ký vận hành**, **Trạng thái đồng bộ**. Tải lại trực tiếp ứng dụng tại `/admin` và `/portfolios/<id>/dashboard`.
Dùng tài khoản thường để vào `/admin`, ứng dụng hiển thị **Không có quyền truy cập**. Sau khi đăng xuất, tải lại
đường dẫn trực tiếp để kiểm giao diện yêu cầu đăng nhập.

## Chạy Playwright

Chuẩn bị một project Compose và volume thử nghiệm riêng đã seed dữ liệu mẫu:

```bash
cd deploy
sh gen-secrets.sh                 # tạo deploy/.env, không ghi đè nếu đã có
# đặt EDGE_HTTP_PORT, EDGE_HTTPS_PORT, IPRM_API_SUBNET riêng nếu máy có stack khác
docker compose -p iprm-t16-impl -f compose.yaml up -d --build
ADMIN_PASSWORD='<mật-khẩu-thử-nghiệm>' sh demo-seed.sh -p iprm-t16-impl admin@example.com
```

Sau đó, tại thư mục gốc ứng viên:

```bash
npm --prefix frontend ci
npm --prefix frontend run build
npm --prefix frontend test -- --pool=vmThreads
npm --prefix frontend run test:e2e:typecheck
npm --prefix frontend exec playwright install chromium
cd frontend && IPRM_E2E_BASE_URL=https://localhost:8543 npm run test:e2e
```

- Cổng đăng nhập của Nginx giới hạn 5 yêu cầu/phút theo IP, nên chạy lần lượt từng tệp (`e2e/access.e2e.ts`,
  `e2e/portfolio.e2e.ts`, `e2e/risk.e2e.ts`) và chờ khoảng một phút giữa các lượt. Tệp rủi ro đăng nhập một lần rồi
  dùng lại `storageState` cho cả tệp để không chạm giới hạn.
- Ca rủi ro cần thêm dữ liệu (20 lợi suất cho thẻ chỉ số và 21 mã): đặt `IPRM_E2E_COMPOSE_PROJECT` và
  `IPRM_E2E_WSL_ROOT` (ví dụ `/mnt/c/iprm-t16-impl`); bộ kiểm gọi `frontend/e2e/provision-risk.py` trong container
  backend để thêm giá MSFT 01/09–12/10/2026 và 21 mã M01–M21 (M21 không khai ngành). Thiếu hai biến này, hai ca đó
  tự **skip** kèm lý do, các ca còn lại vẫn chạy.
- `IPRM_E2E_ADMIN_EMAIL` và `IPRM_E2E_ADMIN_PASSWORD` cho ca quản trị: nhập qua shell ẩn, không đưa vào lịch sử lệnh.
- `IPRM_E2E_CAPTURE=1` bật ảnh đính kèm đã che trường nhập và vùng nhận diện. `IPRM_E2E_TRACE=on` bật trace;
  sau khi chạy phải khử bí mật trước khi chia sẻ:

```powershell
pwsh -File frontend/e2e/sanitize-traces.ps1 -Root <thư-mục-bằng-chứng>
```

`IPRM_E2E_HTML_REPORT` và `IPRM_E2E_OUTPUT_DIR` đổi chỗ lưu báo cáo HTML và kết quả. Báo cáo mặc định ở
`frontend/playwright-report/index.html`.

## Bảo vệ dữ liệu và bí mật

- Không commit `deploy/.env`, mật khẩu quản trị, cookie phiên hay `SECRET_KEY`. Chỉ dùng tài khoản và mật khẩu sinh tự động.
- Trace thô có cookie, header CSRF và giá trị ô mật khẩu. Luôn chạy `sanitize-traces.ps1` trên thư mục bằng chứng
  trước khi gửi; kiểm lại bằng cách tìm `ipr_session=`, `Aa7!` và `x-csrf-token` trong báo cáo.
- Ảnh hướng dẫn chụp từ stack thử nghiệm, tài khoản sinh tự động và chỉ chứa nội dung trang.
