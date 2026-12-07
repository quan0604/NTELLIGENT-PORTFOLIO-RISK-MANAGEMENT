# Biên bản QA lượt 3 · Nhóm A — #80 (T10) và cây ghép bốn PR

- Người kiểm: QA_TESTER độc lập (TV1).
- Biên bản trước (giữ nguyên): lượt 1 [`../../qa-l4-l6-bao-cao.md`](../../qa-l4-l6-bao-cao.md) (commit `c57242e`), lượt 2 [`../bien-ban-luot-2.md`](../luot-2/bien-ban-luot-2.md) (commit `efa7605`).
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`; seed `demo-seed.sh` + `provision-portfolio.py` + `provision-risk.py`. Không dùng API giả lập.
- Nguyên tắc: bằng chứng gắn theo từng SHA/tree; lượt 1–2 giữ nguyên giá trị cho các head/tree cũ.

## 0. Verdict

| Hạng mục | Head / tree đã kiểm | CI chuẩn | E2E | Verdict |
|---|---|---|---|---|
| #80 · T10 | `d69e3c766c2c066a34288ee37c627e6cad1f4ff9` · tree `b99f261e0607e8957bd97655f8968ea3ed13ea9f` | **PASS 6/6** (run [47761541501](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47761541501), kết luận run = success) | **5/5 PASS** (Danh mục v2, gồm T10); test thành phần 192/192 | **PASS** |
| Cây ghép bốn PR (#77→#78→#79→#80) | merge `3024e5745c078603d45135897d2f0c71327479e4` · tree `6f0c4cfdc5778307c771b7bc7ffe140a583b1eb3` (nền `245b54f1…`) | CHƯA KIỂM TRÊN CI (merge cục bộ, chưa push); tương đương Frontend cục bộ: **261/261** test, build v1/v2, offline, typecheck đạt | v2 **20/20**; F4 QA 1/1; liên tuyến 1/1; v1 **14/14** | **PASS** (kèm ghi chú CI) |

Không có SKIP. T10 đạt trên cây mới → bảng đối chiếu 14 kịch bản v1↔v2 đủ 14/14 (mục 4).

## 1. Mốc kiểm

### 1.1 #80

| Thành phần | Giá trị |
|---|---|
| SHA nền | `245b54f1c19312a587918915a6a88e1afb7afb5a` |
| Head / checkout | `d69e3c766c2c066a34288ee37c627e6cad1f4ff9` (branch `tv1/g-ui1-t10-hieu-suat-thieu-gia`, Draft PR #80) |
| Tree | `b99f261e0607e8957bd97655f8968ea3ed13ea9f` |
| Thay đổi | `frontend/src/v2/portfolio/sections.tsx` (+26/−4: `MissingPrices` nhận `title/titleId`; Hiệu suất render `performance.missing_prices`), `frontend/src/v2/portfolio/portfolio.test.tsx` (+39: 2 test mới), `frontend/e2e/v2-danh-muc-giu-lua-chon.e2e.ts` (+96: ca T10), hồ sơ `docs/tv1/g-ui1/t10-hieu-suat-thieu-gia.md` |

### 1.2 Cây ghép bốn PR

| Thành phần | Giá trị |
|---|---|
| Nền | `245b54f1c19312a587918915a6a88e1afb7afb5a` (`origin/main`, không đổi) |
| Đầu vào | #77 `0b8c35c981d3d0e3afb7f16c2cfad791670b643e` → #78 `7139a784d9b1c6d7767a35002550b9a345c62404` → #79 `3f23e9d1d8aeaad1f61752a7ef9ec94e2c9864c3` → #80 `d69e3c766c2c066a34288ee37c627e6cad1f4ff9` |
| Merge tạm | `941ffef` (#77, sạch) → `14f2ece` (#78, xung đột `App.tsx`) → `46298f6` (#79, xung đột `App.tsx`) → `3024e57` (#80, sạch) |
| Tree cuối | `6f0c4cfdc5778307c771b7bc7ffe140a583b1eb3` |
| **Xung đột** | Chỉ `frontend/src/v2/App.tsx`, hai lần (khi ghép #78 và #79), cùng dạng: khối tuyến L4/L5 (nhánh merge) vs khối điều kiện "trang chờ" có guard `adminRoute` (#79). Cách ghép: giữ cả hai — tuyến `giao-dich`, `rui-ro`, `ho-so-rui-ro` trong `SignedInShell` với guard `!adminRoute && current?.id === …`; điều kiện chờ loại trừ ba tuyến này. #80 không xung đột. |
| Leader chốt | Đã báo Leader kèm hai hunk; Leader chọn **"Dùng cách ghép đã xử lý"** (giữ cách hợp tuyến như cây L4–L6 lượt 2) trước khi dùng cây làm bằng chứng. |
| Ghi chú | Cây cục bộ, không push. Diff `main…3024e57` chỉ chạm `frontend/**` và `docs/tv1/**`. |

## 2. #80 · T10

### 2.1 Cổng tĩnh và CI

| Cổng | Kết quả | Log |
|---|---|---|
| `npm test` | **192 PASS / 0 FAIL / 0 SKIP** (17 tệp; nền main 190 + 2 test mới của #80) | [`bang-chung/l3-pr80-static.log`](bang-chung/l3-pr80-static.log) |
| Build v1 / Build v2 / offline / typecheck E2E | exit 0 / 0 / 0 / 0 | như trên |
| Test thành phần `portfolio.test.tsx` | **31/31 PASS**, gồm “không hiện khối giá thiếu trong kỳ khi danh sách rỗng” và “khối thiếu giá của Định giá và Hiệu suất có tiêu đề, ID truy cập riêng” | [`bang-chung/l3-pr80-components.log`](bang-chung/l3-pr80-components.log) |
| CI chuẩn | **6/6 PASS** (run [47761541501](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47761541501): Backend, Frontend, FX-0, Demo v2, ps1, Gói nộp — kết luận run = success) | — |

### 2.2 Spec Danh mục v2 trên HTTPS

- Chạy `frontend/e2e/v2-danh-muc-giu-lua-chon.e2e.ts` với `VITE_UI_V2=true`, `IPRM_E2E_V2=on`: **5/5 PASS** — 4 ca giữ T17 (desktop/mobile × light/dark) + **T10**.
- Log: [`bang-chung/l3-pr80-v2-danhmuc.log`](bang-chung/l3-pr80-v2-danhmuc.log).

**T10 — bằng chứng chi tiết (chạy thêm spec QA độc lập để ghi request/response/UI):**

```
[T10] valuation.as_of=2026-10-23 (lần sau: 2026-10-23)
[T10] request=/api/v1/portfolios/<id>/performance?period=ALL&as_of=2026-10-23
[T10] response: portfolio_id=<đúng danh mục>, as_of="2026-10-23", period={type:"ALL",start:"2026-10-12",end:"2026-10-23"}
       data_status="missing_prices"
       twr={value:null, status:"missing_prices", reason:"missing_prices", observations:8}
       missing_prices=[{symbol:"AAPL", date:"2026-10-12"}], missing_prices_total=1
[T10] UI: số khớp "AAPL · 2026-10-12" = 1; thẻ TWR hiện "—" + "Thiếu giá đóng cửa để tính kết quả."
       khối "Giá thiếu trong kỳ hiệu suất" hiện "AAPL · 2026-10-12"
```

- Request đúng danh mục, `period=ALL`, `as_of` lấy từ phản hồi định giá (cả lần tải đầu và lần đổi kỳ đều `2026-10-23`).
- API đúng hợp đồng: `twr.value=null`, `twr.reason=missing_prices`, cặp `AAPL · 2026-10-12`.
- UI đạt: TWR `—` kèm lý do; cặp mã/phiên nằm trong khối **“Giá thiếu trong kỳ hiệu suất”**.
- Log: [`bang-chung/l3-pr80-t10-evidence.log`](bang-chung/l3-pr80-t10-evidence.log).

**Ghi chú kỹ thuật (bằng chứng tên/ID truy cập riêng):** ca QA độc lập ban đầu dùng `getByRole("region", { name: "Hiệu suất" })` không `exact` và bị strict-mode vì khối mới có tên truy cập **“Giá thiếu trong kỳ hiệu suất”** (chứa chuỗi “hiệu suất”) — đúng như thiết kế; đã đổi sang `exact: true` cho ca QA. Test thành phần xác nhận `id="v2-valuation-missing-prices-title"` và `id="v2-performance-missing-prices-title"` cùng `aria-labelledby` tương ứng, hai khối cùng xuất hiện không trùng tên/ID; khối Hiệu suất ẩn khi danh sách rỗng.

**Verdict #80: PASS.**

## 3. Cây ghép bốn PR

| Lượt | Kết quả | Log |
|---|---|---|
| Cổng tĩnh (tương đương job Frontend) | **261 PASS / 0 FAIL / 0 SKIP** (22 tệp); build v1/v2 exit 0; offline 0; typecheck 0 | [`bang-chung/l3-integ-static.log`](bang-chung/l3-integ-static.log) |
| v2 chính thức **20/20** | L3 **5** (4 giữ T17 + T10) + L4 **4** + L5 **8** + L6 **3** (2 gốc + F4 tác giả) | [`bang-chung/l3-integ-v2-a.log`](bang-chung/l3-integ-v2-a.log) (17 ca), [`bang-chung/l3-integ-v2-b.log`](bang-chung/l3-integ-v2-b.log) (3 ca) |
| Ca F4 độc lập của QA | **1/1 PASS** — B về `#/khung`, hết `?p=X`, 0 request chạm X; cả luồng đăng xuất→đăng nhập và luồng đăng nhập mới từ hash cũ | [`bang-chung/l3-integ-f4-qa.log`](bang-chung/l3-integ-f4-qa.log) |
| Liên tuyến SessionProvider | **1/1 PASS** — ghi giao dịch đúng danh mục + CSRF; Rủi ro đúng `portfolio_id`; lưu hồ sơ 200 + reload giữ giá trị; đăng xuất A → đăng nhập B sạch trạng thái cũ | [`bang-chung/l3-integ-crossroute.log`](bang-chung/l3-integ-crossroute.log) |
| v1 hồi quy (build v1 cùng cây) | **14/14 PASS** (Access 2, Portfolio 4, Risk 8) | [`bang-chung/l3-integ-v1.log`](bang-chung/l3-integ-v1.log) |
| CI của cây ghép | **CHƯA KIỂM TRÊN CI** — merge cục bộ chưa push; backend không đổi so với main | — |

**Verdict cây ghép bốn PR: PASS** (kèm ghi chú CI và xác nhận cách ghép của Leader).

## 4. Bảng đối chiếu 14 kịch bản v1 gốc ↔ v2 (cập nhật trên cây ghép bốn PR)

T10 đạt trên cây mới nên ghi đủ **14/14 kịch bản tương đương**. Bảng này cập nhật ô T10 so với lượt 2 (trước đây FAIL).

| # | Kịch bản v1 (spec) | Ca/assertion v2 tương ứng | Kết quả trên cây `3024e57`/`6f0c4cf` |
|---|---|---|---|
| 1 | T17-13c · người dùng thường vào quản trị rồi đăng xuất | `v2-truy-cap-l6.e2e.ts:88` | PASS |
| 2 | T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại | `v2-truy-cap-l6.e2e.ts:52` | PASS |
| 3 | T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán | `v2-giao-dich-l4.e2e.ts:129` | PASS |
| 4 | T07 · mất phản hồi sau khi API ghi và gửi lại | `v2-giao-dich-l4.e2e.ts:161` | PASS |
| 5 | T07 · danh mục trống, form lỗi và mua ngoài phiên | `v2-giao-dich-l4.e2e.ts:220` | PASS |
| 6 | T10 · Dashboard hiển thị vị thế có phiên thiếu giá | `v2-danh-muc-giu-lua-chon.e2e.ts:130` — request `performance?period=ALL&as_of=<định giá>`; API `twr.value=null`/`reason=missing_prices`/`AAPL · 2026-10-12`; UI TWR `—` + khối “Giá thiếu trong kỳ hiệu suất” nêu đúng cặp | **PASS** |
| 7 | T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | `v2-rui-ro-l5.e2e.ts:110` | PASS |
| 8 | T13 · mở Rủi ro từ Dashboard và đối chiếu cùng kỳ, as_of | `v2-rui-ro-l5.e2e.ts:137` (màn Danh mục hợp nhất; Dashboard v2 riêng không tồn tại) | PASS |
| 9 | T13 · chỉ số đủ 20 lợi suất khớp getRisk | `v2-rui-ro-l5.e2e.ts:158` | PASS |
| 10 | T13 · lịch sử ngắn hiện — kèm lý do | `v2-rui-ro-l5.e2e.ts:176` | PASS |
| 11 | T13 · thiếu giá hiện — cặp mã/phiên | `v2-rui-ro-l5.e2e.ts:192` | PASS |
| 12 | T13 · NAV bằng 0 hiện bảng rỗng và lý do | `v2-rui-ro-l5.e2e.ts:215` | PASS |
| 13 | T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | `v2-rui-ro-l5.e2e.ts:230` | PASS |
| 14 | T13 · lỗi 404 khi mở danh mục không tồn tại | `v2-rui-ro-l5.e2e.ts:256` | PASS |

## 5. Trạng thái mục F (không đổi)

| Mục | PR | Trạng thái | Bằng chứng |
|---|---|---|---|
| F1 | #77 | ĐÓNG | lượt 2 (spec 100,40; 8/8 v2; v1 14/14) |
| F2 | #77 | ĐÓNG | lượt 2 (locator scope; ca 422/409 xanh) |
| F3 | #78 | ĐÓNG | lượt 2 (hợp đồng v1 26/26 + v2 34/34) |
| F4 | #79 | ĐÓNG | lượt 2 + lượt 3 (F4 QA 1/1 trên cây bốn PR) |

## 6. Điều kiện áp dụng

- #80: gắn với head `d69e3c7`/tree `b99f261`; cây ghép: gắn với merge `3024e57`/tree `6f0c4cf` và bốn head ở mục 1.2. Nếu head hoặc `main` đổi, phải chạy lại ca tương ứng và dựng lại cây; không tái dùng số liệu này.
- CI cây ghép: muốn có CI 6/6 cho cây tích hợp cần push nhánh tích hợp (hiện chỉ kiểm cục bộ). Phần backend của CI kế thừa từ main/bốn head vì backend không đổi.
- #80: CI run `47761541501` kết thúc **success 6/6** trước khi chốt biên bản.
- Cách ghép `App.tsx` đã được Leader chốt trước khi dùng cây làm bằng chứng (mục 1.2).

## 7. Phụ lục bằng chứng lượt 3

| Tệp | Nội dung |
|---|---|
| [`bang-chung/l3-pr80-static.log`](bang-chung/l3-pr80-static.log) | Cổng tĩnh #80: 192 test, build v1/v2, offline, typecheck |
| [`bang-chung/l3-pr80-components.log`](bang-chung/l3-pr80-components.log) | Test thành phần `portfolio.test.tsx` 31/31, gồm 2 test mới của T10 |
| [`bang-chung/l3-pr80-v2-danhmuc.log`](bang-chung/l3-pr80-v2-danhmuc.log) | Spec Danh mục v2 5/5 trên #80 |
| [`bang-chung/l3-pr80-t10-evidence.log`](bang-chung/l3-pr80-t10-evidence.log) | T10: request/response/UI chi tiết |
| [`bang-chung/l3-integ-static.log`](bang-chung/l3-integ-static.log) | Cây ghép: 261 test, build/offline/typecheck |
| [`bang-chung/l3-integ-v2-a.log`](bang-chung/l3-integ-v2-a.log), [`bang-chung/l3-integ-v2-b.log`](bang-chung/l3-integ-v2-b.log) | Cây ghép: v2 20/20 (17 + 3) |
| [`bang-chung/l3-integ-f4-qa.log`](bang-chung/l3-integ-f4-qa.log) | Cây ghép: F4 QA 1/1 |
| [`bang-chung/l3-integ-crossroute.log`](bang-chung/l3-integ-crossroute.log) | Cây ghép: liên tuyến 1/1 |
| [`bang-chung/l3-integ-v1.log`](bang-chung/l3-integ-v1.log) | Cây ghép: v1 14/14 |
