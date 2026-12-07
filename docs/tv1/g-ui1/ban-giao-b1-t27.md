# B1 · T27 / G-UI2 đa thị trường, đa tiền tệ — bàn giao TV1

- Nhánh: `tv1/g-ui2-da-tien-te`
- SHA nền: `e8daa3ea653f335f31e3f2ac87bc5c51317f7d9f` (`origin/main`, merge PR #80)
- SHA head mã nguồn: `65010b964baa13a2fd69897f0af47529709c5ffa`
- Phạm vi: `frontend/**` và hồ sơ này trong `docs/tv1/**`. v1 vẫn mặc định; B1 chỉ chạy sau `VITE_UI_V2`.

## 1. Thay đổi

- **Tạo danh mục:** form v2 có tiền cơ sở USD/VND (mặc định USD), gửi `base_currency`; màn Danh mục hiển thị
  `Danh mục · <tiền>` từ phản hồi API. VND định dạng 0 chữ số lẻ, USD 2 chữ số, mọi số tiền có đơn vị.
- **Giao dịch:** chọn sàn trước, mã sau (lọc client-side theo `assets.exchange`, ánh xạ tên cũ `NASDAQ→XNAS`,
  `NYSE Arca→ARCX` vì `GET /assets` chỉ có `q`/`asset_type`). Tải `/exchanges`,
  `/exchanges/{mic}/sessions`, `/fee-schedules`, `/fx-rates`; hiện phiên thiếu, phí/thuế dự kiến theo biểu phí
  hiệu lực và trạng thái thiếu biểu phí. Thêm `stock_dividend` và `fx_exchange`; đổi ngoại tệ hiện tiền nguồn,
  tiền đích, tổng ghi nợ `amount + fee`, tỷ giá VND/USD và `fx_to_amount` sau khi API trả.
- **Payload:** gửi `asset_id` khi tài sản có định danh; giữ đường v1 `symbol` cho danh mục USD một sàn; chặn
  đường v1 nếu danh mục/asset không phải USD. CSRF, khóa idempotency và bản chụp payload của L4 giữ nguyên.
- **Lỗi:** `insufficient_cash` dùng `details[].currency` + `shortfall` để hiện đúng VND/USD tại `field`;
  `insufficient_quantity` theo cổ phần; dòng lịch sử bị ảnh hưởng giữ như L4.
- **Nắm giữ/định giá/phân bổ:** bảng nắm giữ có sàn, tiền niêm yết, tỷ giá, giá trị quy đổi, lãi do giá, lãi do
  tỷ giá; tiền mặt tách theo `cash_by_currency` + `cash_total_base`; `cash_total_base: null` hiện — kèm lý do.
  Khối `missing_fx` hiện cặp tiền/ngày ở Định giá, Nắm giữ và Phân bổ, tách khỏi thiếu giá chứng khoán.
  Phân bổ giữ bộ chọn Sàn/Tiền tệ và tiền mặt ở mục riêng. T10 trong Hiệu suất vẫn hiện `performance.missing_prices`.

## 2. Đối chiếu FX-1 / FX-3 (và FX-2 cho stock dividend)

Đo trên stack HTTPS `iprm-b1` (`VITE_UI_V2=true`, seed demo; bổ sung đúng dòng giá fixture FX-1/FX-2/FX-3 vào DB
thử nghiệm). Đơn vị: VND trừ khi ghi khác.

| Hạng mục | Kỳ vọng fixture | API trên stack | UI |
|---|---|---|---|
| FX-1 cash | 86.932.500 | **86.932.500** | Component test FX-1 hiện `86.932.500 VND` |
| FX-1 qty / giá vốn | 600 / 15.022.500 | **600 / 15.022.500** | Hiện 600 và 15.022.500 VND (giá vốn đơn vị 25.037,50) |
| FX-1 realized | 1.955.000 | **1.955.000** | Component test hiện `1.955.000 VND` |
| FX-1 phí / thuế | 55.500 / 12.000 | Engine: 37.500 + 18.000 phí, 12.000 thuế | Preview form: phí mua 37.500, phí bán 18.000, thuế bán 12.000 VND |
| FX-1 NAV / unrealized (11-04) | 104.932.500 / 2.977.500 | **104.932.500 / 2.977.500** | Component test hiện `2.977.500 VND` |
| FX-3 NAV D1 / D2 | 254.000.000 / 271.950.000 | **254.000.000 / 271.950.000** | Component test hiện đúng NAV/cash quy đổi; live UI hiện tiền theo đồng tiền |
| FX-3 lãi giá / lãi FX vị thế / lãi FX tiền | 12.950.000 / 2.500.000 / 2.500.000 | **12.950.000 / 2.500.000 / 2.500.000** | Component test hiện `12.950.000 VND`, `2.500.000 VND`; live UI có cột “Lãi do giá”/“Lãi do tỷ giá” |
| FX-3 D8 11-11 | `missing_fx`, NAV null, cặp USD/VND 11-11 | **`missing_fx`, nav null, `[{USD,VND,2026-11-11}]`** | Component test hiện “Thiếu tỷ giá tại ngày chốt”, `USD/VND · 2026-11-11`, — |
| FX-2 stock dividend | basis 16.024.000; cash 35.456.250; realized 1.480.250; NAV 57.456.250 | **16.024.000; 35.456.250; 1.480.250; 57.456.250**; lịch sử `stock_dividend · XSTC` | Form có loại “Cổ tức cổ phiếu”, payload unit test gửi `asset_id` + quantity; live UI chờ asset_id (mục 5) |

Ngày chốt FX-1/FX-2: `2026-11-04`; FX-3: D1 `2026-11-02`, D2 `2026-11-03`, D8 `2026-11-11`.
Checkout live UI cho FX-3 dùng danh mục seed “Danh mục đa tiền mẫu 2026”; E2E B1 ghi thật một giao dịch
`fx_exchange` VND→USD qua form và kiểm lịch sử/nắm giữ hiển thị `25.400.000 VND → 1.000,00 USD`.

## 3. Cổng và Playwright

| Lệnh | Kết quả |
|---|---|
| `npm ci` | exit 0 |
| `npm test` | **278/278 PASS** (23 tệp) |
| `npm run build` / `build:v2` | exit 0 |
| `npm run check:offline` | 0 URL ngoài tải lúc chạy |
| `npm run test:e2e:typecheck` | exit 0 |

Playwright HTTPS (`VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed + provision portfolio/risk):

- B1 `v2-da-tien-te.e2e.ts`: **3/3 PASS** — tạo danh mục VND; nạp + đổi ngoại tệ qua form, lịch sử/nắm giữ;
  chọn sàn + lọc mã + phí/thuế dự kiến; danh mục đa tiền seed hiện tiền theo đồng tiền, lãi giá/lãi FX và
  phân bổ Sàn/Tiền tệ.
- Hồi quy v2: L3/T10 + B1 **8/8**, L5 **8/8**, L6 **3/3** = **19/19** (chạy nhóm, restart edge giữa nhóm do
  giới hạn 5 đăng nhập/phút/IP).
- Hồi quy v1 trên bản build v1: access 2/2 + portfolio 4/4 + risk 8/8 = **14/14**.

## 4. Điểm nghẽn hợp đồng cần Leader chuyển DO/TV2

- **Endpoint/trường:** `GET /api/v1/assets` → `components.schemas.Asset` (và `AssetOut` runtime) **không trả `id`**;
  nhưng `TransactionCreateV2` bắt buộc `asset_id` cho `buy`, `sell`, `stock_dividend`
  (`docs/hop-dong/openapi.yaml`, `TransactionCreateV2.asset_id = string`).
- **Hệ quả UI:** không thể lấy `asset_id` cho form từ API. B1 đã hỗ trợ `Asset.id` nếu API bổ sung và gửi
  `asset_id`; hiện chỉ ghi được:
  - `fx_exchange` (không cần asset_id) — đã E2E;
  - mua/bán USD một sàn qua đường v1 `symbol` (tương thích L4).
  - Chưa ghi được qua UI: mua/bán trên danh mục VND, `stock_dividend`, và ca cùng mã hai sàn (cần `asset_id`).
- **Bằng chứng API độc lập:** cùng payload v2 với `asset_id` lấy từ DB thử nghiệm cho FX-1/FX-2 khớp fixture
  (bảng mục 2), nên phần engine/hợp đồng đúng; chỉ thiếu trường `id` ở endpoint assets để UI nối.
- **Đề nghị:** TV2/DO bổ sung `id` vào `AssetOut`/`Asset` (và mô tả OpenAPI), hoặc cho phép `symbol+exchange`
  trong TransactionCreateV2. Sau đó UI hiện có tự gửi `asset_id` không cần sửa thêm.

## 5. Chưa kiểm / chờ QA

- Chưa có E2E live UI cho FX-1/FX-2 do điểm nghẽn `asset_id`; đã có component test đúng giá trị và API evidence.
- Chưa có ca cùng mã trên hai sàn vì seed chưa có hai asset cùng symbol khác sàn và API thiếu `id`.
- Chưa chạy trên mobile riêng cho B1 (CSS dùng lưới hiện có; spec chạy desktop).
- CI: chưa có job Playwright; demo v1 FX-0 67/67 chạy trong job `fx0-demo-flow` của CI — chờ kết quả run trên PR.
- Không bật trace/ảnh; log không chứa cookie/CSRF/mật khẩu; dữ liệu portfolio là tổng hợp.

## 6. Draft PR

- Mở vào `main`; base `e8daa3e`, head mã nguồn `65010b96`, head nhánh sau commit tài liệu này.
- QA_TESTER chạy độc lập trên đúng head, stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed demo.
