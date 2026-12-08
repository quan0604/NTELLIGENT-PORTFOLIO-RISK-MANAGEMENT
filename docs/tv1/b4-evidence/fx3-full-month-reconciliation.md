# FX-3 · Đối chiếu báo cáo tháng PDF/XLSX/API

**Lượt cuối:** 2026-12-08, UI v2 qua HTTPS `https://localhost:28843`, `IPRM_AI_PROVIDER=stub`. Cả fixture FX-3 gốc thiếu dữ liệu và fixture riêng đủ dữ liệu được chạy lại qua UI; POST nhận `202`/`queued`, worker báo cáo thật hoàn tất `done`, UI tải tệp. API `file_sha256`, SHA-256 byte tải và tệp đã lưu khớp.

## Fixture đủ dữ liệu có thể tái lập

Ca gốc FX-3 không bị sửa. Fixture đủ dữ liệu ở [provision-b4-fx3-full.py](../../../frontend/e2e/provision-b4-fx3-full.py) dùng tài sản riêng `XYZ/XNAS` (Technology, USD), `source=fixture`, `is_simulated=true`. Ca chạy `workers=1` trên DB B4 riêng vì tỷ giá là dữ liệu dùng chung trong một DB. Seeder từ chối ghi đè dòng giá/tỷ giá có sẵn và ca xóa các dòng riêng sau khi chụp evidence; hai tỷ giá B1 02–03/11 được giữ nguyên.

| Phiên XNYS trong tháng 11/2026 | Giá đóng XYZ (USD) | USD/VND |
|---|---:|---:|
| 02/11 | 100 | 25.400 |
| 03, 04, 05, 06, 09, 10/11 | 110 | 25.900 |
| 11, 12, 13, 16, 17, 18, 19, 20, 23, 24, 25, 27, 30/11 | 120 | 25.900 |

Đủ 20 phiên; 26/11 nghỉ Thanksgiving và 27/11 giao dịch. Giá/FX của 02–03/11 tái sử dụng nguyên trạng từ B1; FX bổ sung 25.900 cho 18 phiên còn lại. Giao dịch 02/11: nạp 254.000.000 VND; đổi 254.000.000 VND thành 10.000 USD ở 25.400; mua 50 XYZ × 100 USD.

## Ca đủ dữ liệu · 30 ô số

Kỳ `month`, `2026-11-01`–`2026-11-30`, ngày chốt `2026-11-30`, cơ sở VND. API đầu kỳ `as_of=2026-11-01` chuẩn hóa về 30/10, NAV 0. Snapshot còn lại ở [fx3-full-month-api.json](fx3-full-month-api.json). Bảng dưới ghi giá trị đúng theo tệp hiện tại; PDF in số nguyên không phân nhóm hàng nghìn, XLSX lưu số thô.

### Tổng quan, hiệu suất và rủi ro · 12 ô số

| Sheet/ô XLSX | Trường, đơn vị và ngày | API | PDF | XLSX | Kết quả |
|---|---|---:|---:|---:|---|
| Tổng quan B14 | NAV đầu kỳ, VND; 30/10 | 0 | 0 | 0 | PASS |
| Tổng quan B15 | NAV cuối kỳ, VND; 30/11 | 284900000 | 284900000 | 284900000 | PASS |
| Tổng quan B16 | Tiền mặt quy đổi, VND; 30/11 | 129500000 | 129500000 | 129500000 | PASS |
| Tổng quan B17 | Số dư tiền mặt, USD; 30/11 | 5000.00 | 5000.00 | 5000 | PASS |
| Tổng quan B18 | Giá trị vị thế, VND; 30/11 | 155400000 | 155400000 | 155400000 | PASS |
| Tổng quan B19 | Lãi/lỗ đã thực hiện lũy kế, VND; 30/11 | 0 | 0 | 0 | PASS |
| Tổng quan B20 | Lãi/lỗ đã thực hiện trong kỳ, VND | 0 | 0.00 | 0 | PASS |
| Tổng quan B21 | Lãi/lỗ chưa thực hiện, VND; 30/11 | 30900000 | 30900000 | 30900000 | PASS |
| Tổng quan B24 | TWR, %; 01–30/11 | 12.17 | 12.17 | 12.17 | PASS; 19 quan sát lợi suất |
| Tổng quan B25 | Dòng tiền ròng, VND; 01–30/11 | 254000000 | 254000000 | 254000000 | PASS |
| Tổng quan B30 | Max drawdown, %; 30/11 | 0.00 | 0.00 | 0 | PASS |
| Tổng quan B35 | Số cặp benchmark; 30/11 | 0 | 0 | 0 | PASS; `insufficient_data` |

### Phân bổ · 8 ô số

| Sheet/ô XLSX | Chiều, nhãn, đơn vị và ngày | API | PDF | XLSX | Kết quả |
|---|---|---:|---:|---:|---|
| Theo mã B2/C2 | XYZ; VND / %; 30/11 | 155400000 / 54.55 | 155400000 / 54.55 | 155400000 / 54.55 | PASS |
| Theo ngành B2/C2 | Technology; VND / %; 30/11 | 155400000 / 54.55 | 155400000 / 54.55 | 155400000 / 54.55 | PASS |
| Theo sàn B2/C2 | XNAS; VND / %; 30/11 | 155400000 / 54.55 | 155400000 / 54.55 | 155400000 / 54.55 | PASS |
| Theo tiền tệ B2/C2 | USD; VND / %; 30/11 | 155400000 / 54.55 | 155400000 / 54.55 | 155400000 / 54.55 | PASS |

### Giao dịch · 10 ô số

| Sheet/ô XLSX | Trường và đơn vị | API | PDF | XLSX | Kết quả |
|---|---|---:|---:|---:|---|
| Giao dịch F2/G2/H2 | Nạp 02/11; số tiền/phí/thuế VND | 254000000 / 0 / 0 | 254000000 / 0 / 0 | 254000000 / 0 / 0 | PASS |
| Giao dịch F3/G3/H3 | Đổi VND→USD 02/11; số tiền/phí/thuế VND | 254000000 / 0 / 0 | 254000000 / 0 / 0 | 254000000 / 0 / 0 | PASS |
| Giao dịch D4/E4/G4/H4 | Mua 02/11; số lượng XYZ / USD trên cổ phiếu / phí USD / thuế USD | 50 / 100.00 / 0.00 / 0.00 | 50 / 100.00 / 0 / 0 | 50 / 100 / 0 / 0 | PASS; `amount=null`, ô số tiền để trống đúng API |

Tổng cộng `12 + 8 + 10 = 30` ô số. API volatility và Sharpe là `null`/`insufficient_data` với 19 quan sát; báo cáo giữ “chưa đủ dữ liệu”. Benchmark có 0 cặp (`insufficient_data`); các số liệu không có không bị biến thành 0. Cả hai PDF đủ 2 trang, bảng đọc được, không cắt/chồng; phân bổ và giao dịch ở trang 2.

## Ca FX-3 gốc · thiếu dữ liệu cuối kỳ

Fixture [fx3_nav_fx.json](../../../docs/tv3/v2/fixtures/fx3_nav_fx.json) được giữ nguyên. Cùng kỳ tháng/cơ sở VND và cùng luồng job qua UI. API snapshot đã lược danh tính: [fx3-month-api.json](fx3-month-api.json).

| Trường ngày 30/11 hoặc trong kỳ | API | PDF/XLSX | Kết quả |
|---|---|---|---|
| NAV cuối kỳ | `data_status=missing_fx`, `nav=null` | “chưa đủ dữ liệu” | PASS; giữ null |
| USD/VND cuối kỳ | `missing_fx` có USD/VND 30/11; USD 5.000.00, `amount_base=null` | Tiền mặt quy đổi “chưa đủ dữ liệu: thiếu tỷ giá”; số dư USD 5000 | PASS |
| XYZ cuối kỳ | `missing_prices` có XYZ 30/11; `positions_value=null` | Giá trị vị thế “chưa đủ dữ liệu” | PASS |
| Lãi/lỗ chưa thực hiện | `null` do thiếu giá/FX | “chưa đủ dữ liệu” | PASS |
| TWR tháng | `value=null`, `status=missing_fx` | “chưa đủ dữ liệu” | PASS |
| Dòng tiền ròng | 254000000 VND | 254000000 | PASS |
| Mua XYZ 02/11 | 50 cổ phiếu × 100 USD; phí/thuế 0 | 50 / 100.00 / 0 / 0 | PASS |

### Trạng thái các ô thiếu dữ liệu

Ở cả bốn API allocation (`symbol`, `sector`, `exchange`, `currency`), ngày chốt 30/11 trả `data_status=missing_fx`, `data_reason=missing_fx`, `nav=null`; giá trị và tỷ trọng của vị thế, tiền mặt đều `null`. API nêu thiếu giá XYZ và thiếu tỷ giá USD/VND ngày 30/11. PDF và XLSX giữ nhãn XYZ/Technology/XNYS/USD nhưng để trống ô Giá trị và Tỷ trọng tương ứng; các ô này không bị đổi thành số 0. Phần tổng quan của hai tệp ghi rõ “chưa đủ dữ liệu”. Snapshot đủ bốn phản hồi allocation nằm trong `fx3-month-api.json`.

## Metadata theo quy tắc #86

Mã báo cáo ở [reports.py](../../../backend/app/services/reports.py) tổng hợp nguồn từ valuation đầu kỳ, valuation cuối kỳ và performance: không có nguồn → `không có`; đúng một nguồn → nguồn đó; nhiều nguồn → `mixed`. Dữ liệu mô phỏng là “Có (dữ liệu mô phỏng)” nếu bất kỳ snapshot nào trong ba snapshot có `is_simulated=true`.

| Ca | Snapshot cuối kỳ | Performance tháng | Metadata trong PDF và XLSX | Kết quả |
|---|---|---|---|---|
| FX-3 thiếu dữ liệu | `price_source=null`, `is_simulated=false`, `missing_fx` | `price_source=fixture`, `is_simulated=true` | `Nguồn giá=fixture`; `Dữ liệu mô phỏng=Có (dữ liệu mô phỏng)` | PASS theo quy tắc tổng hợp |
| FX-3 đủ dữ liệu | `price_source=fixture`, `is_simulated=true`, `data_status=ok` | `price_source=fixture`, `is_simulated=true` | `Nguồn giá=fixture`; `Dữ liệu mô phỏng=Có (dữ liệu mô phỏng)` | PASS |

## Job và SHA-256 của các tệp cuối

| Ca/tệp | Job | Trạng thái | Kích thước | API `file_sha256` | SHA-256 tệp tải |
|---|---|---|---:|---|---|
| Thiếu · [PDF](fx3-month-pdf.pdf) | `6997443c-bfcb-4b06-a3ec-b8da63e00a52` | `202 accepted → queued → done` | 50065 bytes | `e4e4df6529e75bae703a5e92bb3891e87b0270a766001975e1b7e2c838c7b45a` | Trùng API |
| Thiếu · [XLSX](fx3-month-xlsx.xlsx) | `cc4dbf46-e83b-45a3-a0f5-5bd9c030304f` | `202 accepted → queued → done` | 8912 bytes | `1e67b39e04f69e1fed1ff07fc6cd483b85d4802997830783c6eb1ec8cdf9ca42` | Trùng API |
| Đủ · [PDF](fx3-full-month-pdf.pdf) | `d095576d-07e4-44bb-99ea-74a22d7d2292` | `202 accepted → queued → done` | 50102 bytes | `ad6b8a505867fe739052503241edbf2aacc35641c67eed27a6c4575537e427e6` | Trùng API |
| Đủ · [XLSX](fx3-full-month-xlsx.xlsx) | `55314342-e703-4029-8bb9-464e6beffc24` | `202 accepted → queued → done` | 9001 bytes | `f80093ac57004a9fc4dc6a31a5c19d6bec8bb79faa0a20a72ed88ac46328fbdc` | Trùng API |

## Lệnh tái lập

```powershell
$env:IPRM_E2E_BASE_URL = 'https://localhost:28843'
$env:IPRM_E2E_V2 = 'on'
$env:IPRM_E2E_PROVISION_VIA = 'host'
$env:IPRM_E2E_COMPOSE_PROJECT = 'iprm-gui5-b4'
$env:IPRM_E2E_COMPOSE_FILE = 'deploy/compose.yaml'
$env:IPRM_AI_PROVIDER = 'stub'
npm run test:e2e -- e2e/v2-b4.e2e.ts
```

Playwright dùng một worker; worker báo cáo thật chạy theo job ID của từng POST. Không ghi thông tin đăng nhập, cookie hoặc CSRF vào tệp bằng chứng. Tám ca B4 cuối cùng PASS; chi tiết phân biệt API thật/phản hồi kiểm soát tại [final-run-log.md](final-run-log.md).
