# B2 · T30 / G-UI3 nhập sao kê, theo dõi, bộ lọc, so sánh chỉ số — bàn giao TV1

- Nhánh: `tv1/g-ui3-sao-ke-theo-doi`
- SHA nền thực tế: `d57c3e2e516af967e2dace232b3fa6041f7f4113` (`origin/main` sau B1, CI 6/6)
- SHA head mã nguồn: `fbcf972b17ca3619b8f1ede043ec579ebd14943d` (commit code + test; head nhánh sau commit hồ sơ này dài hơn)
- Phạm vi: `frontend/**` và hồ sơ này trong `docs/tv1/**`. v1 vẫn mặc định; bốn màn hình B2 chỉ hiện sau `VITE_UI_V2=true`.

## 1. Thay đổi

### A. Nhập sao kê — `frontend/src/v2/imports/` + `pages/ImportPage.tsx`

- Chọn mẫu từ `GET /import-templates`, chọn tệp theo `file_kind` (CSV/XLSX, tối đa 2 MB).
- Xem trước bằng `POST /portfolios/{id}/imports` dạng `multipart/form-data` với `file` và `template_id`;
  client **không** tự đặt `Content-Type` để trình duyệt gửi kèm boundary. Cookie phiên + `X-CSRF-Token`;
  hành vi JSON của `apiRequest` giữ nguyên (tham số `formData` riêng).
- Hiện `rows_total`, `rows_ok`, `rows_error`; bảng lỗi có **dòng, `external_id` nếu có, trường, lý do, mã lỗi**.
  Bảng dòng mẫu ghi rõ là **mẫu tối đa 5 dòng đầu**, không phải toàn bộ dòng hợp lệ.
- Chọn `valid_only` (mặc định) hoặc `all_or_nothing`; xác nhận gửi `ImportBatch.id` làm `batch_id` tới
  `POST /portfolios/{id}/imports/{batch_id}/commit`. Nút bị khóa khi đang gửi; kết quả ghi hiện
  `created`, `existing`, `reimport_new`, `final_cash`.
- Sau khi ghi, tự tải lại `GET /portfolios/{id}/imports`. Đổi danh mục thì `ImportView` remount theo `key` và
  `AbortController` hủy yêu cầu cũ; số thứ tự phản hồi chặn phản hồi đến muộn.
- 403 `forbidden` (danh mục giấy), 404 `not_found`, 413, 422, 429 có câu UI riêng kèm mã lỗi.

### B. Danh sách theo dõi — `frontend/src/v2/watchlist/` + `pages/WatchlistPage.tsx`

- Tạo/sửa/xóa qua `/watchlists`, `/watchlists/{id}`; thêm/bỏ mã qua `/watchlists/{id}/items` bằng `asset_id`.
- Chọn sàn trước, chọn mã sau; nhãn option có `MÃ · SÀN · loại` để phân biệt mã trùng.
- Bảng giá từ `/watchlists/{id}/quotes`: `as_of`, giá kèm tiền, thay đổi, nguồn, nhãn mô phỏng.
  Mã không có quote/close hiện `—` và trạng thái **Thiếu giá**.
- Mỗi phản hồi quote chỉ được nhận nếu `watchlistId` còn khớp danh sách đang chọn (`quotesAfterFetch`),
  nên phản hồi cũ không ghi đè dữ liệu danh sách mới.

### C. Bộ lọc mã — `frontend/src/v2/screener/` + `pages/ScreenerPage.tsx`

- Gọi `/screener` với đúng `exchange`, `asset_type`, `sector`, `price_min`, `price_max`, `change_days`,
  `change_min`, `change_max`, `page`, `page_size`. Ô số nhận `10.000`/`1,5` rồi chuẩn hóa về tham số API.
- Áp dụng bộ lọc luôn đưa về trang đầu; phân trang trước/sau; bảng có giá, tiền, thay đổi, ngày chốt.
- Không có cột điểm hay khuyến nghị; có trạng thái tải/rỗng/lỗi 422 theo trường.

### D. So sánh chỉ số — `frontend/src/v2/benchmark/` + `pages/BenchmarkPage.tsx`

- Danh sách từ `/benchmarks`; chọn `code`, `period` (1M/3M/6M/YTD/1Y/ALL) và `as_of`, gọi
  `GET /portfolios/{id}/benchmark`.
- Biểu đồ SVG nội tuyến hai chuỗi `portfolio_index` / `benchmark_index` trên cùng trục thời gian (không thư viện),
  kèm bảng dữ liệu thay thế cho trình đọc màn hình.
- Thẻ: số cặp, beta, alpha, sai số theo dõi, tỷ lệ thông tin, lợi suất vượt, TWR hai bên.
  `beta`/`IR` hai chữ số lẻ; **alpha quy đổi ×100 đúng một lần, hai chữ số lẻ** (`0,50%`);
  lợi suất vượt giữ 4 chữ số lẻ để không mất giá trị nhỏ.
- Giá trị `null` hiện `—` kèm **`*_reason` của chính chỉ số đó** (`zero_variance`, `insufficient_observations`,
  `missing_prices`…). Ghi chú tiền tệ theo `converted_currency`/`base_currency`; nhãn **Dữ liệu mô phỏng**
  theo `is_simulated`.

### Điều hướng

`App.tsx` thêm bốn mục `slice: "B2"`: Nhập sao kê, Danh sách theo dõi, Bộ lọc mã, So sánh chỉ số; trang Danh mục
của B1 không bị sửa nội dung. Bốn icon mới là SVG nội tuyến.

## 2. Đối chiếu FX-4 trên stack HTTPS thật

Stack `iprm-b2`, `VITE_UI_V2=true`, `https://localhost:8448`, seed demo + `frontend/e2e/provision-b2.py`.
Ca Playwright: `e2e/v2-sao-ke-theo-doi.e2e.ts` → **PASS**.

| Hạng mục | Fixture / API | UI (thao tác form thật) |
|---|---|---|
| Tải tệp | `POST /portfolios/{id}/imports`, `Content-Type: multipart/form-data; boundary=…` | Chọn `fx4_import.csv`, bấm **Xem trước tệp** |
| Tổng/hợp lệ/lỗi | `202` với `rows_total=30`, `rows_ok=25`, `rows_error=5` | Hiện **30 / 25 / 5** |
| 5 dòng lỗi | `E026 non_trading_session`, `E027 unknown_symbol`, `E028 insufficient_quantity`, `E029 invalid_quantity`, `D001 duplicate_external_id` | Bảng lỗi đúng dòng 26–30, đúng `external_id`, trường và lý do |
| Dòng mẫu | `sample` tối đa 5 dòng | Có nhãn “Mẫu tối đa 5 dòng đầu…” |
| Ghi `valid_only` | `created=25`, `existing=0`, `reimport_new=0`, `final_cash=500068580` | “Đã ghi 25 dòng mới… Tiền mặt cuối: 500.068.580 VND” |
| Nhập lại cùng tệp | `created=0`, `existing=25`, `reimport_new=0` | “Đã ghi 0 dòng mới, 25 dòng đã có… tạo 0 dòng mới”; lịch sử 2 lô |
| Danh mục giấy | Commit trả `403 forbidden` | Alert “Danh mục giấy của nhóm không nhận ghi sao kê… (403 forbidden)” |

Lịch sử sau ghi: `GET /portfolios/{id}/imports` trả lô `committed` với `30/25/5`, khớp bảng UI.

## 3. Đối chiếu FX-5 trên stack HTTPS thật

Danh mục USD đúng FX-5 (nạp 1000, mua 1 `BMKFX5` giá 1000 ngày gốc); ba giai đoạn `provision-b2.py`:
`main`, `flat`, `short`. Ca Playwright đối chiếu cả API lẫn UI.

| Ca | API | UI |
|---|---|---|
| Chuẩn | `beta=1.20000000`, `alpha=0.00504000`, `observations=25`, `status=ok`, `converted_currency=null`, `is_simulated=true` | Beta **1,20**; Alpha **0,50%**; TE **3,55%**; IR **0,14**; ghi chú “cùng tiền cơ sở USD”; nhãn **Dữ liệu mô phỏng**; biểu đồ 2 chuỗi, 25 điểm |
| Chỉ số phẳng | `beta=null`, `beta_reason=zero_variance`, `observations=25`, `status=ok` | Beta **—** kèm “Chỉ số phẳng: phương sai bằng 0…”; TE **19,12%**; không báo thiếu cặp |
| 19 cặp | `observations=19`, `status=insufficient_data`, `beta_reason=insufficient_observations` | Notice “Chưa đủ 20 cặp quan sát (hiện có 19 cặp)”; beta và alpha **—** kèm “cần tối thiểu 20 cặp” |

Ghi chú quy đổi: khi `converted_currency` khác `null`, UI ghi “Chỉ số niêm yết bằng …; số liệu đã quy đổi về …
theo tỷ giá từng ngày.” Ca FX-5 trên stack có `null` nên hiện “cùng tiền cơ sở USD”.

## 4. Cổng và Playwright

| Lệnh | Kết quả |
|---|---|
| `npm ci` | exit 0 |
| `npm test` | **315/315 PASS** (28 tệp; nền 281 + B2 34) |
| `npm run build` | exit 0 |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | **0** URL ngoài tải lúc chạy |
| `npm run test:e2e:typecheck` | exit 0 |
| `npx playwright test --list` | v1 **14** ca / v2 **32** ca |
| Playwright v2 B2 (`v2-sao-ke-theo-doi`) | **5/5 PASS** |
| Playwright v2 hiện có (27 ca) | **27/27 PASS** — 16 (B1 + L4) + 8 (L5) + 3 (L6) |
| Playwright v1 (14 ca) | **14/14 PASS** — access 2 + portfolio 4 + risk 4+4 |

Điều kiện chạy: stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, `IPRM_E2E_ADMIN_EMAIL/PASSWORD`,
`IPRM_E2E_COMPOSE_PROJECT=iprm-b2`, `IPRM_E2E_PROVISION_VIA=host`. Do Nginx giới hạn 5 lần đăng nhập/phút/IP,
lượt chạy chia nhóm và restart `edge` giữa nhóm (giống ghi chú B1). Root và cookie/CSRF/mật khẩu không ghi log.

v1 chạy trên **stack riêng** `iprm-b2-v1` (`VITE_UI_V2=false`, cổng 8449, subnet 10.198.0.0/24) với
`demo-seed.sh` + `frontend/e2e/provision-portfolio.py`, không dùng dữ liệu B2 (B2 thêm giá 11-xx làm lệch
“phiên giá mới nhất toàn kho” của bộ v1).

## 5. Lệch/khác hợp đồng ghi nhận (không chặn)

Các trường thêm nằm trong schema có `additionalProperties: true`, nhưng chưa có trong `properties` OpenAPI.
Ghi để TV2 cập nhật tài liệu, không phải lỗi runtime:

| Endpoint | Trường runtime thêm | UI dùng |
|---|---|---|
| `GET /api/v1/watchlists/{id}/quotes` (`Quote`) | `currency` | Đơn vị tiền của giá |
| `GET /api/v1/watchlists` (`WatchlistItem`) | `exchange` | Phân biệt mã trùng sàn, hiện sàn |
| `GET /api/v1/screener` (`ScreenerItem`) | `as_of`, `price_source`, `is_simulated` | Cột ngày chốt |

Không phát hiện trường bắt buộc bị thiếu hay sai kiểu so với OpenAPI trong các luồng B2. `ImportBatch.errors`
của engine có `message` trùng `code`; UI tự diễn giải mã lỗi sang tiếng Việt và vẫn hiện `code`.

## 6. Chưa kiểm / chờ QA

- 404 “danh mục ngoài quyền” của luồng nhập: đã có câu UI theo mã lỗi và unit test, **chưa có ca trình duyệt**
  vì shell tự chọn danh mục đầu tiên khi `?p=` không thuộc danh sách; QA có thể dựng danh mục người khác để kiểm.
- `all_or_nothing` có dòng lỗi (200 `status=failed`) đã hiện danh sách lỗi nhưng chưa có ca Playwright riêng.
- Chưa có ca mobile riêng cho bốn màn B2; spec chạy desktop Chrome 1280×720.
- Không bật `IPRM_E2E_CAPTURE`/trace; bằng chứng là kết quả Playwright (mục 4) và test thành phần
  ([bang-chung-test-thanh-phan.md](bang-chung-test-thanh-phan.md)).
- CI không có job Playwright; chờ CI 6/6 của PR như B1.

## 7. Draft PR

- Base `main` tại `d57c3e2e516af967e2dace232b3fa6041f7f4113`; head mã nguồn `fbcf972b17ca3619b8f1ede043ec579ebd14943d`;
  head nhánh sau commit hồ sơ này được báo ở PR/phiếu bàn giao.
- QA_TESTER chạy độc lập trên đúng head với stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed demo +
  `frontend/e2e/provision-b2.py` (và stack v1 riêng để chạy 14 ca hồi quy).
