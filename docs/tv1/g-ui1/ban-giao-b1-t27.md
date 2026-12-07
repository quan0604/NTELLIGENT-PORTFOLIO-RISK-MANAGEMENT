# B1 · T27 / G-UI2 đa thị trường, đa tiền tệ — bàn giao TV1

- Nhánh: `tv1/g-ui2-da-tien-te`
- SHA nền thực tế sau merge: `81bac9680ea76297bfdf143ca615d42ab2cacde2` (`origin/main`, chứa `id` của GET /assets)
- Merge trên nhánh: `89935ce74603aeef4daeb0292fd6ac034dc938d1`
- SHA head mã nguồn: `5568bbc641e4102ba4285cd9468e49c682cbea1a` (cập nhật lại khi push)
- Phạm vi: `frontend/**` và hồ sơ này trong `docs/tv1/**`. v1 vẫn mặc định; B1 chỉ chạy sau `VITE_UI_V2`.

## 1. Thay đổi

- **Tạo danh mục:** chọn tiền cơ sở USD/VND (mặc định USD), gửi `base_currency`, hiển thị `Danh mục · <tiền>`
  theo phản hồi; VND 0 chữ số lẻ, USD 2 chữ số, luôn có đơn vị.
- **Chọn tài sản:** dùng `id` chuỗi của `GET /api/v1/assets` làm `asset_id` cho `buy`, `sell`,
  `stock_dividend`. Chọn sàn trước, mã sau (`assets.exchange`, ánh xạ tên cũ `NASDAQ→XNAS`, `NYSE Arca→ARCX`);
  đổi sàn xóa mã đã chọn nếu không còn hợp lệ. Vẫn giữ đường v1 `symbol` cho client cũ/danh mục USD một sàn.
- **Giao dịch:** tải `/exchanges`, `/exchanges/{mic}/sessions`, `/fee-schedules`, `/fx-rates`; hiện phiên thiếu,
  phí/thuế dự kiến và trạng thái thiếu biểu phí. Thêm `stock_dividend`, `fx_exchange`; đổi ngoại tệ hiện tiền
  nguồn, tiền đích, tổng ghi nợ `amount + fee`, tỷ giá VND/USD và `fx_to_amount` API trả.
- **Lỗi:** `insufficient_cash` dùng `details[].currency` + `shortfall` tại `field`; `insufficient_quantity`
  theo cổ phần; giữ dấu dòng lịch sử bị ảnh hưởng và CSRF/idempotency của L4.
- **Nắm giữ/định giá/phân bổ:** tiền theo `cash_by_currency`, tổng `cash_total_base`; bảng nắm giữ có sàn,
  tiền, tỷ giá, giá vốn bình quân, chi phí gốc, giá trị quy đổi, lãi do giá, lãi do tỷ giá; `cash_total_base: null`
  hiện — kèm lý do; `missing_fx` hiện cặp tiền/ngày ở ba mục. Phân bổ giữ Sàn/Tiền tệ; T10 vẫn hiện
  `performance.missing_prices`. `price_date` của giá phiên trước vẫn hiển thị trong khối carry-forward (component test).

## 2. Đối chiếu FX đo trên UI/API thật

Stack HTTPS `iprm-b1b`, `VITE_UI_V2=true`, seed demo; fixture nạp bằng `frontend/e2e/provision-b1.py`
(ABC, DIV, XYZ, DUP, giá và tỷ giá). Đơn vị VND trừ khi ghi khác; ngày chốt FX-1/FX-2 `2026-11-04`,
FX-3 D1 `2026-11-02`, D2 `2026-11-03`, D8 `2026-11-11`.

| Hạng mục | Kỳ vọng fixture | API | UI (thao tác form thật) |
|---|---|---|---|
| FX-1 phí mua / phí bán / thuế | 37.500 / 18.000 / 12.000 | 37.500 / 18.000 / 12.000 | Preview form hiện `37.500 VND`, `18.000 VND`, `12.000 VND` trước khi lưu |
| FX-1 cash / giá vốn / realized | 86.932.500 / 15.022.500 / 1.955.000 | khớp | Bảng nắm giữ hiện `86.932.500 VND`, `15.022.500 VND`, `+1.955.000 VND` |
| FX-1 NAV / unrealized | 104.932.500 / 2.977.500 | khớp | Tổng quan hiện `104.932.500 VND`, `+2.977.500 VND` |
| FX-2 cash / basis / realized / NAV | 35.456.250 / 16.024.000 / 1.480.250 / 57.456.250 | khớp | UI hiện đúng bốn giá trị; lịch sử `Cổ tức cổ phiếu · XSTC` |
| FX-2 asset_id | id của DIV/XSTC từ `/assets` | 39 | Payload POST bắt tại trình duyệt mang đúng id đó; holdings tăng 1.000 → 1.250 rồi bán còn 1.000 |
| FX-3 số dư / cash_total_base | 5.000 USD / 129.500.000 VND | khớp | Dòng tiền mặt hiện `5.000,00 USD` và `129.500.000 VND` |
| FX-3 NAV D1 / D2 | 254.000.000 / 271.950.000 | khớp | Date picker 11-03 hiện `271.950.000 VND` |
| FX-3 lãi giá / FX vị thế / FX tiền | 12.950.000 / 2.500.000 / 2.500.000 | khớp | Thẻ Tổng quan hiện `+12.950.000 VND`, hai thẻ `+2.500.000 VND` |
| FX-3 D8 | `missing_fx`, NAV null, USD/VND 11-11 | khớp | Date 11-11 hiện “Thiếu tỷ giá tại ngày chốt”, `USD/VND · 2026-11-11`, NAV — |
| Trùng symbol XNYS/XNAS | hai asset_id khác nhau | id XNYS ≠ XNAS | Payload lần 1/2 mang đúng id từng sàn; lịch sử hiện `DUP · XNYS` và `DUP · XNAS` |

FX-2 dùng `DIV` (XSTC, VND) thay `XYZ` của fixture để không trùng mã `XYZ` (USD) của FX-3; mọi số liệu giữ nguyên
theo lời giải tay. `price_date` union được kiểm bằng component test của `OverviewSection` (giá phiên trước hiện
kèm `price_date`); FX-3 không tạo carry vì XYZ có giá mỗi phiên.

## 3. Cổng và Playwright

| Lệnh | Kết quả |
|---|---|
| `npm ci` | exit 0 |
| `npm test` | **281/281 PASS** (23 tệp) |
| `npm run build` / `build:v2` | exit 0 |
| `npm run check:offline` | 0 URL ngoài tải lúc chạy |
| `npm run test:e2e:typecheck` | exit 0 |

Playwright HTTPS (`VITE_UI_V2=true`, `IPRM_E2E_V2=on`):

- **Bộ v2 hiện có 23 ca**: L3/T10 + L4 **9/9** (L4 4/4, gồm **T07(a)** gửi lại chỉ ghi một lần), L5 **8/8**,
  L6 **3/3** (giữ T10 và F4).
- **4 ca B1 mới**: FX-1, FX-2, FX-3, trùng symbol hai sàn — **4/4 PASS**.
- Tổng v2: **27/27** (chạy nhóm, restart edge giữa nhóm do giới hạn 5 đăng nhập/phút/IP).
- **v1 14/14** trên bản build v1: access 2/2 + portfolio 4/4 + risk 8/8.

Lưu ý dữ liệu: fixture B1 thêm giá 11-xx nên làm “phiên giá mới nhất toàn kho” lệch khỏi 10-23 của bộ v1.
Khi chạy v1 phải dùng stack riêng hoặc xóa giá fixture B1 (`ABC`,`DIV`,`XYZ`) rồi chạy `provision-portfolio.py`;
luợt này đã làm vậy trước khi chạy v1. Lệnh nạp fixture B1 cho QA:

```sh
docker compose -p <project> -f deploy/compose.yaml exec -T backend \
  python - < frontend/e2e/provision-b1.py
# hoặc đặt IPRM_E2E_COMPOSE_PROJECT=<project> IPRM_E2E_PROVISION_VIA=host khi chạy spec
```

## 4. Đồng bộ hợp đồng `id` của GET /assets

- Merge `origin/main` chứa `81bac968` (PR #82, đợt 6): `AssetOut`/schema `Asset` có `id` chuỗi `^[1-9][0-9]{0,17}$`,
  mẫu `listAssets` có `id`, test PG xác nhận hai sàn khác id và ghi đúng tài sản.
- UI đã dùng `id` này; không còn điểm nghẽn `asset_id`. Đường v1 `symbol` giữ nguyên; ca trùng mã trên v1 vẫn 422
  đúng hợp đồng, không đổi v1.
- Không phát hiện lệch request/phản hồi khác trong lượt đo; nếu QA thấy lệch, ghi endpoint/request/response và SHA.

## 5. Chưa kiểm / chờ QA

- Chưa có ca Playwright mobile riêng cho B1 (spec chạy desktop).
- CI không có job Playwright; demo v1 FX-0 67/67 nằm trong job `fx0-demo-flow` — chờ run CI của PR.
- Không bật trace/ảnh; log không chứa cookie/CSRF/mật khẩu; portfolio là dữ liệu tổng hợp.
- QA cần chạy v1 và B1 trên stack/dữ liệu tách biệt như ghi chú mục 3.

## 6. Draft PR

- PR #81 vào `main`; base `81bac96`, head mã nguồn `5568bbc6`, head nhánh sau commit tài liệu này.
- QA_TESTER chạy độc lập trên đúng head, stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed demo
  + `provision-b1.py` (+ `provision-portfolio.py` khi chạy v1).
