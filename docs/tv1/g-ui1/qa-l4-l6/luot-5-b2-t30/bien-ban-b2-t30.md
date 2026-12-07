# Biên bản QA · B2/T30 — nhập sao kê, theo dõi, bộ lọc, so sánh chỉ số (PR #83)

- Người kiểm: QA_TESTER độc lập (TV1).
- Biên bản trước (giữ nguyên): lượt 1–4 trong [`../..`](..) (`qa-l4-l6-bao-cao.md`, `luot-2/`, `luot-3/`, `luot-4-b1-t27/`).
- Hồ sơ tác giả: `docs/tv1/g-ui3/ban-giao-b2-t30.md` tại chính head được kiểm.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`, project `iprm-b2-qa`.

## 0. Verdict

| Hạng mục | SHA checkout | SHA nền | Tree | CI chuẩn | Kết quả | Verdict |
|---|---|---|---|---|---|---|
| B2/T30 · PR #83 | `e5fdec5e90bd5b69b630b71e2afb3870231c584d` | `d57c3e2e516af967e2dace232b3fa6041f7f4113` (`origin/main`, chứa PR #81; không đổi trong phiên) | `37994d466927a64a8efc7478576b74bc779dab59` | **PASS 6/6** (run [47825431997](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47825431997), conclusion success) | v2 **32/32** (5 B2 + 27 hiện có), QA bổ sung **5/5**, v1 **14/14**, cổng frontend 315/315 | **PASS** |

- Head đã chứa `origin/main` (merge-base `d57c3e2`), nên ứng viên nghiệm thu là chính head `e5fdec5`; không dựng cây ghép bổ sung.
- Không có FAIL/SKIP ở các bộ nghiệm thu. Hai nhánh tác giả chưa chạy Playwright đã được kiểm bổ sung (mục 4).

## 1. Mốc và phạm vi

| Thành phần | Giá trị |
|---|---|
| SHA nền | `d57c3e2e516af967e2dace232b3fa6041f7f4113` |
| Head / checkout | `e5fdec5e90bd5b69b630b71e2afb3870231c584d` (nhánh `tv1/g-ui3-sao-ke-theo-doi`, PR #83) |
| Tree | `37994d466927a64a8efc7478576b74bc779dab59` |
| Commit mã nguồn | `fbcf972` (docs `e5fdec5`) |
| Viewport | **Desktop Chrome 1280×720** cho cả 5 ca B2 và 4 ca FX/B1; L3 có thêm **mobile 390×844** × light/dark. Không có ca mobile riêng cho bốn màn B2 (đúng hồ sơ). |

## 2. Cổng frontend và CI

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **315 PASS / 0 FAIL / 0 SKIP** (28 tệp; nền 281 + B2 34) | [`bang-chung/b2-static.log`](bang-chung/b2-static.log) |
| `npm run build` / `build:v2` | exit 0 / exit 0 | như trên |
| `npm run check:offline` / `test:e2e:typecheck` | exit 0 / exit 0 | như trên |
| `playwright test --list` | v2 **32** ca / 6 tệp; v1 **14** ca / 3 tệp | chốt trước khi chạy |
| CI 6/6 | **PASS** (run [47825431997](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47825431997)) | — |

## 3. FX-4 · nhập sao kê — kỳ vọng → API → UI

Nguồn kỳ vọng: bảng FX-4 của hồ sơ; dữ liệu `docs/tv3/v2/fixtures/fx4_import.csv` (30 dòng).

| Hạng mục | Kỳ vọng | API (QA đo) | UI (ca chính thức) | Kết quả |
|---|---|---|---|---|
| Preview | 30 tổng / 25 hợp lệ / 5 lỗi | `rows_total=30`, `rows_ok=25`, `rows_error=5` | Khối xem trước hiện 30 / 25 / 5 | PASS |
| Dòng mẫu | Có nhãn “Mẫu tối đa 5 dòng đầu…” | `sample` = 5 phần tử | Nhãn đúng | PASS |
| 5 dòng lỗi | Dòng 26–30, đúng `external_id`, trường, lý do, mã | `[{row:26,E026,trade_date,non_trading_session},{27,E027,symbol,unknown_symbol},{28,E028,quantity,insufficient_quantity},{29,E029,quantity,invalid_quantity},{30,D001,external_id,duplicate_external_id}]` (kèm `message`) | Bảng lỗi hiện đúng dòng/`external_id`/mã; trường và lý do render từ API | PASS |
| `valid_only` | Ghi 25 dòng mới, tiền mặt cuối 500.068.580 VND | `status=committed`, `created=25`, `existing=0`, `reimport_new=0`, `final_cash=500068580`; sổ 25 dòng | “Đã ghi 25 dòng mới… 500.068.580 VND” | PASS |
| Nhập lại | 0 dòng mới, 25 dòng đã có, lịch sử 2 lô | `created=0`, `existing=25`; lô thứ hai `committed` | “0 dòng mới / 25 dòng đã có”; lịch sử 2 lô | PASS |
| Danh mục giấy | 403 `forbidden` | commit trả 403 | Alert “Danh mục giấy… không nhận ghi sao kê… (403 forbidden)” | PASS |
| `all_or_nothing` lô có lỗi | Báo thất bại, sổ giữ nguyên | HTTP 200, `status=failed`, `created=0`, 5 lỗi; transactions `0 → 0` | Chọn “Tất cả hoặc không gì” → alert “Không ghi dòng nào.” + danh sách lỗi; sổ 0 | PASS |
| Ngoài quyền | 404 | tài khoản B: `GET …/imports` → 404 `not_found`; commit lô → 404 | **Không tái hiện được qua shell**: `resolveSelectedId` bỏ `?p=` ngoài danh sách và chọn danh mục đầu tiên của B (xem mục 5) | PASS ở API; UI thuộc phạm vi test thành phần |

- Log UI chính thức: [`bang-chung/b2-v2-b2specs.log`](bang-chung/b2-v2-b2specs.log) (FX-4 2 ca + theo dõi + bộ lọc + FX-5 = 5/5).
- Log QA bổ sung (API + UI all_or_nothing): [`bang-chung/b2-qa-bo-sung.log`](bang-chung/b2-qa-bo-sung.log).
- Ca chính thức kiểm `Content-Type: multipart/form-data; boundary=…` trên request thật (không tự đặt header) — PASS.

## 4. FX-5 · so sánh chỉ số — kỳ vọng → API → UI

| Ca | Kỳ vọng | API (QA in) | UI | Kết quả |
|---|---|---|---|---|
| Chuẩn | β 1,20; α 0,50%; 25 cặp; cùng tiền USD; dữ liệu mô phỏng | `beta="1.20000000"`, `alpha="0.00504000"`, `observations=25`, `status=ok`, `converted_currency=null`, `is_simulated=true`, `series=25` | Beta 1,20; Alpha 0,50%; TE 3,55%; IR 0,14; “cùng tiền cơ sở USD”; “Dữ liệu mô phỏng”; biểu đồ 2 chuỗi, bảng 25 dòng khớp API | PASS |
| Chỉ số phẳng | β —, lý do `zero_variance`, vẫn 25 cặp | `beta=null`, `beta_reason="zero_variance"`, `observations=25`, `status=ok` | Beta — kèm “phương sai bằng 0”; TE 19,12%; “25 cặp quan sát” | PASS |
| 19 cặp | Thiếu quan sát, lý do riêng từng chỉ số | `observations=19`, `status=insufficient_data`, `beta_reason=alpha_reason="insufficient_observations"`, `beta=alpha=null` | Notice “Chưa đủ 20 cặp quan sát (hiện có 19 cặp)”; Beta/Alpha — kèm “cần tối thiểu 20 cặp” | PASS |

- Chuỗi biểu đồ: ca chính thức đối chiếu 2 `polyline` và bảng dữ liệu 25 dòng; QA API in `series=25` cho kỳ chuẩn. Ghi chú tiền tệ: `converted_currency=null` → UI hiện “cùng tiền cơ sở USD”; nhãn “Dữ liệu mô phỏng” theo `is_simulated=true`.
- Ca 19 cặp: lý do của **từng chỉ số** lấy từ `beta_reason`/`alpha_reason` tương ứng (API in cả hai = `insufficient_observations`).

## 5. Theo dõi và bộ lọc

### 5.1 Danh sách theo dõi

- **Ca chính thức** (`b2-v2-b2specs.log`): tạo danh sách, thêm `B2NP` (Thiếu giá) và `MSA` (giá `66.610 VND`, `as_of=2026-10-23`, sàn `XSTC`), đổi tên, bỏ `B2NP`, xóa danh sách — PASS. Payload thêm/bỏ dùng `asset_id` lấy từ `/assets`.
- **Bổ sung QA**: dựng hai danh sách A (MSA) và B (B2S01); giữ phản hồi quotes của A lại 1,2 giây, chuyển sang B; phản hồi A đến muộn **không ghi đè** — bảng vẫn hiện B, không còn MSA (`quotesAfterFetch`) — PASS.

### 5.2 Bộ lọc mã

- **Ca chính thức**: kết hợp sàn/loại/ngành/khoảng giá/mức thay đổi → request đúng tham số, `page=1`, `page_size=20`; 20 dòng trang 1, 5 dòng trang 2; không có cột Điểm/Khuyến nghị — PASS.
- **Bổ sung QA**: nhập `20.000`/`50.000`/`-1,5`/`1,5` → request `20000/50000/-1.5/1.5` (chuẩn hóa vi-VN); đang trang 2, đổi `price_min=21.000` → request `page=1`, `price_min=21000`; 422 `price_min > price_max` → thông báo “Bộ lọc chưa hợp lệ” nêu trường `price_min`; tiêu đề bảng gồm `Mã, Tên, Sàn, Loại, Ngành, Giá, Tiền, Thay đổi, Ngày chốt` (giữ phạm vi dữ liệu thị trường) — PASS.

## 6. Hồi quy — PASS/FAIL/SKIP theo spec

| Spec | PASS | FAIL | SKIP |
|---|---|---|---|
| `v2-sao-ke-theo-doi.e2e.ts` (B2: FX-4 ×2, theo dõi, bộ lọc, FX-5) | 5 | 0 | 0 |
| `v2-da-tien-te-fx.e2e.ts` + `v2-da-tien-te.e2e.ts` (B1) | 7 | 0 | 0 |
| `v2-danh-muc-giu-lua-chon.e2e.ts` (L3 4 + T10) | 5 | 0 | 0 |
| `v2-giao-dich-l4.e2e.ts` (L4 4, gồm T07(a)) | 4 | 0 | 0 |
| `v2-rui-ro-l5.e2e.ts` | 8 | 0 | 0 |
| `v2-truy-cap-l6.e2e.ts` (L6 2 + F4) | 3 | 0 | 0 |
| **Tổng v2 chính thức** | **32** | 0 | 0 |
| QA bổ sung `v2-qa-b2-bo-sung.e2e.ts` (FX-4 API, FX-5 API, quotes cũ, bộ lọc vi-VN, all_or_nothing UI) | 5 | 0 | 0 |
| v1: `access` 2, `portfolio` 4, `risk` 8 | 14 | 0 | 0 |

- Log v2: [`b2-v2-b2specs.log`](bang-chung/b2-v2-b2specs.log), [`b2-v2-b1.log`](bang-chung/b2-v2-b1.log), [`b2-v2-groupa.log`](bang-chung/b2-v2-groupa.log), [`b2-v2-l6.log`](bang-chung/b2-v2-l6.log). Chạy nhóm + restart edge do giới hạn 5 đăng nhập/phút/IP.
- **v1 trên dữ liệu riêng (cùng stack)**: sau v2, build lại frontend v1; xóa dữ liệu fixture B1/B2 khỏi kho giá (88 + 4 + 5 dòng giá ABC/DIV/XYZ, BMKFX5, B2S*, SPX sau 23/10; 2 dòng tỷ giá 11-02/11-03), xác nhận `max(session_date)=2026-10-23`, chạy lại `provision-portfolio.py` (AAPL carry) + `provision-risk.py`; **14/14 PASS** — log [`b2-v1.log`](bang-chung/b2-v1.log).

## 7. Phạm vi 404 UI (giới hạn có lý do)

- API: tài khoản B nhận **404 `not_found`** khi `GET /portfolios/{A}/imports` và khi commit lô của A (đã kiểm bằng request thật).
- UI: shell hiện tại **không tái hiện được** 404 qua `?p=` vì `resolveSelectedId` bỏ id không thuộc danh sách của tài khoản và chọn danh mục đầu tiên (`src/v2/portfolio/selection.ts`, hàm ở dòng 16–20). Vì vậy trạng thái UI 404 chỉ được kiểm ở **mức thành phần**: `import-model.test.ts` — “403 forbidden nói rõ danh mục giấy, 404 nói ngoài quyền” (message chứa “(404 not_found)”) — PASS, log [`bang-chung/b2-import-404-component.log`](bang-chung/b2-import-404-component.log).
- Ghi chú: một lượt chạy bổ sung đầu tiên sau bước v1 dùng nhầm bản build v1 (màn B2 không tồn tại) nên 3 ca UI timeout; đã build lại v2 và chạy lại 5/5 — không phải lỗi sản phẩm.

## 8. Mục chưa kiểm / hạn chế

1. **Mobile cho bốn màn B2**: chưa có ca; spec chạy desktop 1280×720 (đúng hồ sơ mục 6).
2. **404 UI qua shell**: không tái hiện được (mục 7); phạm vi API + thành phần.
3. **CI**: không có job Playwright; kết quả 6/6 ở mục 0 là của đúng head; Playwright chạy cục bộ trên stack nêu ở mục 1.
4. Trace/ảnh không bật; log đã rà, không chứa mật khẩu/cookie/CSRF/email cá nhân; dữ liệu là danh mục tổng hợp.

## 9. Phụ lục bằng chứng

| Tệp | Nội dung |
|---|---|
| [`bang-chung/b2-static.log`](bang-chung/b2-static.log) | Cổng frontend: 315/315, build v1/v2, offline, typecheck |
| [`bang-chung/b2-v2-b2specs.log`](bang-chung/b2-v2-b2specs.log) | 5 ca B2 chính thức |
| [`bang-chung/b2-qa-bo-sung.log`](bang-chung/b2-qa-bo-sung.log) | QA bổ sung: FX-4 API (lỗi 26–30, valid_only, nhập lại, all_or_nothing, 404), FX-5 API, quotes cũ, bộ lọc vi-VN, all_or_nothing UI |
| [`bang-chung/b2-v2-b1.log`](bang-chung/b2-v2-b1.log) | 7 ca B1 |
| [`bang-chung/b2-v2-groupa.log`](bang-chung/b2-v2-groupa.log) | 17 ca L3/T10 + L4 + L5 |
| [`bang-chung/b2-v2-l6.log`](bang-chung/b2-v2-l6.log) | 3 ca L6 (2 + F4) |
| [`bang-chung/b2-v1.log`](bang-chung/b2-v1.log) | v1 14/14 sau khi tách dữ liệu |
| [`bang-chung/b2-import-404-component.log`](bang-chung/b2-import-404-component.log) | Test thành phần 403/404 của luồng nhập |
| [`spec/v2-qa-b2-bo-sung.e2e.ts`](spec/v2-qa-b2-bo-sung.e2e.ts) | Spec QA bổ sung (5 ca) |

## 10. Điều kiện áp dụng

- Mọi kết quả gắn với head `e5fdec5`/tree `37994d4` và nền `d57c3e2`. Nếu head hoặc `origin/main` đổi, phải chạy lại `--list` và các bộ ca tương ứng trên head/cây mới.
- Quyết định merge thuộc Leader.
