# Biên bản QA độc lập · G-UI1 L4–L6 (TV1)

- Người kiểm: QA_TESTER độc lập (TV1), một phiên QA.
- Repo: `quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT`.
- Ngày kiểm: 2026-12-07 (giờ máy QA).
- Phạm vi: PR #77 (L4), #78 (L5), #79 (L6) và cây ghép L4–L6.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium).
- Stack: HTTPS `https://localhost:8443` dựng từ `deploy/compose.yaml` của từng ứng viên, dữ liệu seed thật (`deploy/demo-seed.sh`) + hai script provision chính thức (`frontend/e2e/provision-portfolio.py`, `provision-risk.py`). Không dùng API giả lập ở bất kỳ ca Playwright nào.
- Nguyên tắc: mỗi ứng viên kiểm trên worktree QA riêng, checkout đúng SHA head đã chốt; nhánh PR không bị sửa. Quyết định merge thuộc Leader.

## 0. Bảng verdict tổng

| Hạng mục | Head hoặc tree đã kiểm | CI chuẩn | E2E v1 | E2E v2 | Verdict và liên kết bằng chứng |
|---|---|---|---|---|---|
| L4 · #77 | `8831d1df000eb6d14331b9f12604ae14d5c42578` · tree `6c51d7d19655423c2d21c17304ee96f96185aae3` | PASS 6/6 (run [47746481041](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47746481041)) | PASS 14/14 | **FAIL** · L3 4/4, L4 1/4 (3 ca lỗi chính spec; sản phẩm đúng khi sửa cục bộ spec: 4/4) | **FAIL** — trả tác giả sửa spec (F1, F2). Bằng chứng: [`bang-chung/pr77-*.log`](bang-chung/), [`spec/v2-qa-giao-dich-l4-patched.e2e.ts`](spec/v2-qa-giao-dich-l4-patched.e2e.ts) |
| L5 · #78 | `5351b4935c80fe91fac77d2d9ac516348106d135` · tree `57e4bf6014cb5f212882ce0372dc01ac83fe169c` | PASS 6/6 (run [47748033035](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47748033035)) | PASS 14/14 (tiền kiểm) | PASS 12/12 (tiền kiểm: L3 4/4 + L5 8/8) | **FAIL** — thiếu kiểm hợp đồng v1 `RiskContent` (F3); chưa chốt đạt. Fixture khôi phục đã xác minh 26/26. Bằng chứng: [`bang-chung/pr78-*.log`](bang-chung/), [`spec/risk-contract-v1-restored.test.tsx`](spec/risk-contract-v1-restored.test.tsx) |
| L6 · #79 | `fad04a9688aa1fe65609f6a42984a359573231bd` · tree `0538a8db2ac7f2b77c8b8c81961eae1ab46c3d70` | PASS 6/6 (run [47749310330](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47749310330)) | PASS 14/14 | PASS 6/6 (L6 2/2 + L3 4/4) + test thành phần 29/29 | **PASS** các mục nghiệm thu L6; kèm phát hiện F4 (trạng thái URL còn sót sau đăng xuất → đăng nhập tài khoản khác) cần Leader quyết định. Bằng chứng: [`bang-chung/pr79-*.log`](bang-chung/), [`bang-chung/integ-v2-crossroute.log`](bang-chung/integ-v2-crossroute.log) |
| Cây ghép L4–L6 | merge tạm commit `f7b9b69ab9f3dd81e7b1fa8e53702a0d867736d9` · tree `92022059a8c1702a040687df0a2cc1cadd4bf916` (nền `245b54f1…`) | CHƯA KIỂM trên CI (cây cục bộ, chưa push); tương đương job Frontend chạy cục bộ: 233/233 test, build v1/v2, offline, typecheck đều đạt | PASS 14/14 | **FAIL** 15/18 official (không có hồi quy mới: đúng 3 ca lỗi spec kế thừa #77; L3 4/4, L5 8/8, L6 2/2) + liên tuyến: lõi PASS, còn F4 | **FAIL** — chờ sửa F1/F2 (#77), F3 (#78) và quyết định F4. Bằng chứng: [`bang-chung/integ-*.log`](bang-chung/) |

Ghi chú: cột `E2E v2` của #77/#78 là kết quả chạy **official spec** trên head tương ứng; #78 chưa có head sửa nên mới là tiền kiểm.

## 1. Mốc kiểm và cách xác minh

### 1.1 Mốc SHA

| Ứng viên | Nền | Head PR | Checkout thực tế | Tree | Ghi chú |
|---|---|---|---|---|---|
| #77 | `245b54f1c19312a587918915a6a88e1afb7afb5a` | `8831d1df000eb6d14331b9f12604ae14d5c42578` | `8831d1d` | `6c51d7d19655423c2d21c17304ee96f96185aae3` | khớp head lúc giao |
| #78 | `245b54f1…` | `5351b4935c80fe91fac77d2d9ac516348106d135` | `5351b49` | `57e4bf6014cb5f212882ce0372dc01ac83fe169c` | khớp head lúc giao |
| #79 | `245b54f1…` | `fad04a9688aa1fe65609f6a42984a359573231bd` | `fad04a9` | `0538a8db2ac7f2b77c8b8c81961eae1ab46c3d70` | head = commit mã `ee29feb` + commit hồ sơ |
| Cây ghép | `245b54f1…` | #77 → #78 → #79 | commit merge `f7b9b69` | `92022059a8c1702a040687df0a2cc1cadd4bf916` | merge cục bộ, không push |

`origin/main` lúc kiểm: `245b54f1c19312a587918915a6a88e1afb7afb5a` (không đổi trong suốt phiên). Không có head PR nào đổi trong phiên; mọi bằng chứng gắn đúng các SHA trên.

### 1.2 Stack và dữ liệu

| Ứng viên | Compose project | Dải mạng | Seed / provision |
|---|---|---|---|
| #77 | `iprm-l4-v2` | `10.150.0.0/24` | `demo-seed.sh` + `provision-portfolio.py` + `provision-risk.py` |
| #78 | `iprm-l5-qa` | `10.152.0.0/24` | như trên |
| #79 | `iprm-l6-qa` | `10.151.0.0/24` | như trên |
| Cây ghép | `iprm-integ` | `10.153.0.0/24` | như trên |

- Tài khoản: `admin@example.com` do `demo-seed.sh` tạo trên từng stack; mật khẩu QA chỉ tồn tại trong biến môi trường của phiên, không ghi vào log/báo cáo. Các tài khoản người dùng trong ca là tài khoản sinh tự động (`t16-…`, `t13-…`, `l6-…`, `qa-lt-…@example.com` — dữ liệu tổng hợp).
- Xác minh bản build phục vụ thật: v2 = có chunk `entry-*.js` tham chiếu `v2-app`/`v2-admin` và `index.html` nạp chunk này; v1 = không còn dấu v2, có `App-*.js` + `styles-*.css`. Kiểm bằng `grep` trong container `frontend` sau mỗi lần rebuild.
- Giới hạn đăng nhập của edge (5 yêu cầu/phút/IP, burst 5): chạy tách tệp và `docker compose restart edge` giữa các tệp v1, như ghi chú của các tác giả.
- Không bật trace/ảnh (`IPRM_E2E_TRACE`, `IPRM_E2E_CAPTURE` tắt) nên không có token/cookie/CSRF/mật khẩu/PII trong bằng chứng đính kèm; log đã quét lại không chứa mật khẩu QA.

### 1.3 Cổng tĩnh và CI (PASS/FAIL/SKIP thực tế)

| Ứng viên | `npm test` | Build v1 | Build v2 | `check:offline` | `test:e2e:typecheck` | CI chuẩn 6/6 |
|---|---|---|---|---|---|---|
| #77 | 202 PASS / 0 FAIL / 0 SKIP (18 tệp) | exit 0 | exit 0 | exit 0 | exit 0 | PASS ([run 47746481041](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47746481041): backend, frontend, FX-0, demo-v2, ps1-windows, gói nộp) |
| #78 | 205 PASS / 0 FAIL / 0 SKIP (18 tệp) | exit 0 | exit 0 | exit 0 | exit 0 | PASS ([run 47748033035](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47748033035)) |
| #79 | 206 PASS / 0 FAIL / 0 SKIP (19 tệp) | exit 0 | exit 0 | exit 0 | exit 0 | PASS ([run 47749310330](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47749310330)) |
| Cây ghép `f7b9b69` | 233 PASS / 0 FAIL / 0 SKIP (21 tệp) | exit 0 | exit 0 | exit 0 | exit 0 | CHƯA KIỂM trên GitHub (cây cục bộ). Diff `main…f7b9b69` chỉ chạm `frontend/**` và `docs/**`, backend không đổi, nên phần backend của CI giữ nguyên giá trị từ main/3 head. |

Không có SKIP ở bất kỳ lượt nào. Log: [`pr77-static.log`](bang-chung/pr77-static.log), [`pr78-static.log`](bang-chung/pr78-static.log), [`pr79-static.log`](bang-chung/pr79-static.log), [`integ-static.log`](bang-chung/integ-static.log).

## 2. L4 · PR #77 (Giao dịch sổ thật)

### 2.1 Kết quả

| Bộ ca | Kết quả official | Ghi chú |
|---|---|---|
| v2 L3 `v2-danh-muc-giu-lua-chon.e2e.ts` | **4/4 PASS** | desktop/mobile × light/dark |
| v2 L4 `v2-giao-dich-l4.e2e.ts` | **1/4 PASS** (T07(a) đạt) | 3 ca đỏ vì lỗi **chính spec**, không phải sản phẩm (F1, F2) |
| v2 L4 — bản QA sửa cục bộ (không đụng nhánh PR) | **4/4 PASS** | [`spec/v2-qa-giao-dich-l4-patched.e2e.ts`](spec/v2-qa-giao-dich-l4-patched.e2e.ts) · log [`pr77-v2-patched.log`](bang-chung/pr77-v2-patched.log) |
| v1 hồi quy trên bản build v1 | **14/14 PASS** | Access 2/2, Portfolio 4/4, Risk 8/8 · [`pr77-v1-official.log`](bang-chung/pr77-v1-official.log) |

Ghi chú flake (quan sát, không phải lỗi sản phẩm): một lượt chạy lại `portfolio.e2e.ts` trong phiên gặp lỗi Playwright `response.json: Protocol error (Network.getResponseBody): No data found for resource with given identifier` tại `portfolio.e2e.ts:64` (đọc body của response sau khi trình duyệt đã điều hướng). Chạy lại ngay sau đó và lượt ghi log đều 4/4. Đây là điểm giòn có sẵn của spec v1 (không do #77 gây ra), ghi nhận ở F5; không đổi verdict 14/14 nhưng nên làm bền (đọc body trước khi điều hướng).

### 2.2 T07(a) — xác minh trực tiếp trên API (ngoài spec, chứng minh "sổ +1 dòng, số dư đổi 1 lần")

Spec T07(a) đạt và đã kiểm: mất phản hồi sau khi backend ghi (`route.abort("connectionreset")` sau khi thấy 201), UI khoá gửi lại tới khi tải lại sổ, gửi lại **đúng khóa + đúng payload**, API trả `Idempotent-Replayed: true`, cùng `id`, lịch sử `total=1`.

Kiểm bổ sung bằng API thuần trên cùng stack #77 (portfolio QA tạo riêng):

```
first  POST /transactions (Idempotency-Key K) → 201, id=353802e7-…, sequence=1 (không có header Idempotent-Replayed)
replay POST /transactions (cùng K, cùng payload) → 201, cùng id=353802e7-…, sequence=1, Idempotent-Replayed: true
GET /holdings → cash=1000.00, positions=0
GET /transactions → total=1
```

### 2.3 Lỗi trả tác giả (#77)

**F1 — kỳ vọng sai ở ca T17-13a/d/e (spec)**
- Vị trí: `frontend/e2e/v2-giao-dich-l4.e2e.ts:141`.
- Mong đợi của ca: dòng AAPL trong "Nắm giữ" chứa `100,00 USD`.
- Thực tế: `100,40 USD` (= giá vốn bình quân (5×100+2)/5), đúng như bản v1: `frontend/e2e/portfolio.e2e.ts:26` cũng kỳ vọng `100,40 USD`, và cột v2 là "Giá vốn bình quân" (`src/v2/portfolio/sections.tsx:344`).
- Tái hiện: `npx playwright test e2e/v2-giao-dich-l4.e2e.ts -g "T17-13a"` trên stack `VITE_UI_V2=true`.
- Hướng sửa: đổi kỳ vọng thành `100,40 USD` (hoặc bám đúng nhãn cột nếu muốn kiểm giá thị trường). Đã xác minh: chỉ đổi kỳ vọng này là ca đạt.
- Người phụ trách: tác giả TV1-A1 (#77).

**F2 — locator `getByRole("alert")` không duy nhất (spec)**
- Vị trí: `v2-giao-dich-l4.e2e.ts:241`, `:262` (và `:185`, `:190` cùng dạng, hiện chưa đỏ nhưng giòn).
- Mong đợi: cảnh báo form chứa "Không lưu được giao dịch"/"Không đủ tiền mặt".
- Thực tế: strict-mode violation — có 2 phần tử `role="alert"`: thông báo form (`div.v2-notice`) và lỗi trường (`span.v2-field-error`). Sản phẩm hiển thị **đúng**: cảnh báo form + `aria-invalid` + câu lỗi đúng ô.
- Tái hiện: `-g "T07.b."` hoặc `-g "bổ sung L4"`.
- Hướng sửa: scope locator, ví dụ `page.locator('div.v2-notice[role="alert"]')`; đã xác minh 4/4 ca xanh sau sửa.
- Người phụ trách: tác giả TV1-A1 (#77).

Các điểm khác của L4 **đã xác minh đạt** (qua bản spec QA): nạp/mua/bán/rút trên đúng danh mục; sau ghi lịch sử + số dư + bộ đếm danh mục ("2 giao dịch") cập nhật; mua ngoài phiên XNYS → 422 `non_trading_session` đúng ô ngày; 409 thiếu tiền mặt → đúng ô số lượng kèm số thiếu; phân trang 25 → 2 trang (20/5); đổi danh mục remount đúng danh mục.

## 3. L5 · PR #78 (Rủi ro và hồ sơ)

### 3.1 Kết quả tiền kiểm trên head `5351b49`

| Bộ ca | Kết quả | Ghi chú |
|---|---|---|
| v2 `v2-rui-ro-l5.e2e.ts` | **8/8 PASS** | 8 ca T13, đối chiếu API `getRisk` từng ca |
| v2 L3 (đi kèm) | **4/4 PASS** | không hồi quy |
| v1 14/14 trên bản build v1 | **14/14 PASS** | Access 2, Portfolio 4, Risk 8 |
| Test hợp đồng v1 + v2 | **KHÔNG ĐẠT điều kiện** | v1 `RiskContent` bị bỏ khỏi `frontend/tests/risk-contract.test.tsx` |

Chi tiết 8 ca đã đạt: mở từ chi tiết danh mục; giữ kỳ 3 tháng khi mở từ màn Danh mục (`as_of`/kỳ khớp API); đủ 20 lợi suất; lịch sử ngắn (TWR/MDD `—` kèm lý do); thiếu giá (MDD `—` + đúng cặp mã/phiên); NAV bằng 0; 21 mã với heatmap 20/21 và ngành "Chưa phân loại"; 404.

Lưu ý phạm vi "đường vào từ Dashboard": v2 hợp nhất Dashboard và chi tiết danh mục thành một màn (`#/danh-muc`), chỉ có một liên kết "Xem rủi ro" (ghi chú trong hồ sơ A2). Vì vậy ca "từ chi tiết danh mục" và ca "giữ kỳ từ Danh mục" đã chạy; một màn Dashboard v2 tách riêng **không tồn tại** nên kịch bản "mở Rủi ro từ Dashboard" của v1 được đối chiếu qua màn hợp nhất (mục 5.2).

### 3.2 F3 — thiếu kiểm hợp đồng v1 (blocker)

- Hiện trạng: `frontend/tests/risk-contract.test.tsx` trên head chỉ render giao diện v2 (`RiskReport`, `RiskFailure`, `ProfileForm`); **không còn** import/kiểm `RiskContent`/`RiskError` của v1. Trên `origin/main` tệp này có 26 test v1 (18 ca 200 + 4 ca lỗi + nhãn `unclassified` + 2 ca tải rủi ro).
- Yêu cầu: "khôi phục kiểm thử hợp đồng cho `RiskContent` v1 và giữ bộ kiểm tương đương cho v2".
- Đã chuẩn bị và xác minh fixture khôi phục: [`spec/risk-contract-v1-restored.test.tsx`](spec/risk-contract-v1-restored.test.tsx) (nguyên bản từ `origin/main`). Chạy trên cây #78 hiện tại: **26/26 PASS**, không cần đổi mã sản phẩm. Vậy hướng sửa là thuần test (thêm lại khối v1, giữ khối v2; có thể tách hai tệp).
- Vì head chưa đổi trong phiên, **verdict #78 chưa thể chốt đạt**; cần head sửa rồi kiểm lại (danh sách ca kiểm lại ở mục 7).

## 4. L6 · PR #79 (Đăng nhập, phiên, quản trị)

### 4.1 Kết quả

| Bộ ca | Kết quả | Ghi chú |
|---|---|---|
| v2 `v2-truy-cap-l6.e2e.ts` | **2/2 PASS** | T17-13b/d/e và T17-13c |
| v2 L3 (đi kèm) | **4/4 PASS** | |
| Test thành phần | **29/29 PASS** | `AdminPage` 10 (gồm 403 vai trò thường không gọi API, đồng bộ giá 202/409, đồng bộ tỷ giá 202, lỗi 403 khi đồng bộ), `LoginPage` 3, `App` 16 |
| v1 14/14 trên bản build v1 | **14/14 PASS** | |
| CI chuẩn | **6/6 PASS** | run 47749310330 |

Đã xác minh qua trình duyệt thật: admin đăng nhập bằng form v2 qua HTTPS, mở Quản trị, 5 API quản trị trả 200 (`/admin/users`, `/admin/audit-logs`, `/prices/status`, `/admin/price-sync-runs`, `/fx-rates`), ba vùng Tài khoản/Nhật ký vận hành/Trạng thái đồng bộ hiện bảng trước và sau reload, không lỗi trang. Người dùng thường: không thấy mục Quản trị, mở thẳng `#/quan-tri` thấy "Không có quyền truy cập", **không phát sinh** request `/api/v1/admin/*`. Đăng xuất: POST 204, reload `/auth/me` 401, UI về đăng nhập, điều hướng phiên ẩn.

### 4.2 F4 — trạng thái URL của tài khoản cũ còn sót sau đăng xuất (phát hiện liên tuyến)

- Vị trí: `frontend/src/v2/App.tsx` — `handleSignOut`/`session.signOut` không đặt lại hash; `SignedInShell` khởi tạo `chosenId` từ `portfolioIdFromHash(hash)`, nên tài khoản kế tiếp thừa hưởng tuyến và `?p=` của tài khoản trước.
- Kịch bản: tài khoản A chọn danh mục X, sang `#/ho-so-rui-ro?p=X`, đăng xuất, đăng nhập tài khoản B → URL vẫn là `#/ho-so-rui-ro?p=X` (X là danh mục của A). Đo trên stack cây ghép: `[QA] Sau đăng nhập tài khoản mới, URL còn giữ: https://localhost:8443/#/ho-so-rui-ro?p=9b841d61-…`.
- Tác động đã đo: **không rò dữ liệu, không gọi API** tới danh mục cũ sau khi B đăng nhập (0 request chạm `X`); select danh mục của B không chứa tên danh mục A; Hồ sơ rủi ro của B hiện "Bạn chưa thiết lập hồ sơ." Tuy vậy đây là trạng thái của tài khoản cũ còn sót, trái yêu cầu "trạng thái của tài khoản cũ được xóa sau đăng xuất".
- Mức độ đề xuất: trung bình–thấp (vệ sinh trạng thái/URL, rò định danh danh mục chứ không rò nội dung). Hướng sửa gợi ý: reset hash về tuyến mặc định khi chuyển sang `signed-out` (hoặc khi `signIn`), hoặc lọc `chosenId` theo danh sách danh mục của phiên mới trước khi dùng cho tuyến.
- Người phụ trách: tác giả TV1-A3 (#79); Leader quyết định có chặn merge hay không.
- Bằng chứng: [`bang-chung/integ-v2-crossroute.log`](bang-chung/integ-v2-crossroute.log), [`spec/v2-qa-lien-tuyen.e2e.ts`](spec/v2-qa-lien-tuyen.e2e.ts).

## 5. Cây ghép L4–L6

### 5.1 Tạo cây và xung đột

- Nền `245b54f1…`, merge theo thứ tự #77 → #78 → #79 trong worktree QA (nhánh PR giữ nguyên).
- Commit merge: `718ca04` (#77, sạch) → `03e1174` (#78, xung đột `frontend/src/v2/App.tsx`) → `f7b9b69` (#79, xung đột `frontend/src/v2/App.tsx`). Tree cuối `92022059a8c1702a040687df0a2cc1cadd4bf916`.
- Xung đột và cách xử lý (báo Leader):
  - #78 vs #77: hai khối tuyến trong `App.tsx` — giữ cả `TransactionsPage` (L4) và `RiskPage`/`ProfilePage` (L5); điều kiện "trang chờ" loại trừ thêm `giao-dich`, `rui-ro`, `ho-so-rui-ro`.
  - #79 vs (#77+#78): #79 refactor `Shell` → `SignedInShell` + cổng phiên; giữ cấu trúc #79, đặt các tuyến L4/L5 trong `SignedInShell` với guard `!adminRoute && current?.id === …`; nhánh chờ dùng dạng `!adminRoute && current && …`.
- Không xung đột ở phần phiên: `session.tsx` (đổi tên từ `session.ts`) chỉ #79 chạm; import `./session` của #77/#78 không đổi.

### 5.2 Kết quả trên cây ghép

| Lượt | Kết quả |
|---|---|
| Cổng tĩnh (tương đương job Frontend) | 233/233 test, build v1 exit 0, build v2 exit 0, offline 0, typecheck 0 |
| v2 official 18 ca (L3 4 + L4 4 + L5 8 + L6 2) | **15/18 PASS** — L3 4/4, L5 8/8, L6 2/2, L4 1/4; 3 ca đỏ đúng là F1/F2 của spec L4, không có hồi quy mới nào khác |
| v1 14 ca trên bản build v1 | **14/14 PASS** |
| Liên tuyến SessionProvider (1 lượt) | Lõi **PASS**: đăng nhập form v2 → chọn danh mục X (không đứng đầu) → Giao dịch đúng X, ghi nạp qua form mang đúng `X-CSRF-Token` của phiên → Rủi ro `#/rui-ro?p=X`, API trả `portfolio_id=X` → Hồ sơ rủi ro lưu bằng PUT mang CSRF, 200, thông báo "Hồ sơ rủi ro đã được lưu.", reload thấy 12 năm / 25.00 / balanced_growth → đăng xuất 204, reload `/auth/me` 401, điều hướng ẩn. Còn **F4** (URL còn sót danh mục X khi tài khoản B đăng nhập). |

Log: [`integ-v2-official.log`](bang-chung/integ-v2-official.log), [`integ-v1-official.log`](bang-chung/integ-v1-official.log), [`integ-v2-crossroute.log`](bang-chung/integ-v2-crossroute.log).

### 5.3 Bảng đối chiếu 14 kịch bản v1 gốc ↔ v2

| # | Kịch bản v1 (spec) | Ca/assertion v2 tương ứng | Kết quả trên v2 |
|---|---|---|---|
| 1 | T17-13c · người dùng thường vào quản trị rồi đăng xuất (`access.e2e.ts:6`) | `v2-truy-cap-l6.e2e.ts:88` — không có mục Quản trị; mở thẳng `#/quan-tri` → "Không có quyền truy cập"; không gọi `/admin/*`; logout 204; reload `/auth/me` 401; ẩn điều hướng | PASS |
| 2 | T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại (`access.e2e.ts:24`) | `v2-truy-cap-l6.e2e.ts:52` — 5 API 200; 3 vùng hiện bảng; reload giữ tuyến, API vẫn 200, vùng vẫn hiện, không lỗi trang | PASS |
| 3 | T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán (`portfolio.e2e.ts:19`) | `v2-giao-dich-l4.e2e.ts:129` — số dư 498; giữ AAPL; 2 giao dịch; Danh mục "2 giao dịch"; bán → 737; 3 dòng | **FAIL official** (F1); PASS qua bản QA sửa |
| 4 | T07 · mất phản hồi sau khi API ghi và gửi lại (`portfolio.e2e.ts:119`) | `v2-giao-dich-l4.e2e.ts:161` — abort sau 201; khoá gửi lại; tải lại sổ; gửi lại cùng khoá + payload; `Idempotent-Replayed: true`; cùng id; total 1 | PASS |
| 5 | T07 · danh mục trống, form lỗi và mua ngoài phiên (`portfolio.e2e.ts:171`) | `v2-giao-dich-l4.e2e.ts:220` — trạng thái rỗng; lỗi thiếu số tiền đúng ô; 422 `non_trading_session` đúng ô ngày; lịch sử 1 | **FAIL official** (F2); PASS qua bản QA sửa |
| 6 | T10 · Dashboard hiển thị vị thế có phiên thiếu giá (`portfolio.e2e.ts:205`) | Không có ca v2 tương ứng | **CHƯA KIỂM** — v2 chưa có màn Dashboard tách riêng và chưa có ca T10 cho v2; L5 v2 chỉ kiểm thiếu giá trong ngữ cảnh Rủi ro |
| 7 | T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk (`risk.e2e.ts:75`) | `v2-rui-ro-l5.e2e.ts:110` — mở từ chi tiết; URL `p=`; đối chiếu API từng khối | PASS |
| 8 | T13 · mở Rủi ro từ Dashboard và đối chiếu cùng kỳ, as_of (`risk.e2e.ts:96`) | `v2-rui-ro-l5.e2e.ts:137` — mở từ màn Danh mục (hợp nhất với Dashboard ở v2), giữ kỳ đang xem, `as_of` khớp API | PASS (đường vào hợp nhất; màn Dashboard v2 riêng không tồn tại) |
| 9 | T13 · chỉ số đủ 20 lợi suất khớp getRisk (`risk.e2e.ts:114`) | `v2-rui-ro-l5.e2e.ts:158` | PASS |
| 10 | T13 · lịch sử ngắn hiện — kèm lý do (`risk.e2e.ts:130`) | `v2-rui-ro-l5.e2e.ts:176` — TWR/MDD `—` + lý do | PASS |
| 11 | T13 · thiếu giá hiện — cặp mã/phiên (`risk.e2e.ts:146`) | `v2-rui-ro-l5.e2e.ts:192` — MDD `—` + đúng cặp mã/phiên | PASS |
| 12 | T13 · NAV bằng 0 hiện bảng rỗng và lý do (`risk.e2e.ts:201`) | `v2-rui-ro-l5.e2e.ts:215` | PASS |
| 13 | T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại (`risk.e2e.ts:216`) | `v2-rui-ro-l5.e2e.ts:230` | PASS |
| 14 | T13 · lỗi 404 khi mở danh mục không tồn tại (`risk.e2e.ts:241`) | `v2-rui-ro-l5.e2e.ts:256` — 404, không nút thử lại | PASS |

## 6. Sổ lỗi (kèm SHA/tree, ca, mong đợi, thực tế, tái hiện, phụ trách)

| Mã | Ứng viên | Loại | Nội dung | Tái hiện | Phụ trách |
|---|---|---|---|---|---|
| F1 | #77 `8831d1d` / tree `6c51d7d` | Spec | Kỳ vọng `100,00 USD` vs thực tế `100,40 USD` (giá vốn bình quân; khớp v1) tại `v2-giao-dich-l4.e2e.ts:141` | `npx playwright test e2e/v2-giao-dich-l4.e2e.ts -g "T17-13a"` (stack v2) | TV1-A1 |
| F2 | #77 `8831d1d` | Spec | `getByRole("alert")` không duy nhất (form notice + field error) tại `:241`, `:262` (giòn cả `:185`, `:190`) | `-g "T07.b."`, `-g "bổ sung L4"` | TV1-A1 |
| F3 | #78 `5351b49` | Test hợp đồng | Thiếu bộ kiểm hợp đồng v1 `RiskContent` (26 test) trong `tests/risk-contract.test.tsx`; v2 giữ nguyên. Fixture khôi phục đã xác minh 26/26 | `npx vitest run tests/risk-contract.test.tsx` + đối chiếu `origin/main` | TV1-A2 |
| F4 | #79 `fad04a9` (lộ ra ở cây ghép) | Sản phẩm (L6) | Sau đăng xuất, hash/`?p=` của tài khoản cũ còn sót; tài khoản mới thừa hưởng tuyến. Không rò dữ liệu/không gọi API danh mục cũ | Chạy `e2e/v2-qa-lien-tuyen.e2e.ts` trên cây ghép | TV1-A3 · Leader quyết định |
| F5 | #77 `8831d1d` (quan sát trên spec v1) | Độ bền spec v1 | `portfolio.e2e.ts:64` đọc `response.json()` sau khi đã điều hướng → `Network.getResponseBody: No data found` (1 lần trong phiên; các lượt sau 4/4) | Chạy lặp `e2e/portfolio.e2e.ts` trên stack v1 | TV1 chung (spec v1, không thuộc PR L4–L6) |

## 7. Chưa kiểm, giả định và điều kiện kiểm lại

**CHƯA KIỂM (có lý do):**
1. T10 trên v2 (mục 5.3 #6): v2 chưa tách Dashboard riêng, chưa có ca T10 v2.
2. CI trên cây ghép `f7b9b69`: cây merge cục bộ chưa push; đã chạy tương đương job Frontend cục bộ. Muốn có CI 6/6 cho cây ghép, Leader cần điều phối push nhánh tích hợp.
3. Không có job Playwright trong `.github/workflows/ci.yml` (CI 6/6 chỉ gồm cổng tĩnh/backend/demo); toàn bộ E2E trong báo cáo chạy trên stack HTTPS cục bộ của QA.
4. Mobile cho Quản trị/Đăng nhập L6: spec L6 chạy desktop; CSS có nhánh mobile nhưng chưa có ca Playwright (ngoài phạm vi nghiệm thu đã nêu).
5. Trace/ảnh: không bật; nếu bật phải chạy `e2e/sanitize-traces.ps1`.

**Nếu head hoặc cây ghép đổi (bằng chứng cũ gắn đúng SHA đã chạy, không dùng lại cho SHA mới):**
- #77 đổi head: chạy lại cổng tĩnh + official v2 8 ca (kỳ vọng 8/8 sau khi sửa F1/F2) + T07(a) API + v1 14/14; dựng lại cây ghép.
- #78 đổi head: chạy lại cổng tĩnh (đếm test phải gồm **cả** v1 và v2), official v2 12 ca, v1 14/14; dựng lại cây ghép.
- #79 đổi head (nếu sửa F4): chạy lại cổng tĩnh + v2 6 ca + v1 14/14 + liên tuyến; dựng lại cây ghép.
- `main` đổi: rebase/dựng lại cây ghép từ nền mới, chạy lại 18 v2 + 14 v1 + liên tuyến.

## 8. Phụ lục bằng chứng

| Tệp | Nội dung |
|---|---|
| [`bang-chung/pr77-static.log`](bang-chung/pr77-static.log) | npm test 202, build v1/v2, offline, typecheck trên `8831d1d` |
| [`bang-chung/pr77-v2-official.log`](bang-chung/pr77-v2-official.log) | Official v2 trên #77: 5 PASS / 3 FAIL (F1, F2) |
| [`bang-chung/pr77-v2-patched.log`](bang-chung/pr77-v2-patched.log) | Bản spec QA sửa cục bộ: 4/4 PASS |
| [`bang-chung/pr77-v1-official.log`](bang-chung/pr77-v1-official.log) | v1 14/14 trên bản build v1 của #77 (Access 2, Portfolio 4, Risk 8) |
| [`bang-chung/pr78-static.log`](bang-chung/pr78-static.log) | npm test 205, build v1/v2, offline, typecheck trên `5351b49` |
| [`bang-chung/pr78-v2-preliminary.log`](bang-chung/pr78-v2-preliminary.log) | v2 tiền kiểm: L3 4/4 + L5 8/8 |
| [`bang-chung/pr78-v1-preliminary.log`](bang-chung/pr78-v1-preliminary.log) | v1 tiền kiểm 14/14 |
| [`bang-chung/pr79-static.log`](bang-chung/pr79-static.log) | npm test 206, build v1/v2, offline, typecheck trên `fad04a9` |
| [`bang-chung/pr79-v2-official.log`](bang-chung/pr79-v2-official.log) | v2 official: L6 2/2 + L3 4/4 |
| [`bang-chung/pr79-v1-official.log`](bang-chung/pr79-v1-official.log) | v1 14/14 (Access 2, Portfolio 4, Risk 8) |
| [`bang-chung/integ-static.log`](bang-chung/integ-static.log) | Cây ghép: 233 test, build v1/v2, offline, typecheck |
| [`bang-chung/integ-v2-official.log`](bang-chung/integ-v2-official.log) | Cây ghép: 15/18 official (đúng 3 lỗi spec L4) |
| [`bang-chung/integ-v1-official.log`](bang-chung/integ-v1-official.log) | Cây ghép: v1 14/14 |
| [`bang-chung/integ-v2-crossroute.log`](bang-chung/integ-v2-crossroute.log) | Liên tuyến SessionProvider: lõi PASS, F4 |
| [`spec/v2-qa-lien-tuyen.e2e.ts`](spec/v2-qa-lien-tuyen.e2e.ts) | Spec QA liên tuyến (chỉ dùng cho QA, không thuộc nhánh PR) |
| [`spec/v2-qa-giao-dich-l4-patched.e2e.ts`](spec/v2-qa-giao-dich-l4-patched.e2e.ts) | Bản sao spec L4 với F1/F2 sửa cục bộ để chứng minh sản phẩm đúng |
| [`spec/risk-contract-v1-restored.test.tsx`](spec/risk-contract-v1-restored.test.tsx) | Fixture khôi phục 26 test hợp đồng v1, đã chạy xanh trên cây #78 |

## 9. Kết luận cho Leader

- **#77 (L4):** sản phẩm đạt trên stack thật; **spec có 2 lỗi** (F1, F2) làm bộ official đỏ 3/4 ca L4. Trả tác giả sửa; sau head mới, chạy lại 8 ca v2 + 14 ca v1.
- **#78 (L5):** sản phẩm và e2e đạt (12/12 + 14/14) nhưng **thiếu bộ kiểm hợp đồng v1** — điều kiện bắt buộc chưa đạt. Fixture khôi phục đã xác minh 26/26; chờ head sửa để chốt.
- **#79 (L6):** các mục nghiệm thu L6 đạt (6/6 e2e, 29/29 thành phần, 14/14 v1, CI 6/6). Có phát hiện F4 về trạng thái URL sau đăng xuất — không rò dữ liệu; Leader quyết định chặn hay nhận kèm vé sửa.
- **Cây ghép:** không phát sinh hồi quy tích hợp ngoài các lỗi đã nêu; 14/14 v1 và 15/18 v2 official (3 đỏ do F1/F2), liên tuyến lõi đạt. Chưa thể coi cây ghép đạt khi F1/F2/F3 còn mở.
- Bằng chứng gắn đúng các SHA/tree ở mục 1.1; mọi lượt chạy lại sau khi head đổi phải ghi SHA mới và không tái sử dụng kết quả cũ.
