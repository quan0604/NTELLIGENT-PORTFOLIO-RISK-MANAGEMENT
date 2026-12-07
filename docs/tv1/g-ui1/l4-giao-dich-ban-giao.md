# L4 · Giao dịch sổ thật trên khung v2 — hồ sơ bàn giao TV1-A1

**Nhánh:** `tv1/g-ui1-giao-dich-l4` · **Nền (base):** `245b54f1c19312a587918915a6a88e1afb7afb5a` (merge PR #50, CI 6/6 xanh, FX-0 67/67)
**Phạm vi thay đổi:** chỉ `frontend/**` và hồ sơ `docs/tv1/**`. Luồng v1 giữ nguyên; L4 nằm sau cờ `VITE_UI_V2`.

## 1. Mục tiêu

Đưa luồng **nạp tiền, mua, bán, rút tiền** và **lịch sử** của v1 vào mục Giao dịch của v2, giữ cùng quy tắc ghi sổ và hành vi gửi lại. Chọn sàn nâng cao, cổ tức cổ phiếu và đổi ngoại tệ thuộc B1/T27 — không nằm trong lát này.

## 2. Tệp thay đổi

| Tệp | Nội dung |
|---|---|
| `frontend/src/v2/App.tsx` | Tuyến `#/giao-dich` dùng `TransactionsPage` thay `PendingPage`; truyền danh mục, phiên và `onWritten` (gọi `portfolios.retry`). |
| `frontend/src/v2/pages/TransactionsPage.tsx` | Trang L4: dùng chung danh sách/ô chọn danh mục và `csrfToken` của khung v2; `key` theo mã danh mục để đổi danh mục là remount. |
| `frontend/src/v2/transactions/TransactionsView.tsx` | Tải trang lịch sử + số dư, mở form, ghi rồi tải lại; giữ view khi danh sách danh mục đang refresh. |
| `frontend/src/v2/transactions/TransactionForm.tsx` | Form nạp/mua/bán/rút: tái dùng `getAssets`, `createTransaction`, payload/kiểm dữ liệu/khóa idempotency của v1; 409 và `non_trading_session` có câu UI riêng. |
| `frontend/src/v2/transactions/History.tsx` | Lịch sử phân trang `limit`/`offset`, hiển thị vi-VN theo đồng tiền danh mục, đánh dấu dòng bị ảnh hưởng/sau ngày chốt. |
| `frontend/src/v2/transactions/ledger.ts` | `loadLedgerPage` (GET transactions + holdings), `lastPageIndex`, `clampPage`, `pageWindow`. |
| `frontend/src/v2/transactions/errors.ts` | Ánh xạ lỗi → ô nhập; câu riêng cho `non_trading_session`, `in_future`, `insufficient_cash/quantity`. |
| `frontend/src/v2/transactions/transactions.css` | Kiểu L4, chỉ dùng token của `tokens.css`. |
| `frontend/src/v2/transactions/transactions.test.tsx` | 12 test L4 (ledger, lỗi, định dạng, lịch sử, form, gửi lại). |
| `frontend/e2e/v2-giao-dich-l4.e2e.ts` | 4 ca Playwright v2: T17-13a/d/e, T07(a), T07(b), bổ sung (rút, 409, phân trang, đổi danh mục). |

## 3. Hành vi chính

- **Tái dùng v1:** `getAssets`, `createTransaction`, `buildTransactionPayload`, `validateTransactionDraft`, `createIdempotencyKey`, `snapshotTransactionSubmission`, `sortTransactions`, `formatShortfall`, `transactionIssueMatches` — cùng quy tắc ghi sổ và khóa gửi lại.
- **Gửi lại (T07a):** khi API đã ghi nhưng trình duyệt mất phản hồi, form giữ nguyên khóa + nội dung; người dùng tải lại sổ, xác nhận, rồi gửi lại đúng yêu cầu. API trả `Idempotent-Replayed: true`; lịch sử chỉ tăng một giao dịch và số dư chỉ đổi một lần.
- **Lỗi:** 409 `insufficient_cash/quantity` gắn câu UI riêng vào đúng ô `field` của API, kèm số còn thiếu và đánh dấu dòng bị ảnh hưởng; 422 `non_trading_session` báo riêng tại ô ngày.
- **Tải lại sau ghi:** tải lại lịch sử + số dư, nhảy tới trang chứa giao dịch mới; gọi `portfolios.retry` để màn Danh mục cập nhật `transaction_count`. `TransactionsPage` giữ view khi danh sách danh mục đang refresh để thông báo thành công không bị mất.
- **Phân trang:** `GET /portfolios/{id}/transactions?limit=20&offset=…`, giữ thứ tự hợp đồng (`trade_date` rồi `sequence`, tăng dần); trang trống, chuyển trang, đổi danh mục đều trả về trang đầu.

## 4. Kiểm đã chạy

Chạy trong `frontend/` trên nhánh này.

| Lệnh | Kết quả | Exit |
|---|---|---|
| `npm ci` | cài 75 gói, 0 lỗ hổng | 0 |
| `npm test` | **202 PASS / 0 FAIL / 0 SKIP** (18 tệp; gồm 12 test L4 mới) | 0 |
| `npm run build` | tsc + vite v1 | 0 |
| `npm run build:v2` | tsc + vite v2 (`dist-v2`) | 0 |
| `npm run test:e2e:typecheck` | tsc `tsconfig.e2e.json` (gồm tệp v2 mới) | 0 |
| `npm run check:offline` | 0 tham chiếu URL ngoài trong HTML/CSS | 0 |

**Chọn đúng bộ ca (Playwright `--list`):**
- Cờ tắt (mặc định): **14 ca** trong 3 tệp (`access` 2, `portfolio` 4, `risk` 8) — khớp bộ v1.
- `IPRM_E2E_V2=on`: **8 ca** trong 2 tệp (`v2-danh-muc-giu-lua-chon` 4 + `v2-giao-dich-l4` 4).

**Smoke runtime thật (Chromium, Vite v2 + API mock, đã xoá script sau khi chạy):**
- Luồng chính: tuyến `#/giao-dich?p=`, lịch sử 2 dòng, số dư 498,00 USD; form có đúng 4 loại + nạp được mã tài sản; ghi nạp tiền → tải lại lịch sử/số dư; đổi danh mục → lịch sử trống trỏ đúng danh mục; **không lỗi console/runtime**.
- Gửi lại: mất phản hồi (`ERR_CONNECTION_RESET` cố ý) → tải lại sổ thấy 1 giao dịch → gửi lại cùng khóa → 1 dòng, không tạo trùng.

## 5. Chưa kiểm và lý do

- **Playwright v1 (14 ca) và v2 (8 ca) trên stack thật: CHƯA chạy.** Máy này không có Docker daemon (`docker info` lỗi; daemon DOWN) nên không dựng được stack HTTPS của `deploy/compose.yaml`. Ngoài ra `ci.yml` hiện **không có job Playwright** (chỉ chạy `test:e2e:typecheck`).
- Hệ quả: các ca e2e mới đã qua typecheck và đã được kiểm bằng smoke runtime có mock, nhưng **chưa chứng minh trên backend thật** (fixture DB, CSRF, XNYS, idempotency thật).

### Lệnh cần chạy trên stack bật `VITE_UI_V2=true`

```sh
# Từ deploy/ (cần Docker daemon):
sh gen-secrets.sh
VITE_UI_V2=true docker compose -p iprm-l4 -f compose.yaml build
VITE_UI_V2=true docker compose -p iprm-l4 -f compose.yaml up -d --wait
ADMIN_PASSWORD=... sh demo-seed.sh -p iprm-l4 admin@example.com

# Vòng hồi quy v1 (14 ca) TRÊN STACK CỜ TẮT (build lại không đặt VITE_UI_V2):
cd ../frontend
IPRM_E2E_BASE_URL=https://localhost:8443 npx playwright test          # 14 ca

# Vòng L4 v2 (8 ca) trên stack bật VITE_UI_V2:
IPRM_E2E_BASE_URL=https://localhost:8443 \
IPRM_E2E_V2=on \
IPRM_E2E_ADMIN_EMAIL=admin@example.com IPRM_E2E_ADMIN_PASSWORD=... \
  npx playwright test                                                  # 8 ca
```

- **Fixture:** `demo-seed.sh` (seed sẵn mã AAPL, phiên XNYS 2026-10-13…16, ngày nghỉ 2026-10-17); e2e L4 tự tạo danh mục USD và giao dịch qua API rồi thao tác trên UI.
- **SHA cần chạy:** head của PR cho nhánh `tv1/g-ui1-giao-dich-l4` (xem mục 6). Mã thay đổi so với base `245b54f`.

## 6. Bàn giao

- Mở PR riêng cho TV1-A1 (nhánh → `main`, base `245b54f`). Head SHA ghi trong PR và báo Leader.
- QA_TESTER độc lập kiểm trên **đúng SHA head đã chốt** (không kiểm trên nhánh đang trôi).
- Các mục **chưa kiểm** ở mục 5 phải được chạy trước khi coi L4 đạt điều kiện cắt chuyển.

## 7. Sửa F1/F2 theo QA lượt 1–2

- **F1:** dòng AAPL trong "Nắm giữ" của ca T17-13a/d/e đổi kỳ vọng thành `100,40 USD` (giá vốn bình quân
  `(5×100 + 2)/5`), khớp fixture, `holdings.average_cost` và kỳ vọng `100,40 USD` của v1.
- **F2:** bốn assertion cảnh báo form dùng `page.locator('div.v2-notice[role="alert"]')`, tách khỏi
  `span.v2-field-error`; ca 422 `non_trading_session` và 409 thiếu tiền mặt vẫn kiểm cả thông báo form lẫn
  `aria-invalid`/câu lỗi đúng ô.
- Giữ nguyên T07(a): mất phản hồi sau 201, khóa gửi lại, gửi lại đúng khóa + payload, `Idempotent-Replayed: true`,
  cùng id, lịch sử `total=1`; số dư chỉ đổi một lần.

Kết quả trên head sửa (stack HTTPS `VITE_UI_V2=true`, seed + provision portfolio/risk):

| Lệnh | Kết quả |
| --- | --- |
| `npm ci` / `npm test` | exit 0 · 202/202 PASS (18 tệp) |
| `npm run build` / `build:v2` | exit 0 |
| `npm run check:offline` / `test:e2e:typecheck` | exit 0 |
| `npx playwright test e2e/v2-danh-muc-giu-lua-chon.e2e.ts e2e/v2-giao-dich-l4.e2e.ts` | **8/8 PASS** (L4 4/4 gồm T07(a), L3 4/4) |

Head mã nguồn đã push: `eaa6e0d1d07beaa96c089538def244c0975dca27`; commit cập nhật tài liệu này nằm ngay sau đó
trên cùng nhánh. QA chạy lại trên head nhánh mới nhất.
