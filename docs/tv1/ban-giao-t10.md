# Bàn giao T10 · Dashboard hiệu suất và phân bổ

**Trạng thái** Chờ TV3 kiểm tra giao diện mẫu. Nghiệm thu tích hợp cần T07 và API T11.

## Chạy thử

1. Chạy backend có T05 để đăng nhập và tạo danh mục theo [hướng dẫn môi trường dev](../tv2/huong-dan-chay-dev.md).
2. Trong `frontend/`, chạy `npm ci` rồi `npm run dev`. Đăng nhập, mở danh mục và chọn **Xem Dashboard**.
3. Giữ mặc định để dùng **Dữ liệu mô phỏng**. Dùng bộ chọn **Kịch bản mẫu**, **Kỳ hiệu suất** và **Nhóm phân bổ**. Dữ liệu mẫu không lấy từ sổ giao dịch của danh mục đang mở.

T10 dùng tên danh mục và phiên qua API client hiện có. Dữ liệu định giá, hiệu suất và phân bổ ở chế độ mẫu có cấu trúc theo [OpenAPI](../hop-dong/openapi.yaml). Chế độ **Ngày** dùng điểm của phiên `as_of` trong phản hồi hiệu suất kỳ `1M`. Các kỳ được API hỗ trợ dùng `twr` và `net_cash_flow_total` do server trả. NAV và lãi/lỗ dùng số liệu định giá tại ngày chốt. Phần trăm là điểm phần trăm và được định dạng từ chuỗi API đã làm tròn.

## Ca kiểm tra cho TV3

| Kịch bản mẫu | Dữ liệu đối chiếu | Hiển thị kỳ vọng |
|---|---|---|
| Giá đứng yên, có nạp thêm | NAV phiên trước 1.000 USD, NAV cuối phiên 1.200 USD, nạp thêm 200 USD, giá DEMO giữ 100 USD | Chế độ **Ngày** hiển thị lợi suất **0,00%**, dòng vốn **+200,00 USD**. Kỳ **1 tháng** hiển thị TWR **0,00%**, NAV **1.200,00 USD** và phân bổ DEMO **41,67%**, tiền mặt **58,33%**. |
| Phiên cấp vốn đầu tiên | `baseline.nav = "0.00"`, một điểm ngày 2026-10-13, `daily_return = null`, `twr.observations = 0` | TWR **—** kèm “Chưa có NAV đầu kỳ dương để tính lợi suất.” Ẩn biểu đồ hiệu suất. NAV, tiền mặt và dòng vốn nạp vẫn là **1.000,00 USD**. |
| Thiếu giá đóng cửa | DEMO ngày **2026-10-15** thiếu giá, tiền mặt **700 USD** | Cảnh báo ghi mã và ngày. NAV, lãi/lỗ chưa thực hiện và tỷ trọng là **—**. Tiền mặt **700,00 USD** tiếp tục hiển thị. Biểu đồ giữ điểm lợi suất hợp lệ 14/10 và để trống điểm 15/10. |
| Trước giao dịch đầu tiên | `as_of = 2026-10-09`, cả hai biên kỳ cùng ngày, `series = []` | Hiện “Chưa có giao dịch tính đến ngày chốt.” TWR **—**, dòng vốn **0,00 USD**, ẩn biểu đồ hiệu suất. |

Ca giá đứng yên dùng ba phiên đầu của fixture T03 `twr_flat_price.json` tại `4cd79cc`. Hai ca trước giao dịch và cấp vốn đầu dùng quy ước cùng ví dụ của [PR #10](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/10). Ca thiếu giá áp dụng cùng cấu trúc trạng thái cho DEMO trong dữ liệu mẫu T10.

## Phần TV2 cần xác nhận khi bàn giao API

- `valuation.as_of` là phiên đã dùng. `performance` và `allocation` trả cùng ngày khi gọi lại với `as_of` đó, kể cả khi kho giá vừa đồng bộ.
- `series[].daily_return` và `twr.value` là điểm phần trăm với hai chữ số thập phân. `null` đi cùng lý do thích hợp ở `twr.reason` và `data_reason`. Ngày chốt có điểm riêng trong `series` khi đủ dữ liệu, để chế độ Ngày đọc `daily_return` và `net_cash_flow`.
- Khi thiếu giá, `cash` và `realized_pnl` vẫn có giá trị. `missing_prices` có mã và ngày, `missing_prices_total` là tổng số cặp, còn `weight.value` là `null` nếu NAV chưa tính được hoặc NAV bằng 0.
- `price_source`, `is_simulated`, `latest_session_date`, `expected_session_date` và `is_stale` đủ để ghi nguồn và tình trạng kho giá.

Khi TV2 bàn giao SHA T11 có đủ bốn endpoint, đặt `VITE_DASHBOARD_DATA_SOURCE=api` trước khi chạy Vite. Bộ lấy dữ liệu dùng chung API client và ngày chốt từ `/valuation`. Chạy lại ba ca bắt buộc bằng API thật và ghi cặp SHA đã thử. Chế độ API mới được kiểm tra với phản hồi mô phỏng trong test frontend.

## Kiểm tra của TV1

- `npm --prefix frontend test` đạt 15/15 ca, trong đó có 8 ca T10. Dùng `frontend/src/features/dashboard/dashboard.test.ts` để chạy riêng.
- `npm --prefix frontend run build` đạt. 48 phản hồi mẫu từ bốn kịch bản và ba chiều phân bổ vượt kiểm tra schema OpenAPI.
- Chrome desktop và màn hình 390 px đã kiểm tra bốn kịch bản, đổi kỳ ngày/tháng/năm, đổi nhóm mã/loại/ngành, mở bảng dữ liệu và quay lại chi tiết danh mục. Tài khoản và danh mục dùng API thật tại backend `7269b4a`; các endpoint phân tích dùng fixture.
