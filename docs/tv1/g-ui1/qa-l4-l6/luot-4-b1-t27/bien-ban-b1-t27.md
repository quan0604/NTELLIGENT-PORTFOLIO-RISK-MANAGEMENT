# Biên bản QA · B1/T27 — đa thị trường, đa tiền tệ (PR #81)

- Người kiểm: QA_TESTER độc lập (TV1).
- Biên bản trước (giữ nguyên): lượt 1 [`../../qa-l4-l6-bao-cao.md`](../../qa-l4-l6-bao-cao.md), lượt 2 [`../luot-2/bien-ban-luot-2.md`](../luot-2/bien-ban-luot-2.md), lượt 3 [`../luot-3/bien-ban-luot-3.md`](../luot-3/bien-ban-luot-3.md).
- Hồ sơ tác giả: `docs/tv1/g-ui1/ban-giao-b1-t27.md` tại chính head được kiểm.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`.

## 0. Verdict

| Hạng mục | SHA checkout | SHA nền | Tree | CI chuẩn | Kết quả | Verdict |
|---|---|---|---|---|---|---|
| B1/T27 · PR #81 | `d9ccb17b49073b4a2051f11c1fdcb4e99894a452` | `81bac9680ea76297bfdf143ca615d42ab2cacde2` (`origin/main`, chứa PR #82; base không đổi trong phiên) | `ad8ffc7a2197fcb9201e2a479a897d6bff311038` | **PASS 6/6** (run [47803452494](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47803452494), conclusion success) | v2 **27/27**, API đối chiếu **4/4**, v1 **14/14**, cổng frontend 281/281 + build/offline/typecheck đạt | **PASS** |

- Head hiện tại **đã chứa** `origin/main` (merge-base = `81bac96`), nên ứng viên nghiệm thu là chính head `d9ccb17`; không phải dựng cây ghép bổ sung. `origin/main` giữ nguyên `81bac96` trong suốt lượt kiểm.
- Không có FAIL/SKIP ở các bộ nghiệm thu. Không có lỗi sản phẩm cần báo; các điều chỉnh trong phiên đều ở phía ca QA (mục 6).

## 1. Mốc và phạm vi

| Thành phần | Giá trị |
|---|---|
| SHA nền (merge-base với `origin/main`) | `81bac9680ea76297bfdf143ca615d42ab2cacde2` |
| Head / checkout | `d9ccb17b49073b4a2051f11c1fdcb4e99894a452` (nhánh `tv1/g-ui2-da-tien-te`, PR #81) |
| Tree | `ad8ffc7a2197fcb9201e2a479a897d6bff311038` |
| Commit mã nguồn trên nhánh | `5568bbc` (docs `d9ccb17`) |
| Stack | HTTPS v2 (`VITE_UI_V2=true`), project `iprm-b1-qa`, seed `demo-seed.sh` + `frontend/e2e/provision-b1.py` |
| Viewport | B1: Playwright mặc định **Desktop Chrome 1280×720** cho cả 4 ca FX và 3 ca B1 cũ; L3 chạy thêm **mobile 390×844** × light/dark. Không có ca mobile riêng cho B1 (đúng hồ sơ mục 5). |

## 2. Cổng frontend (local) và CI

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **281 PASS / 0 FAIL / 0 SKIP** (23 tệp) | [`bang-chung/b1-static.log`](bang-chung/b1-static.log) |
| `npm run build` / `npm run build:v2` | exit 0 / exit 0 | như trên |
| `npm run check:offline` | exit 0 (0 URL ngoài) | như trên |
| `npm run test:e2e:typecheck` | exit 0 | như trên |
| CI chuẩn 6/6 | **PASS** — run [47803452494](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47803452494): Backend, Frontend, FX-0, Demo v2, ps1, Gói nộp | — |

## 3. Danh sách ca đã chốt trước khi chạy

`npx playwright test --list` (`IPRM_E2E_V2=on`): **27 test / 6 tệp** — log [`bang-chung/b1-list.log`](bang-chung/b1-list.log).

| Spec | Số ca | Nội dung |
|---|---|---|
| `v2-da-tien-te-fx.e2e.ts` | 4 | FX-1, FX-2, FX-3, cùng symbol hai sàn (mới của B1) |
| `v2-da-tien-te.e2e.ts` | 3 | B1 đã có: tạo danh mục VND + đổi ngoại tệ; chọn sàn/lọc mã/phí; đa tiền seed + phân bổ |
| `v2-danh-muc-giu-lua-chon.e2e.ts` | 5 | L3 4 biến thể + **T10** |
| `v2-giao-dich-l4.e2e.ts` | 4 | L4 4/4, gồm **T07(a)** |
| `v2-rui-ro-l5.e2e.ts` | 8 | L5/T13 |
| `v2-truy-cap-l6.e2e.ts` | 3 | L6 2 + **F4** |

## 4. FX — đối chiếu kỳ vọng → API → UI

Nguồn kỳ vọng: bảng FX trong hồ sơ (lời giải tay). Đơn vị VND trừ khi ghi khác; ngày chốt FX-1/FX-2 `2026-11-04`, FX-3 D1 `2026-11-02`, D2 `2026-11-03`, D8 `2026-11-11`.

### 4.1 Bảng đối chiếu

| Hạng mục | Kỳ vọng | API (QA đo) | UI (ca chính thức) | Kết quả |
|---|---|---|---|---|
| FX-1 phí mua / phí bán / thuế | 37.500 / 18.000 / 12.000 | Áp biểu phí XSTC khi lưu (không nhập tay) | Preview form hiện `37.500 VND`, `18.000 VND`, `12.000 VND` | PASS |
| FX-1 cash / giá vốn / lãi thực hiện | 86.932.500 / 15.022.500 / 1.955.000 | `cash=86932500`, `positions[0].cost_basis=15022500`, `realized_pnl=1955000` | Bảng nắm giữ/Lịch sử hiện đúng ba số kèm `VND` | PASS |
| FX-1 NAV / lãi chưa thực hiện | 104.932.500 / 2.977.500 | `nav=104932500`, `unrealized_pnl=2977500` | Tổng quan hiện `104.932.500 VND`, `+2.977.500 VND` | PASS |
| FX-2 cash / giá vốn / lãi / NAV / lãi chưa TH | 35.456.250 / 16.024.000 / 1.480.250 / 57.456.250 / 5.976.000 | khớp cả năm (`nav=57456250`, `realized_pnl=1480250`, `unrealized_pnl=5976000`, `cost_basis=16024000`) | UI hiện đúng, lịch sử `Cổ tức cổ phiếu · XSTC` | PASS |
| FX-2 asset_id | id của DIV/XSTC từ `/assets` | payload thật dùng `asset_id=34` (id runtime trên stack QA; hồ sơ ghi 39 — id phụ thuộc thứ tự seed, ca đối chiếu động) | Ca chính thức bắt payload POST và so với `/assets` | PASS |
| FX-3 số dư / cash_total_base | 5.000 USD / 129.500.000 VND | `cash_by_currency=[USD 5000.00, amount_base 129500000]`, `cash_total_base=129500000` | Dòng tiền mặt hiện `5.000,00 USD` + `129.500.000 VND` | PASS |
| FX-3 NAV D1 / D2 | 254.000.000 / 271.950.000 | `nav=254000000` (11-02) / `271950000` (11-03) | Date picker 11-02/11-03 hiện đúng | PASS |
| FX-3 lãi giá / FX vị thế / FX tiền | 12.950.000 / 2.500.000 / 2.500.000 | `unrealized_price_gain_base=12950000`, `unrealized_fx_gain_base=2500000`, `cash_fx_gain_base=2500000` | Ba thẻ Tổng quan hiện `+12.950.000 VND` và hai `+2.500.000 VND` | PASS |
| FX-3 D8 | `missing_fx`, NAV null, `USD/VND · 2026-11-11` | `data_status=missing_fx`, `nav=null`, `cash_total_base=null`, `missing_fx=[{base:USD, quote:VND, date:2026-11-11}]` | Date 11-11 hiện “Thiếu tỷ giá tại ngày chốt”, `USD/VND · 2026-11-11`, NAV `—` | PASS |
| Cùng mã khác sàn | hai asset_id khác nhau; payload đúng id; lịch sử tách dòng | `/assets?q=DUP` → XNYS `36`, XNAS `37`; hai POST dùng đúng id; lịch sử 2 dòng `exchange_mic` XNYS/XNAS | Đổi sàn làm sạch lựa chọn (`#transaction-asset` = rỗng), lịch sử `DUP · XNYS` và `DUP · XNAS` | PASS |

### 4.2 Nguồn bằng chứng FX

- **UI (chính thức):** 7 ca B1 chạy trên API thật — [`bang-chung/b1-v2-b1specs.log`](bang-chung/b1-v2-b1specs.log) (4 ca FX + 3 ca B1 cũ, 7/7 PASS).
- **API (QA bổ sung):** [`spec/v2-qa-b1-api-doi-chieu.e2e.ts`](spec/v2-qa-b1-api-doi-chieu.e2e.ts) dựng đúng chuỗi giao dịch qua API và khẳng định các con số ở bảng trên — 4/4 PASS, log [`bang-chung/b1-api-doi-chieu.log`](bang-chung/b1-api-doi-chieu.log) (in `valuation`/`holdings`/`transactions` thực tế).
- **Lời giải tay FX-2 (đối chiếu):** nạp 50.000.000 → mua 1.000 DIV @20.000 (phí 30.000) → cổ tức 250 → bán 250 @22.000 (phí 8.250, thuế 5.500). Tiền mặt = 50.000.000 − 20.030.000 + 5.486.250 = **35.456.250**; giá vốn còn 1.000 CP = **16.024.000**; lãi thực hiện = 5.500.000 − 13.750 − 4.006.000 = **1.480.250**; NAV = 22.000.000 + 35.456.250 = **57.456.250**; lãi chưa TH = 22.000.000 − 16.024.000 = **5.976.000** — API và UI khớp.
- **`price_date`:** fixture FX-3 **không** tạo carry-forward (XYZ có giá mỗi phiên; `carry_forward=[]` tại D1/D2/D8 — xem log API). Việc hiển thị `price_date` của giá phiên trước chỉ được kiểm ở **mức thành phần**: test “hiển thị tiền VND, giá phiên trước và số dư theo từng đồng tiền” khẳng định `100,00 USD · 2026-10-22` trong khối carry-forward — PASS, log [`bang-chung/b1-price-date-component.log`](bang-chung/b1-price-date-component.log). Đây là mức kiểm component, không phải ca trình duyệt trên dữ liệu FX-3.

## 5. Hồi quy

### 5.1 v2 — 27/27 PASS (PASS/FAIL/SKIP theo spec)

| Spec | PASS | FAIL | SKIP |
|---|---|---|---|
| `v2-da-tien-te-fx.e2e.ts` (FX-1, FX-2, FX-3, DUP) | 4 | 0 | 0 |
| `v2-da-tien-te.e2e.ts` (B1 cũ) | 3 | 0 | 0 |
| `v2-danh-muc-giu-lua-chon.e2e.ts` (L3 4 + **T10**) | 5 | 0 | 0 |
| `v2-giao-dich-l4.e2e.ts` (**L4 4/4, gồm T07(a)**) | 4 | 0 | 0 |
| `v2-rui-ro-l5.e2e.ts` | 8 | 0 | 0 |
| `v2-truy-cap-l6.e2e.ts` (L6 2 + **F4**) | 3 | 0 | 0 |

- Log: [`bang-chung/b1-v2-b1specs.log`](bang-chung/b1-v2-b1specs.log) (7 ca B1), [`bang-chung/b1-v2-groupa-a.log`](bang-chung/b1-v2-groupa-a.log) (17 ca L3+L4+L5), [`bang-chung/b1-v2-l6.log`](bang-chung/b1-v2-l6.log) (3 ca L6). Chạy theo nhóm, restart edge giữa nhóm do giới hạn 5 đăng nhập/phút/IP.
- **Bốn ca L4:** T17-13a/d/e PASS; **T07(a)** PASS (gửi lại cùng khóa/payload, `Idempotent-Replayed: true`, sổ +1 dòng); T07(b) PASS; bổ sung L4 (rút/409/phân trang/đổi danh mục) PASS.
- **T10** PASS; **F4** PASS trên head B1.

### 5.2 v1 — 14/14 PASS trên bộ dữ liệu tách khỏi fixture B1

Fixture B1 thêm giá 11-xx làm “phiên giá mới nhất toàn kho” lệch khỏi 10-23 mà bộ v1 dùng. Vì vậy, sau khi chạy xong toàn bộ v2 trên stack `iprm-b1-qa`, QA đã **xóa dữ liệu fixture B1** (12 dòng giá ABC/DIV/XYZ + 2 dòng tỷ giá USD/VND 11-02/11-03), xác nhận `max(session_date)=2026-10-23`, chạy lại `provision-portfolio.py` (AAPL carry 20–23/10) và `provision-risk.py`, rồi chạy v1 trên cùng stack (không dựng stack thứ hai). Kết quả:

| Spec | PASS | FAIL | SKIP |
|---|---|---|---|
| `access.e2e.ts` | 2 | 0 | 0 |
| `portfolio.e2e.ts` | 4 | 0 | 0 |
| `risk.e2e.ts` | 8 | 0 | 0 |

Log: [`bang-chung/b1-v1.log`](bang-chung/b1-v1.log).

## 6. Ghi chú điều chỉnh phía QA (không phải lỗi sản phẩm)

1. **QA API spec — tên trường `exchange_mic`:** lần chạy đầu khẳng định nhầm `exchange` (API trả `exchange_mic`); dữ liệu đúng (DUP XNYS 36 / XNAS 37). Đã sửa ca, chạy lại 4/4.
2. **Giới hạn đăng nhập:** QA API spec đăng nhập theo từng fixture → 429 ở ca thứ 4; đã chuyển sang đăng nhập dùng chung 1 lần (`beforeAll`) và restart edge, chạy lại 4/4.
3. **ID tài sản phụ thuộc stack:** DIV:XSTC = 34, ABC = 32, XYZ = 35, DUP = 36/37 trên stack QA; hồ sơ ghi 39. Các ca chính thức đối chiếu **động** với `/assets`, không hard-code.
4. Log đã rà: không chứa mật khẩu, cookie, CSRF hay email cá nhân; dữ liệu là danh mục tổng hợp.

## 7. Phụ lục bằng chứng

| Tệp | Nội dung |
|---|---|
| [`bang-chung/b1-static.log`](bang-chung/b1-static.log) | Cổng frontend: 281/281, build v1/v2, offline, typecheck |
| [`bang-chung/b1-list.log`](bang-chung/b1-list.log) | `playwright test --list`: 27 test / 6 tệp |
| [`bang-chung/b1-v2-b1specs.log`](bang-chung/b1-v2-b1specs.log) | 7 ca B1 (FX-1/2/3, DUP + 3 ca cũ) |
| [`bang-chung/b1-v2-groupa-a.log`](bang-chung/b1-v2-groupa-a.log) | 17 ca L3/T10 + L4 + L5 |
| [`bang-chung/b1-v2-l6.log`](bang-chung/b1-v2-l6.log) | 3 ca L6 (2 gốc + F4) |
| [`bang-chung/b1-api-doi-chieu.log`](bang-chung/b1-api-doi-chieu.log) | QA API: số liệu FX-1/FX-2/FX-3/DUP thực tế |
| [`bang-chung/b1-price-date-component.log`](bang-chung/b1-price-date-component.log) | Component test `price_date` trong khối carry-forward |
| [`bang-chung/b1-v1.log`](bang-chung/b1-v1.log) | v1 14/14 sau khi tách dữ liệu B1 |
| [`spec/v2-qa-b1-api-doi-chieu.e2e.ts`](spec/v2-qa-b1-api-doi-chieu.e2e.ts) | Spec QA đối chiếu API (4 ca) |

## 8. Điều kiện áp dụng

- Mọi kết quả gắn với head `d9ccb17`/tree `ad8ffc7` và nền `81bac96`. Nếu head hoặc `origin/main` đổi, phải chạy lại `--list` và các bộ ca tương ứng trên head/cây mới; không tái dùng số liệu này.
- CI 6/6 nêu ở mục 0 là của đúng head `d9ccb17` (run 47803452494). CI không có job Playwright; các kết quả Playwright trong biên bản là lượt chạy HTTPS cục bộ của QA trên stack nêu ở mục 1.
- Quyết định merge thuộc Leader.
