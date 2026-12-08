# FX-3 · Báo cáo tháng đủ dữ liệu · đối chiếu PDF/XLSX/API

## Cách tái lập

Chạy trên stack HTTPS B4 riêng với UI v2 và `IPRM_AI_PROVIDER=stub`. Tỷ giá nằm ở bảng dùng chung trong từng cơ sở dữ liệu, vì vậy không dùng DB của v1 hoặc DB đang phục vụ người dùng; cấu hình Playwright của repo chạy `workers=1` để không chồng lấn các ca trong stack. Ca tự nạp fixture, tạo tài khoản/danh mục thử nghiệm, ghi ba giao dịch qua API đang xác thực từ UI, tạo hai báo cáo qua UI, chờ worker thật hoàn tất, tải tệp từ UI rồi so SHA-256 tải xuống với API. Seeder từ chối ghi đè giá XYZ/XNAS hoặc tỷ giá ngoài fixture đã có. Ca dọn các dòng giá/FX đã thêm sau khi chụp bằng chứng; hai tỷ giá B1 dùng chung ngày 02–03/11 được giữ nguyên và kiểm lại sau cleanup.

```powershell
$env:IPRM_E2E_BASE_URL = 'https://localhost:28843'
$env:IPRM_E2E_V2 = 'on'
$env:IPRM_E2E_PROVISION_VIA = 'host'
$env:IPRM_E2E_COMPOSE_PROJECT = 'iprm-gui5-b4'
$env:IPRM_E2E_COMPOSE_FILE = 'deploy/compose.yaml'
$env:IPRM_AI_PROVIDER = 'stub'
npm run test:e2e -- e2e/v2-b4.e2e.ts --grep 'đủ dữ liệu PDF'
```

Không ghi mật khẩu, cookie hay CSRF vào log. Fixture có thể xem và chạy lại tại [provision-b4-fx3-full.py](../../../frontend/e2e/provision-b4-fx3-full.py); kiểm tra UI và tải báo cáo nằm trong [v2-b4.e2e.ts](../../../frontend/e2e/v2-b4.e2e.ts).

## Dữ liệu bổ sung

Danh mục dùng cơ sở VND. Tài sản riêng `XYZ/XNAS` có `sector=Technology`, tiền niêm yết USD. Dữ liệu giá có `source=fixture`, `is_simulated=true`. Tỷ giá USD/VND cũng có `source=fixture`, `is_simulated=true`.

| Phiên XNYS | Giá đóng cửa XYZ (USD) | USD/VND |
|---|---:|---:|
| 2026-11-02 | 100 | 25.400 |
| 2026-11-03, 04, 05, 06, 09, 10 | 110 | 25.900 |
| 2026-11-11, 12, 13, 16, 17, 18, 19, 20, 23, 24, 25, 27, 30 | 120 | 25.900 |

Đây là đủ 20 phiên XNYS trong tháng; 26/11 nghỉ Thanksgiving, 27/11 là phiên giao dịch. Tỷ giá 25.400 ngày 02/11 và 25.900 ngày 03/11 được tái sử dụng nguyên trạng từ B1. Fixture chỉ bổ sung tỷ giá 25.900 cho 18 phiên còn lại, không sửa dữ liệu XYZ/XNYS hoặc đáp án B1. Seeder dừng nếu phát hiện dòng tỷ giá khác đã tồn tại trong khoảng cần bổ sung, thay vì ghi đè.

Giao dịch ngày 02/11 trên tài sản riêng `XYZ/XNAS`:

| Thứ tự | Loại | Đầu vào |
|---:|---|---|
| 1 | Nạp | 254.000.000 VND |
| 2 | Đổi ngoại tệ | 254.000.000 VND → 10.000 USD, tỷ giá 25.400 |
| 3 | Mua | 50 XYZ × 100 USD |

## Giá trị kỳ vọng và đối chiếu

Kỳ báo cáo `2026-11-01`–`2026-11-30`, `period_kind=month`, ngày chốt `2026-11-30`, tiền cơ sở VND. API đầu kỳ dùng `as_of=2026-11-01`, được chuẩn hóa về 30/10 và NAV bằng 0. API cuối kỳ, hiệu suất, rủi ro, benchmark, phân bổ và giao dịch nằm trong [fx3-full-month-api.json](fx3-full-month-api.json). Cả PDF hai trang và các ô số XLSX được đọc lại; 30 ô số được đối chiếu với API.

| Sheet / ô XLSX | Trường, đơn vị và ngày | API đối chiếu | PDF | XLSX | Kết quả |
|---|---|---|---:|---:|---|
| Tổng quan B14 | NAV đầu kỳ, VND; 30/10 | `valuation(as_of=2026-11-01).nav=0` | 0 | 0 | PASS |
| Tổng quan B15 | NAV cuối kỳ, VND; 30/11 | `valuation.nav=284900000` | 284.900.000 | 284900000 | PASS |
| Tổng quan B16 | Tiền mặt quy đổi, VND; 30/11 | `valuation.cash_total_base=129500000` | 129.500.000 | 129500000 | PASS |
| Tổng quan B17 | Số dư tiền mặt USD; 30/11 | `cash_by_currency[USD].amount=5000.00` | 5.000,00 | 5000 | PASS |
| Tổng quan B18 | Giá trị vị thế, VND; 30/11 | `valuation.positions_value=155400000` | 155.400.000 | 155400000 | PASS |
| Tổng quan B19 | Lãi/lỗ đã thực hiện lũy kế, VND; 30/11 | `valuation.realized_pnl=0` | 0 | 0 | PASS |
| Tổng quan B20 | Lãi/lỗ đã thực hiện trong kỳ, VND | Cuối kỳ 0 trừ đầu kỳ 0 = 0 | 0,00 | 0 | PASS |
| Tổng quan B21 | Lãi/lỗ chưa thực hiện, VND; 30/11 | `valuation.unrealized_pnl=30900000` | 30.900.000 | 30900000 | PASS |
| Tổng quan B24 | TWR, %; 01–30/11 | `performance.twr.value=12.17`, `status=ok`, 19 quan sát lợi suất | 12,17 | 12.17 | PASS |
| Tổng quan B25 | Dòng tiền ròng, VND; 01–30/11 | `performance.net_cash_flow_total=254000000` | 254.000.000 | 254000000 | PASS |
| Tổng quan B30 | Sụt giảm tối đa, %; 30/11 | `risk.metrics.max_drawdown.value=0.00` | 0,00 | 0 | PASS |
| Tổng quan B35 | Số cặp benchmark; 30/11 | `benchmark.observations=0`, `status=insufficient_data` | 0 | 0 | PASS |
| Phân bổ theo mã B2/C2 | XYZ; VND / %; 30/11 | `allocation.symbol.items[XYZ]=155400000`, tỷ trọng `54.55` | 155400000 / 54,55 | 155400000 / 54.55 | PASS |
| Phân bổ theo ngành B2/C2 | Technology; VND / %; 30/11 | `allocation.sector.items[Technology]=155400000`, tỷ trọng `54.55` | 155400000 / 54,55 | 155400000 / 54.55 | PASS |
| Phân bổ theo sàn B2/C2 | XNAS; VND / %; 30/11 | `allocation.exchange.items[XNAS]=155400000`, tỷ trọng `54.55` | 155400000 / 54,55 | 155400000 / 54.55 | PASS |
| Phân bổ theo tiền tệ B2/C2 | USD; VND / %; 30/11 | `allocation.currency.items[USD]=155400000`, tỷ trọng `54.55` | 155400000 / 54,55 | 155400000 / 54.55 | PASS |
| Giao dịch F2/G2/H2 | Nạp; VND / phí / thuế | `transactions[0]=254000000 / 0 / 0` | 254000000 / 0 / 0 | 254000000 / 0 / 0 | PASS |
| Giao dịch F3/G3/H3 | Đổi VND→USD; VND / phí / thuế | `transactions[1]=254000000 / 0 / 0` | 254000000 / 0 / 0 | 254000000 / 0 / 0 | PASS |
| Giao dịch D4/E4/G4/H4 | Mua XYZ; cổ phiếu / USD trên cổ phiếu / phí / thuế | `transactions[2]=50 / 100.00 / 0.00 / 0.00`; API `amount=null` | 50 / 100,00 / 0 / 0 | 50 / 100 / 0 / 0 | PASS; ô số tiền để trống đúng API |

Mỗi trong bốn sheet phân bổ có hai ô số, tổng cộng 8; giao dịch có 10 ô số; các dòng tổng quan ở trên có 12 ô số. Tổng cộng 30 ô số khớp API. Các ô không có giá trị số cũng được kiểm: volatility và Sharpe hiển thị “chưa đủ dữ liệu” đúng API (`value=null`, `status=insufficient_data`, 19 quan sát); benchmark metrics khác hiển thị không tính được đúng API (`null`, 0 cặp). Những trạng thái này không được đổi thành số 0.

## Log job và SHA-256

Test Playwright tạo từng báo cáo từ màn Báo cáo. Cả hai POST nhận `202`/`queued`, job sau đó `done`, UI tải tệp và SHA byte tải khớp `file_sha256` lẫn tệp lưu tại đây.

| Định dạng | Job | Trạng thái | Kích thước | API SHA-256 | SHA-256 tệp đã tải | Tệp |
|---|---|---|---:|---|---|---|
| PDF | `73afb07f-04d3-4881-b8a9-d228fc3128bf` | `queued → done` | 50.101 bytes | `0c2a6274a5bebf42a3bcd8bf0dcce82ac448c6793ec26fd547c92294f25463b7` | `0c2a6274a5bebf42a3bcd8bf0dcce82ac448c6793ec26fd547c92294f25463b7` | [fx3-full-month-pdf.pdf](fx3-full-month-pdf.pdf) |
| XLSX | `70bebe42-b8c1-4182-949a-9b6fd68cd315` | `queued → done` | 9.000 bytes | `7d8cba582419d6d906774b9bd7a3c5d089a4984db790088bf60ae412c18ba406` | `7d8cba582419d6d906774b9bd7a3c5d089a4984db790088bf60ae412c18ba406` | [fx3-full-month-xlsx.xlsx](fx3-full-month-xlsx.xlsx) |

Log Playwright trên stack HTTPS stub, sau khi seeder được siết để từ chối ghi đè giá XYZ/XNAS đã có: `FX-3 · báo cáo tháng đủ dữ liệu PDF/XLSX đối chiếu API và SHA qua UI` — **PASS 1/1**; `FX-3 · báo cáo tháng PDF/XLSX nhận job, hoàn tất và SHA khớp tệp tải qua UI` (ca thiếu dữ liệu gốc) — **PASS 1/1**; `npm run test:e2e:typecheck` — **PASS**. Ca FX-3 gốc sau cleanup vẫn trả `missing_fx` và cho báo cáo hiện thiếu dữ liệu. Ca đủ dữ liệu tự xác nhận sau cleanup: XYZ/XNYS giữ 8 giá; FX USD/VND chỉ còn hai dòng B1 02/11=25.400 và 03/11=25.900; không còn giá XYZ/XNAS của lượt test. PDF đã render và kiểm tra bằng mắt ở 150 dpi: đủ hai trang, chữ/bảng rõ, không có phần bị cắt hoặc chồng.

## Giới hạn còn mở

Ở báo cáo full-coverage, metadata `Nguồn giá=fixture` và `Dữ liệu mô phỏng=Có` khớp API. Cổng metadata vẫn **BLOCKED** vì ca FX-3 thiếu dữ liệu gốc tại [fx3-month-api.json](fx3-month-api.json) có valuation cuối kỳ `missing_fx`/`price_source=null`/`is_simulated=false`, trong khi hiệu suất tháng dùng `fixture`/`true`, và PDF/XLSX gốc hiện “không có”/“Không”. Quy tắc nguồn tổng hợp cần Leader/DO TV2 chốt; không đổi backend trong nhánh TV1.
