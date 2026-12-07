# Biên bản QA lượt 2 · G-UI1 L4–L6 (TV1) — kết quả kiểm trên head sửa lỗi

- Người kiểm: QA_TESTER độc lập (TV1).
- Biên bản lượt 1 (giữ nguyên): [`../../qa-l4-l6-bao-cao.md`](../../qa-l4-l6-bao-cao.md) · commit `c57242ef9bd9e2ca7d67a347fd3b94b2137794f9`.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`, seed `deploy/demo-seed.sh` + `provision-portfolio.py` + `provision-risk.py`. Không dùng API giả lập ở bất kỳ ca Playwright nào.
- Nguyên tắc: nghiệm thu trên **spec của chính head PR**; bằng chứng cũ giữ theo đúng SHA/tree đã chạy; mọi kết quả dưới đây gắn với các SHA ở mục 1. Lượt 2a (trước khi có head sửa) chỉ chuẩn bị fixture và chạy đỏ có kiểm soát; các log đó giữ nguyên làm lịch sử.

## 0. Verdict lượt 2

| Hạng mục | Head / tree đã kiểm | CI chuẩn | E2E v1 | E2E v2 | Verdict |
|---|---|---|---|---|---|
| L4 · #77 | `0b8c35c981d3d0e3afb7f16c2cfad791670b643e` · tree `227b5b863470440390edf31e06c5a8a6985260a8` | PASS 6/6 (run [47757489456](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757489456)) | **14/14 PASS** (0 FAIL, 0 SKIP) | **8/8 PASS** (L3 4 + L4 4; 0 FAIL, 0 SKIP) | **PASS** |
| L5 · #78 | `7139a784d9b1c6d7767a35002550b9a345c62404` · tree `584d995d1d1b917b43d62f0da567eb5d00d9d787` | PASS 6/6 (run [47757108539](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757108539)) | **14/14 PASS** | **12/12 PASS** (L3 4 + L5 8) + hợp đồng v1 26/26, v2 34/34 | **PASS** |
| L6 · #79 | `3f23e9d1d8aeaad1f61752a7ef9ec94e2c9864c3` · tree `4ffcabc347d3bba3a7cba52ed13af39ea2dbbd62` | PASS 6/6 (run [47757534110](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757534110)) | **14/14 PASS** | **7/7 official** (L3 4 + L6 2 + F4 1) + ca F4 QA 1/1 | **PASS** |
| Cây ghép L4–L6 | merge `8309425ce334a09ebc750a8a6282c981ebeda890` · tree `4a6260b125872ee2d0f3901b1dc6280f43f9d726` (nền `245b54f1…`) | CHƯA KIỂM TRÊN CI (merge cục bộ, chưa push); tương đương Frontend cục bộ: 259/259 test, build/offline/typecheck đạt | **14/14 PASS** | **19/19 PASS** (18 gốc + F4 tác giả) + F4 QA 1/1 + liên tuyến 1/1 | **PASS** (kèm ghi chú CI) |

Không có SKIP ở bất kỳ lượt nào. Bảng đối chiếu 14 kịch bản v1↔v2 cập nhật ở mục 5.

## 1. Mốc kiểm

### 1.1 Head sửa lỗi (đối chiếu head lượt 1)

| PR | SHA nền | Head lượt 1 | Head sửa (checkout = head) | Tree đã chạy | Commit sửa |
|---|---|---|---|---|---|
| #77 | `245b54f1c19312a587918915a6a88e1afb7afb5a` | `8831d1d` | `0b8c35c981d3d0e3afb7f16c2cfad791670b643e` | `227b5b863470440390edf31e06c5a8a6985260a8` | `eaa6e0d` (F1/F2) + `0b8c35c` (hồ sơ) |
| #78 | `245b54f1…` | `5351b49` | `7139a784d9b1c6d7767a35002550b9a345c62404` | `584d995d1d1b917b43d62f0da567eb5d00d9d787` | `7139a78` (F3) |
| #79 | `245b54f1…` | `fad04a9` | `3f23e9d1d8aeaad1f61752a7ef9ec94e2c9864c3` | `4ffcabc347d3bba3a7cba52ed13af39ea2dbbd62` | `955e7d6` (F4) + `3f23e9d` (hồ sơ) |

`origin/main` không đổi trong suốt lượt 2: `245b54f1c19312a587918915a6a88e1afb7afb5a`.

### 1.2 Cây ghép

| Thành phần | Giá trị |
|---|---|
| Nền | `245b54f1c19312a587918915a6a88e1afb7afb5a` |
| Đầu vào | #77 `0b8c35c` → #78 `7139a78` → #79 `3f23e9d` |
| Merge tạm | `591fc35` (#77, sạch) → `880666a` (#78, xung đột `App.tsx`) → `8309425` (#79, xung đột `App.tsx`) |
| Tree cuối | `4a6260b125872ee2d0f3901b1dc6280f43f9d726` |
| Xung đột | Chỉ `frontend/src/v2/App.tsx`, hai lần, cùng dạng: khối tuyến L4/L5 (nhánh merge) vs khối điều kiện "trang chờ" có guard `adminRoute` (nhánh #79). Đã giữ cả hai: tuyến `giao-dich`, `rui-ro`, `ho-so-rui-ro` đặt trong `SignedInShell` với guard `!adminRoute && current?.id === …`; điều kiện chờ loại trừ thêm ba tuyến này. Không xung đột ở `session.tsx`, `risk-contract*`, `v2-truy-cap-l6`. |
| Ghi chú | Cây cục bộ, không push. Diff `main…8309425` chỉ chạm `frontend/**` và `docs/tv1/**`; backend không đổi. |

## 2. Kết quả từng PR

### 2.1 #77 · L4 — F1/F2

Đã đối chiếu bản sửa trong `frontend/e2e/v2-giao-dich-l4.e2e.ts` (diff `8831d1d..0b8c35c`):

- **F1:** dòng 141 đổi thành `100,40 USD` — khớp giá vốn bình quân (fixture 5×100 + 2 phí = 100,40), khớp `holdings.average_cost` của API và ca v1 `portfolio.e2e.ts:26`.
- **F2:** cả 4 chỗ `page.getByRole("alert")` (dòng 190, 193, 241, 262) đổi thành `page.locator('div.v2-notice[role="alert"]')` — chỉ trỏ thông báo của form, không còn tranh chấp với `span.v2-field-error` khi hai alert cùng xuất hiện.

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **202 PASS / 0 FAIL / 0 SKIP** (18 tệp) | [`bang-chung/l2-pr77-static.log`](bang-chung/l2-pr77-static.log) |
| Build v1 / Build v2 / offline / typecheck E2E | exit 0 / 0 / 0 / 0 | như trên |
| CI chuẩn | **6/6 PASS** (run [47757489456](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757489456); FX-0 hoàn tất sau lượt E2E, kết luận run = success) | — |
| v2 HTTPS (`VITE_UI_V2=true`, `IPRM_E2E_V2=on`) | **8/8 PASS** — L3 4/4 + L4 4/4 | [`bang-chung/l2-pr77-v2.log`](bang-chung/l2-pr77-v2.log) |
| T07(a) mức API | **PASS** — cùng id, `Idempotent-Replayed: true`, `cash=1000.00`, `history_total=1` | chạy `luot-2/spec/qa-t07a-check.sh` trên stack #77 |
| v1 hồi quy (build v1) | **14/14 PASS** (Access 2, Portfolio 4, Risk 8) | [`bang-chung/l2-pr77-v1.log`](bang-chung/l2-pr77-v1.log) |

**Verdict #77: PASS.**

### 2.2 #78 · L5 — F3

Bản sửa thêm `frontend/tests/risk-contract-v1.test.tsx` (khôi phục bộ v1 từ `origin/main`), giữ nguyên `tests/risk-contract.test.tsx` (v2). Đếm thực tế:

| Bộ | Số test | Kết quả |
|---|---|---|
| Hợp đồng v1 (`RiskContent`/`RiskError`) | 26 | **26/26 PASS** |
| Hợp đồng v2 (`RiskReport`/`RiskFailure`/`ProfileForm`) | 34 | **34/34 PASS** |
| Tổng hai tệp | 60 | **60/60 PASS** — [`bang-chung/l2-pr78-contract.log`](bang-chung/l2-pr78-contract.log) |

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **231 PASS / 0 FAIL / 0 SKIP** (19 tệp; 205 cũ + 26 v1 khôi phục) | [`bang-chung/l2-pr78-static.log`](bang-chung/l2-pr78-static.log) |
| Build v1 / Build v2 / offline / typecheck E2E | exit 0 / 0 / 0 / 0 | như trên |
| CI chuẩn | **6/6 PASS** (run [47757108539](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757108539)) | — |
| v2 HTTPS | **12/12 PASS** — L3 4/4 + L5 8/8; ca T13 thiếu giá hiện MDD `—` kèm lý do và đúng cặp mã/phiên (đối chiếu `getRisk` trong ca) | [`bang-chung/l2-pr78-v2.log`](bang-chung/l2-pr78-v2.log) |
| Lưu hồ sơ thất bại còn giữ bản nháp | **2/2 PASS** (422 lỗi theo trường; 500/mạng kèm mã yêu cầu — bản nháp còn nguyên) | [`bang-chung/l2-pr78-draft.log`](bang-chung/l2-pr78-draft.log) |
| v1 hồi quy (build v1) | **14/14 PASS** | [`bang-chung/l2-pr78-v1.log`](bang-chung/l2-pr78-v1.log) |

**Verdict #78: PASS.**

### 2.3 #79 · L6 — F4

Bản sửa (`955e7d6`) thêm `resetToDefaultRoute()` và gọi ở **cả hai luồng phiên**: sau `session.signOut()`, khi `userId` đổi (đăng xuất/đổi tài khoản), và trong `LoginPage.onSignedIn` trước khi vào phiên mới; đồng thời xóa `chosenId`. Spec `v2-truy-cap-l6.e2e.ts` được mở rộng thêm ca F4 của tác giả.

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **206 PASS / 0 FAIL / 0 SKIP** (19 tệp) | [`bang-chung/l2-pr79-static.log`](bang-chung/l2-pr79-static.log) |
| Build v1 / Build v2 / offline / typecheck E2E | exit 0 / 0 / 0 / 0 | như trên |
| CI chuẩn | **6/6 PASS** (run [47757534110](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47757534110)) | — |
| v2 official | **7/7 PASS** — L3 4/4, L6 2/2 gốc (gồm reload `#/quan-tri` trong phiên admin; người dùng thường mở thẳng tuyến bị chặn, 0 request `/admin/*`), F4 của tác giả 1/1 | [`bang-chung/l2-pr79-v2-official.log`](bang-chung/l2-pr79-v2-official.log) |
| Ca F4 độc lập của QA (2 luồng) | **1/1 PASS** — (a) A chọn `?p=X` → đăng xuất → B đăng nhập: URL `#/khung`, không `?p=`, 0 request chạm X, danh mục hiển thị = Y của B; (b) phiên mới mở thẳng URL còn hash cũ `#/ho-so-rui-ro?p=X` rồi đăng nhập: URL `#/khung`, không `?p=`, 0 request chạm X | [`bang-chung/l2-pr79-f4-qa.log`](bang-chung/l2-pr79-f4-qa.log) |
| v1 hồi quy (build v1) | **14/14 PASS** | [`bang-chung/l2-pr79-v1.log`](bang-chung/l2-pr79-v1.log) |

**Verdict #79: PASS.**

## 3. Kết quả cây ghép L4–L6

| Lượt | Kết quả | Log |
|---|---|---|
| Cổng tĩnh (tương đương job Frontend) | **259 PASS / 0 FAIL / 0 SKIP** (22 tệp); build v1/v2 exit 0; offline 0; typecheck 0 | [`bang-chung/l2-integ-static.log`](bang-chung/l2-integ-static.log) |
| v2 gốc | **19/19 PASS** — L3 4 + L4 4 + L5 8 + L6 3 (2 gốc + F4 tác giả) | [`bang-chung/l2-integ-v2-a.log`](bang-chung/l2-integ-v2-a.log), [`bang-chung/l2-integ-v2-b.log`](bang-chung/l2-integ-v2-b.log) |
| Ca F4 độc lập của QA | **1/1 PASS** (hai luồng; URL `#/khung` sau cả hai) | [`bang-chung/l2-integ-f4-qa.log`](bang-chung/l2-integ-f4-qa.log) |
| Liên tuyến SessionProvider | **1/1 PASS** — đăng nhập → chọn danh mục → ghi giao dịch (CSRF header = token phiên, API đúng danh mục) → Rủi ro đúng `portfolio_id` → lưu hồ sơ (PUT + CSRF, 200, reload giữ giá trị) → đăng xuất A, đăng nhập B: URL `#/khung`, **0 request** chạm danh mục cũ | [`bang-chung/l2-integ-crossroute.log`](bang-chung/l2-integ-crossroute.log) |
| v1 hồi quy (build v1 cùng cây) | **14/14 PASS** | [`bang-chung/l2-integ-v1.log`](bang-chung/l2-integ-v1.log) |
| CI của cây ghép | **CHƯA KIỂM TRÊN CI** — cây merge cục bộ chưa push; đã chạy tương đương job Frontend cục bộ; backend không đổi so với main | — |

**Verdict cây ghép: PASS** (kèm ghi chú CI nêu trên).

## 4. Trạng thái các mục F

| Mục | PR | Trạng thái | Bằng chứng |
|---|---|---|---|
| F1 | #77 | **ĐÓNG** | Spec dòng 141 = `100,40 USD`; ca 8/8 PASS; API/v1 khớp |
| F2 | #77 | **ĐÓNG** | 4 locator scope `div.v2-notice[role="alert"]`; ca 422/409 chạy hết assertion cuối và PASS |
| F3 | #78 | **ĐÓNG** | v1 26/26 + v2 34/34 = 60/60 trong `npm test` 231; T13 thiếu giá và lưu lỗi giữ nháp PASS |
| F4 | #79 | **ĐÓNG** | Sửa ở cả đăng xuất và đăng nhập; F4 tác giả 1/1; F4 QA 1/1 (2 luồng); liên tuyến xác nhận 0 request chạm X |

## 5. Bảng đối chiếu 14 kịch bản v1 gốc ↔ v2 (cập nhật theo head sửa)

Bảng này cập nhật kết quả của bảng ở biên bản lượt 1; biên bản lượt 1 được giữ nguyên làm lịch sử.

| # | Kịch bản v1 (spec) | Ca/assertion v2 tương ứng | Kết quả trên head sửa |
|---|---|---|---|
| 1 | T17-13c · người dùng thường vào quản trị rồi đăng xuất | `v2-truy-cap-l6.e2e.ts:88` — không mục Quản trị; chặn `#/quan-tri`; 0 request `/admin/*`; logout 204; `/auth/me` 401 sau reload; ẩn điều hướng | PASS |
| 2 | T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại | `v2-truy-cap-l6.e2e.ts:52` — 5 API 200; 3 vùng hiện bảng; reload giữ `#/quan-tri`; không lỗi trang | PASS |
| 3 | T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán | `v2-giao-dich-l4.e2e.ts:129` — số dư 498; AAPL giá vốn `100,40`; 2 giao dịch; Danh mục "2 giao dịch"; bán → 737; 3 dòng | PASS (official, hết F1) |
| 4 | T07 · mất phản hồi sau khi API ghi và gửi lại | `v2-giao-dich-l4.e2e.ts:161` — abort sau 201; khoá gửi lại; tải lại sổ; cùng khoá + payload; `Idempotent-Replayed: true`; cùng id; total 1 (+ script API) | PASS |
| 5 | T07 · danh mục trống, form lỗi và mua ngoài phiên | `v2-giao-dich-l4.e2e.ts:220` — trạng thái rỗng; lỗi thiếu tiền đúng ô; 422 `non_trading_session` đúng ô ngày; lịch sử 1 | PASS (official, hết F2) |
| 6 | T10 · Dashboard hiển thị vị thế có phiên thiếu giá | Không có ca v2 tương ứng | **CHƯA KIỂM** — v2 chưa có màn Dashboard tách riêng; L5 v2 chỉ kiểm thiếu giá trong ngữ cảnh Rủi ro |
| 7 | T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | `v2-rui-ro-l5.e2e.ts:110` | PASS |
| 8 | T13 · mở Rủi ro từ Dashboard và đối chiếu cùng kỳ, as_of | `v2-rui-ro-l5.e2e.ts:137` — màn Danh mục hợp nhất với Dashboard ở v2, giữ kỳ, `as_of` khớp API | PASS (đường vào hợp nhất; màn Dashboard v2 riêng không tồn tại) |
| 9 | T13 · chỉ số đủ 20 lợi suất khớp getRisk | `v2-rui-ro-l5.e2e.ts:158` | PASS |
| 10 | T13 · lịch sử ngắn hiện — kèm lý do | `v2-rui-ro-l5.e2e.ts:176` | PASS |
| 11 | T13 · thiếu giá hiện — cặp mã/phiên | `v2-rui-ro-l5.e2e.ts:192` — MDD `—` + đúng cặp mã/phiên | PASS |
| 12 | T13 · NAV bằng 0 hiện bảng rỗng và lý do | `v2-rui-ro-l5.e2e.ts:215` | PASS |
| 13 | T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | `v2-rui-ro-l5.e2e.ts:230` | PASS |
| 14 | T13 · lỗi 404 khi mở danh mục không tồn tại | `v2-rui-ro-l5.e2e.ts:256` | PASS |

## 6. Điều kiện áp dụng bằng chứng

- Kết quả từng PR gắn với head/tree ở mục 1.1; kết quả cây ghép gắn với merge `8309425`/tree `4a6260b` và ba head đầu vào nêu ở mục 1.2.
- Bằng chứng lượt 1 vẫn giữ nguyên cho các head `8831d1d`/`5351b49`/`fad04a9` và cây `f7b9b69`; không dùng để kết luận cho head mới. Log lượt 2a (đỏ có kiểm soát F4, probe hiệu chuẩn, mốc đếm hợp đồng) giữ nguyên làm lịch sử.
- Nếu head PR hoặc `main` đổi sau thời điểm chốt: phải chạy lại đúng bộ ca tương ứng (mục 2) và dựng lại cây ghép từ `origin/main` mới; mọi số liệu trong biên bản này không tự động áp dụng.
- CI cây ghép: nếu Leader muốn có CI 6/6 cho cây tích hợp, cần push nhánh tích hợp (hiện chỉ có kiểm cục bộ).
- Ghi chú #77: CI run `47757489456` kết thúc **success 6/6** (FX-0 pass sau khi lượt E2E kết thúc); dùng chính run này để đối chiếu.
- F5 (flake `response.json()` sau điều hướng ở `portfolio.e2e.ts:64`) không tái xuất trong các lượt v1 của đợt này.

## 7. Phụ lục bằng chứng lượt 2

| Tệp | Nội dung |
|---|---|
| [`bang-chung/l2-pr77-static.log`](bang-chung/l2-pr77-static.log) | Cổng tĩnh #77 `0b8c35c`: 202 test, build v1/v2, offline, typecheck |
| [`bang-chung/l2-pr77-v2.log`](bang-chung/l2-pr77-v2.log) | v2 #77: L3 4/4 + L4 4/4 |
| [`bang-chung/l2-pr77-v1.log`](bang-chung/l2-pr77-v1.log) | v1 #77: 14/14 |
| [`bang-chung/l2-pr78-static.log`](bang-chung/l2-pr78-static.log) | Cổng tĩnh #78 `7139a78`: 231 test |
| [`bang-chung/l2-pr78-contract.log`](bang-chung/l2-pr78-contract.log) | Hợp đồng: v1 26/26 + v2 34/34 = 60/60 |
| [`bang-chung/l2-pr78-v2.log`](bang-chung/l2-pr78-v2.log) | v2 #78: L3 4/4 + L5 8/8 |
| [`bang-chung/l2-pr78-draft.log`](bang-chung/l2-pr78-draft.log) | Lưu hồ sơ lỗi 422/500 giữ bản nháp |
| [`bang-chung/l2-pr78-v1.log`](bang-chung/l2-pr78-v1.log) | v1 #78: 14/14 |
| [`bang-chung/l2-pr79-static.log`](bang-chung/l2-pr79-static.log) | Cổng tĩnh #79 `3f23e9d`: 206 test |
| [`bang-chung/l2-pr79-v2-official.log`](bang-chung/l2-pr79-v2-official.log) | v2 #79 official: 7/7 (L3 4 + L6 2 + F4 tác giả) |
| [`bang-chung/l2-pr79-f4-qa.log`](bang-chung/l2-pr79-f4-qa.log) | F4 QA #79: 1/1, hai luồng phiên |
| [`bang-chung/l2-pr79-v1.log`](bang-chung/l2-pr79-v1.log) | v1 #79: 14/14 |
| [`bang-chung/l2-integ-static.log`](bang-chung/l2-integ-static.log) | Cây ghép: 259 test, build/offline/typecheck |
| [`bang-chung/l2-integ-v2-a.log`](bang-chung/l2-integ-v2-a.log) | Cây ghép: L3+L4+L5 = 16/16 |
| [`bang-chung/l2-integ-v2-b.log`](bang-chung/l2-integ-v2-b.log) | Cây ghép: L6 = 3/3 |
| [`bang-chung/l2-integ-f4-qa.log`](bang-chung/l2-integ-f4-qa.log) | Cây ghép: F4 QA 1/1 |
| [`bang-chung/l2-integ-crossroute.log`](bang-chung/l2-integ-crossroute.log) | Cây ghép: liên tuyến 1/1, F4 hết |
| [`bang-chung/l2-integ-v1.log`](bang-chung/l2-integ-v1.log) | Cây ghép: v1 14/14 |
| [`spec/v2-qa-doi-tai-khoan.e2e.ts`](spec/v2-qa-doi-tai-khoan.e2e.ts) | Ca F4 độc lập của QA (hai luồng phiên) |
| [`spec/qa-t07a-check.sh`](spec/qa-t07a-check.sh) | Kiểm T07(a) mức API |
| [`bang-chung/f4-red-baseline-fad04a9.log`](bang-chung/f4-red-baseline-fad04a9.log), [`…-lan2.log`](bang-chung/f4-red-baseline-fad04a9-lan2.log), [`f4-probe-fixed.log`](bang-chung/f4-probe-fixed.log) | Lịch sử lượt 2a: đỏ có kiểm soát trên head cũ và hiệu chuẩn ca F4 (trước khi head sửa về) |
