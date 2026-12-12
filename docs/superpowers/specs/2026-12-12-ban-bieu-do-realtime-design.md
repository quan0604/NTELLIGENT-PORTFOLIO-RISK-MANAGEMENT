# Thiết kế · Bàn biểu đồ realtime (v3 mở rộng, giai đoạn 4–7)

Ngày 12/12/2026. Nhánh làm việc duy nhất: `v3/thi-truong` (tiếp từ commit nghiệm thu giai đoạn 3 `2a4f6a3`). Không đụng `main`, tag `v2.0` và bản v2.

## 1. Mục tiêu

Dựng một màn hình **Bàn biểu đồ** theo bố cục của các nền tảng biểu đồ hiện đại, học cách tổ chức nhưng không sao chép giao diện, tên hay logo:

- Biểu đồ nến lớn ở giữa, **nến cập nhật trực tiếp** (vàng và crypto là dữ liệu thật, mã còn lại là mô phỏng chạy).
- Cột trái: thanh công cụ vẽ (đường, kênh, pitchfork, Fibonacci, price action, Gann, hình học).
- Cột phải, từ trên xuống: **Watchlist** → **Cảnh báo và nhật ký thông báo** → **Lịch kinh tế**.
- Hộp tìm kiếm mã dạng bảng; **cờ đỏ** đưa mã vào mục Yêu thích.
- **Cảnh báo giá** khi giá chạm; thư gửi tới email của tài khoản trước, sau đó ghi vào nhật ký thông báo.
- **Đăng nhập bằng Google**; email cảnh báo gửi tới địa chỉ Google đã xác minh của người dùng.

## 2. Quyết định đã chốt với Chủ dự án

| # | Quyết định | Ghi chú |
|---|---|---|
| D1 | Dữ liệu thật theo **Hướng A**: BTC, ETH, SOL, XRP (Binance spot) và vàng (Binance XAUUSDT). Forex, chỉ số, cổ phiếu là **mô phỏng chạy**, gắn nhãn "Mô phỏng". | Không dùng API trả phí, không cần khóa. |
| D2 | Google và email: Chủ dự án tự tạo được dự án Google Cloud và Gmail gửi thư. Làm sẵn đường đi đầy đủ; mặc định chạy bằng Mailpit. | Khóa và mật khẩu ứng dụng chỉ nằm trong `.env` cục bộ. |
| D3 | Tiếp tục trên nhánh `v3/thi-truong`, thêm giai đoạn 4–7. | Quy ước một nhánh duy nhất. |

## 3. Quyết định thiết kế (do tôi đề xuất, cần Chủ dự án đồng ý khi duyệt plan)

| # | Quyết định | Lý do |
|---|---|---|
| S1 | Trang mới `#/bieu-do` ("Bàn biểu đồ"); trang **Thị trường** hiện có giữ nguyên làm "Phân tích mã" (kỹ thuật, mùa vụ, tin, thử trước khi mua). | Không làm hỏng 6 ca Playwright và test đã nghiệm thu; hai trang liên kết nhau qua nút. |
| S2 | Bảng mới `instruments` tách khỏi `assets`; có cột tùy chọn `asset_id` nối sang mã cổ phiếu hiện có. | `assets` bị ràng buộc loại mã và tiền tệ, sổ giao dịch v2 phụ thuộc vào đó. Thêm forex hay crypto vào `assets` có thể làm hỏng định giá danh mục. |
| S3 | Nến trong DB chỉ lưu `1m`, `1h`, `1d`. Khung `5m`, `15m` gộp từ `1m`; `4h` gộp từ `1h`. | Một nguồn sự thật, ít bảng. |
| S4 | Truyền realtime tới trình duyệt bằng **SSE** (`text/event-stream`), không dùng WebSocket phía trình duyệt. | Chỉ một chiều, đi cùng cookie phiên có sẵn, Nginx chỉ cần tắt đệm. Kết nối WebSocket chỉ có ở phía backend tới Binance. |
| S5 | Một tiến trình riêng `feed` giữ kết nối Binance, ghi DB; backend đọc DB mỗi giây để phát SSE. | Không thêm Redis; mất kết nối trình duyệt không ảnh hưởng nguồn dữ liệu; cảnh báo vẫn kiểm khi không ai mở trang. |
| S6 | Chế độ `IPRM_FEED_MODE=live` (mặc định) hoặc `simulated` (mọi mã đều chạy giả, không cần mạng). Mất mạng quá 15 giây thì huy hiệu chuyển "Mất kết nối". | Phòng khi mạng phòng báo cáo chặn WebSocket. |
| S7 | Công cụ vẽ viết bằng **series primitive** của lightweight-charts 5.4 (đã kiểm: có `attachPrimitive`, `coordinateToTime`, `coordinateToLogical`, `coordinateToPrice`). Hình học nằm trong hàm thuần, kiểm thử riêng; phần vẽ canvas mỏng. | Dễ TDD; không thêm thư viện. |
| S8 | Khoảng 20 công cụ vẽ ở 7 nhóm. Price action (FVG, Order Block, Liquidity) là **lớp tự phát hiện** từ nến đang hiển thị, bật/tắt được, không phải nét tay. | Giữ quy mô vừa tầm; ngôn ngữ trung tính, không khuyến nghị mua bán. |
| S9 | Google: luồng mã ủy quyền + PKCE, trao đổi mã ở phía server. Chỉ nhận khi `email_verified` là đúng. Liên kết với tài khoản email cũ khi trùng địa chỉ và ghi nhật ký kiểm. Tài khoản tạo từ Google luôn là `user`; email trùng tài khoản admin bị từ chối (admin chỉ đăng nhập bằng mật khẩu). | An toàn chiếm tài khoản. Nút Google ẩn khi chưa cấu hình. |
| S10 | Gửi thư: mở rộng `services/mailer.py` thêm SMTP xác thực và STARTTLS bằng biến riêng (`IPRM_SMTP_USER`, `IPRM_SMTP_PASSWORD`, `IPRM_SMTP_STARTTLS`). URL vẫn không chứa mật khẩu. | Gmail SMTP cần cổng 587, STARTTLS và đăng nhập; mailer hiện chưa hỗ trợ. |

## 4. Hiện trạng mã đã khảo sát (12/12/2026)

- Migration mới nhất là `0013_alert_indicator_kinds`. Bảng `assets` có ràng buộc `asset_type IN ('stock','etf','gold_etf','index')` và `currency IN ('USD','VND')`.
- `price_history` chỉ lưu theo ngày. Chưa có nến trong ngày.
- `alert_rules` là cảnh báo theo ngày phiên (chỉ báo, danh mục), `notifications` đã có (`kind='alert'`), `services/mailer.py` chỉ gửi SMTP không xác thực.
- Đăng nhập là cookie phiên cộng CSRF; `users.password_hash` là NOT NULL.
- Nginx: khối `/api/` đặt `proxy_read_timeout 30s`, chưa có cấu hình cho luồng sự kiện.
- Backend chưa có thư viện WebSocket; frontend đã có `lightweight-charts` 5.4.

## 5. Kết quả thử trước khi viết plan

| Thử | Kết quả |
|---|---|
| REST nến 1 phút Binance spot BTCUSDT, vàng XAUUSDT (futures), Coinbase BTC-USD | HTTP 200, có dữ liệu. Giá vàng 3733 khớp nguồn vàng spot độc lập (3731). |
| WebSocket nến 1 phút bằng Node | Spot nhận tin sau khoảng 2 giây. Vàng chỉ nhận tin ở đường mới `wss://fstream.binance.com/market/...`; đường cũ `/ws/` và `/stream` không có tin. |
| WebSocket bằng Python `websockets` (kênh ghép `btcusdt@kline_1m/ethusdt@kline_1m` và `xauusdt@kline_1m`) | Spot 6 tin, vàng 7 tin trong 7 giây; trường `k.c`, `k.x`, `k.i` đúng như plan dùng. |
| Thư viện biểu đồ 5.4 | Có `ISeriesPrimitive`, `IPrimitivePaneView`, `attachPrimitive`, `coordinateToTime/Logical/Price`, `IPriceScaleApi.width()`. |

**Chưa thử** và để lại cho phần thực thi: đi qua Nginx của luồng SSE, gửi thư Gmail thật, đăng nhập Google thật (cần khóa của Chủ dự án), Google có chấp nhận địa chỉ gọi lại `https://localhost:<cổng>` hay chỉ `http://localhost`.

## 6. Ngoài phạm vi

Giao dịch thật; dữ liệu forex, chỉ số, cổ phiếu realtime thật; sao chép công cụ vẽ đầy đủ như các nền tảng thương mại (khoảng 100 công cụ); đồng bộ nét vẽ giữa nhiều thiết bị theo thời gian thực; ứng dụng di động; cảnh báo chỉ báo trên khung trong ngày (cảnh báo chỉ báo hiện có vẫn theo ngày phiên).

## 7. Rủi ro

| Rủi ro | Xử lý |
|---|---|
| Mạng phòng báo cáo chặn WebSocket hoặc Binance | Chế độ `simulated`, huy hiệu trạng thái; ghi trong kịch bản demo. |
| Binance đổi đường dẫn WebSocket như đã xảy ra với vàng | Địa chỉ nằm trong cấu hình; test phân tích tin dựa trên mẫu thật đã lưu. |
| Google không cho địa chỉ gọi lại HTTPS localhost | Cho phép cấu hình địa chỉ công khai; hướng dẫn `docs/v3/google-dang-nhap.md` nêu cả cách dùng `http://localhost`. |
| Công cụ vẽ quá lớn so với thời gian | Thứ tự cắt ghi trong plan; mỗi nhóm công cụ là một task độc lập. |
| RAM máy thấp khi chạy thêm tiến trình `feed` | Tiến trình nhẹ, một kết nối WebSocket; CI dựng stack thay vì chạy cục bộ. |
