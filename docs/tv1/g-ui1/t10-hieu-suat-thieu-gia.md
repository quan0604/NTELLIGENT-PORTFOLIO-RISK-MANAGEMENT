# T10 · Hiệu suất Danh mục v2 hiển thị cặp thiếu giá — bàn giao TV1

- Nhánh: `tv1/g-ui1-t10-hieu-suat-thieu-gia`
- SHA nền: `245b54f1c19312a587918915a6a88e1afb7afb5a` (`origin/main` sau fetch)
- SHA head mã nguồn: `a834a64f1fb4aa0a23980e6fb0a9603a47fc158d`
- Phạm vi: `frontend/**` và hồ sơ này trong `docs/tv1/**`. v1 vẫn mặc định; không đổi màn Rủi ro, hợp đồng API
  hay các nhánh #77–#79.

## 1. Thay đổi

`frontend/src/v2/portfolio/sections.tsx`:

- `MissingPrices` nhận `title` và `titleId`, dùng chung cho hai ngữ cảnh.
- **Định giá (Tổng quan):** giữ dữ liệu `valuation.missing_prices`, tiêu đề "Giá thiếu tại ngày chốt",
  ID `v2-valuation-missing-prices-title`.
- **Hiệu suất:** thêm khối từ `performance.missing_prices` của phản hồi kỳ đang xem, tiêu đề
  "Giá thiếu trong kỳ hiệu suất", ID `v2-performance-missing-prices-title`. Khối không render khi
  `missing_prices_total = 0`. TWR `—` và lý do "Thiếu giá đóng cửa để tính kết quả." giữ nguyên.
- Hai khối có tiêu đề và `aria-labelledby` riêng nên cùng xuất hiện vẫn truy cập được độc lập.

Kiểm thử:

- `frontend/src/v2/portfolio/portfolio.test.tsx`: thêm 3 ca — có cặp thiếu giá trong Hiệu suất; danh sách rỗng
  thì không có khối; Định giá và Hiệu suất cùng hiện với ID/tiêu đề riêng và đúng dữ liệu từng phản hồi.
- `frontend/e2e/v2-danh-muc-giu-lua-chon.e2e.ts`: thêm ca T10 dùng fixture v1 (nạp và mua AAPL 2026-10-12),
  đăng nhập API một lần dùng chung với các ca L3; lấy `as_of` từ phản hồi định giá, chọn kỳ Tất cả, kiểm
  request `period=ALL` đúng danh mục và `as_of`, phản hồi `twr.value=null`/`reason=missing_prices` +
  `AAPL · 2026-10-12`, rồi kiểm khối Hiệu suất có TWR `—` kèm lý do và đúng cặp thiếu giá.

## 2. Bằng chứng đỏ → xanh

Stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed demo + `provision-portfolio.py`, project `iprm-t10`.

| Lượt | Nguồn | Lệnh | Kết quả |
| --- | --- | --- | --- |
| Đỏ (trước sửa, `origin/main`) | sections.tsx của `245b54f` | `npx playwright test e2e/v2-danh-muc-giu-lua-chon.e2e.ts -g "T10"` | **1 FAIL**: khối Hiệu suất không có `AAPL · 2026-10-12` |
| Xanh (sau sửa) | head `a834a64` | cùng lệnh | **1/1 PASS** |
| Toàn spec Danh mục | head `a834a64` | `npx playwright test e2e/v2-danh-muc-giu-lua-chon.e2e.ts` | **5/5 PASS** (4 ca giữ T17 + T10) |

## 3. Cổng tĩnh (tại `frontend/`)

| Lệnh | Kết quả |
| --- | --- |
| `npm ci` | exit 0 |
| `npm test` | **192/192 PASS** (17 tệp) |
| `npm run build` | exit 0 |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | 0 URL ngoài tải lúc chạy |
| `npm run test:e2e:typecheck` | exit 0 |

Không có SKIP ở bất kỳ lượt nào. Stack đã được `down -v`, xóa `deploy/.env` tạm và artifact test.

## 4. Bàn giao cho QA_TESTER

- Chạy trên đúng head nhánh (sau commit tài liệu này): dựng stack HTTPS bật `VITE_UI_V2=true`, seed
  `deploy/demo-seed.sh` + `provision-portfolio.py`, đặt `IPRM_E2E_V2=on` và tài khoản admin thử nghiệm.
- Lệnh chính: `npx playwright test e2e/v2-danh-muc-giu-lua-chon.e2e.ts` (kỳ vọng 5/5, riêng T10 có
  `AAPL · 2026-10-12` trong khối "Giá thiếu trong kỳ hiệu suất").
- Các mục chưa kiểm trong lượt này: hồi quy v1 14/14 và các spec v2 khác (L4/L5/L6) không chạy lại vì
  thay đổi chỉ nằm trong `PerformanceSection` và test T10; QA kiểm độc lập khi cắt chuyển.
- Không bật trace/ảnh; log chỉ chứa UUID danh mục tổng hợp, không có cookie/CSRF/mật khẩu/PII.

## 5. Draft PR

- PR mở vào `main`: xem liên kết trong thông báo bàn giao; base `245b54f`, head nhánh sau commit tài liệu.
