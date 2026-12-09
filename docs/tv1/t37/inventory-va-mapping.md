# T37 · Inventory bộ kiểm trình duyệt v2 và mapping 14 kịch bản v1

- Nhánh: `tv1/t37-playwright-v2`
- Nền sau đồng bộ: `origin/main` = `f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e`, đã có #85/#89/#90; merge commit vào nhánh C1 là `7994ffb54fa9bf5a2aeea71abd0d595f4532ee11`.
- Head PR #87 trước lượt C1: `88cbfa72415992a51d2e8e2e83efe1fa7093d77f`.
- Lệnh lấy danh sách (chạy trong `frontend/`):
  - v1: `node ./node_modules/@playwright/test/cli.js test --list` → **14 ca / 3 tệp**
  - v2: `IPRM_E2E_V2=on node ./node_modules/@playwright/test/cli.js test --list` → **62 ca / 15 tệp** (xác nhận lại sau merge #85/#89/#90).
- Ghi chú môi trường: đường dẫn repo có `&` nên shim `npx playwright`/`npm run test:e2e` bị cmd cắt; dùng CLI qua `node` như trên (hoặc PowerShell có trích dẫn).
- Kiểm ngày theo #89: `as_of` mặc định là phiên XNYS không sau `min(giá mới nhất, hôm nay New York)`. Fixture `latestPricedSession` ngày 2026-10-23; test Dashboard/T10 đối chiếu thêm ngày API không vượt hôm nay New York (2026-12-09). Các ngày kỳ 2026-11 và ngày giấy 2026-12/2027 được truyền tường minh hoặc là ngày kết thúc nhóm, không kỳ vọng `as_of` mặc định tương lai.

## 1. Bảng 16 kịch bản v2

| # | Kịch bản | Spec hiện có | Loại | Fixture | Điều kiện PASS |
|---|---|---|---|---|---|
| 1 | Danh mục VND | `v2-da-tien-te.e2e.ts` · “B1 · tạo danh mục VND, ghi nạp và đổi ngoại tệ qua form v2” | Kế thừa B1 | demo seed + `provision-b1.py` (FX-1) | Mở đúng danh mục mới; nhãn `Danh mục · VND`; số theo định dạng vi-VN; dòng đổi ngoại tệ `25.400.000 VND` ↔ `1.000,00 USD`; nắm giữ hiện “Tiền mặt quy đổi” |
| 2 | Danh mục đa tiền | `v2-da-tien-te.e2e.ts` · “B1 · danh mục đa tiền seed …”; `v2-da-tien-te-fx.e2e.ts` · “B1/FX-3 … missing_fx” | Kế thừa B1 | FX-2, FX-3 (`provision-b1.py`) | Tiền theo từng đồng, tổng quy đổi, lãi giá/lãi tỷ giá, phân bổ Sàn/Tiền tệ; khi thiếu tỷ giá hiện `Thiếu tỷ giá tại ngày chốt` + `USD/VND · 2026-11-11` + `—` |
| 3 | Nhập sao kê | `v2-sao-ke-theo-doi.e2e.ts` · “FX-4 · nhập fx4_import.csv … nhập lại 0 dòng” | Kế thừa B2 | `docs/tv3/v2/fixtures/fx4_import.csv` + `provision-b2.py` | Xem trước 30/25/5 đúng mã lỗi từng dòng; ghi 25 dòng `500.068.580 VND`; nhập lại báo `0 dòng mới`/`25 dòng đã có` |
| 4 | Danh sách theo dõi | `v2-sao-ke-theo-doi.e2e.ts` · “theo dõi · tạo, đổi tên, thêm/bỏ mã …” | Kế thừa B2 | `provision-b2.py` (B2NP, MSA) | Thêm B2NP/MSA; MSA có giá `66.610 VND` ngày `2026-10-23`; B2NP “Thiếu giá”; bỏ B2NP cập nhật ngay |
| 5 | Bộ lọc | `v2-sao-ke-theo-doi.e2e.ts` · “bộ lọc · lọc kết hợp đúng tham số và phân trang” | Kế thừa B2 | 25 mã từ `provision-b2.py` | Query gửi đủ 8 tham số + `page=1&page_size=20`; trang 1 = 20 dòng, trang 2 = 5 dòng; nút sau bị khóa |
| 6 | So sánh chỉ số | `v2-sao-ke-theo-doi.e2e.ts` · “FX-5 · beta 1,20; ca phẳng và dưới 20 cặp …” | Kế thừa B2 | `fx5_benchmark.json` | Beta `1,20`, Alpha `0,50%`, TE `3,55%`, IR `0,14`; lý do `zero_variance` (phương sai 0) và `insufficient_observations` (19 cặp) |
| 7 | Giao dịch giấy khớp | `v2-b3-fx6.e2e.ts` · “FX-6 · ba tài khoản, khớp lệnh bằng worker thật …” | Kế thừa B3 | `fx6_paper.json`, `answers_v2.json` | Worker thật khớp; mỗi lệnh filled đúng `fill_session`/`fill_price`; sổ `source='paper'` đúng phí/thuế; chạy lại không thêm dòng |
| 8 | Giao dịch giấy bị từ chối | `v2-b3-paper.e2e.ts`; `v2-b3-fx6.e2e.ts` (lệnh B2) | Kế thừa B3 | như trên | `status=rejected`, `reject_reason=invalid_lot_size`, `transaction_id=null`; UI hiện lý do; số dòng sổ trước/sau giữ nguyên |
| 9 | Xếp hạng | `v2-b3-fx6.e2e.ts` | Kế thừa B3 | `answers_v2.json` (FX-6) | 3 dòng B→C→A; hạng, TWR, MDD, số giao dịch khớp đáp án; không có cột “Nắm giữ” |
| 10 | Cảnh báo | `v2-b3-fx7.e2e.ts` (2 ca) | Kế thừa B3 | `fx7_alerts.json` | 15 quy tắc; fired `8/0/1`, suppressed `1/1/0` đúng lý do; 9 sự kiện; lịch sử W-OVER; chạy lại 3 phiên không thêm sự kiện |
| 11 | Thông báo | `v2-b3-fx7.e2e.ts`; `v2-b3-bell-mock.e2e.ts` | Kế thừa B3 | `fx7_alerts.json` | Chuông 9 chưa đọc → đánh dấu 1 còn 8, tải lại vẫn 8; B 0 chưa đọc; phản hồi muộn của A không ghi đè B; ca mock kiểm tải/rỗng/lỗi/bàn phím |
| 12 | Báo cáo | `v2-b4.e2e.ts` · 2 ca FX-3 | Kế thừa B4 | `provision-b4.py`, `provision-b4-fx3-full.py` | POST 202 → queued → worker → done; tải tệp qua UI; **SHA-256 tệp = `file_sha256` API**, kích thước khớp; PDF/XLSX; ca lỗi 422/429 và poll queued→running→done/failed |
| 13 | Bật trợ lý AI | `v2-b4-ai-toggle.e2e.ts` · “B4 FX-8 · A bật/tắt … B thấy trạng thái của B” | **Mới** | demo seed (AAPL) + `IPRM_AI_PROVIDER=stub` | A: mặc định `GET /profile.assistant_enabled=false`, tóm tắt 403; bật → reload → tóm tắt 200; tắt → reload → 403; B phiên riêng thấy trạng thái của B, A không đổi |
| 14 | Tóm tắt AI ở stub | `v2-b4.e2e.ts` · “FX-8 · mặc định tắt, lưu bật qua Hồ sơ …” | Kế thừa B4 | `fx8`, stub | Câu miễn trừ **nguyên văn**; mỗi `statements[].fact_ids` dẫn đúng dữ kiện (giá trị/đơn vị/nguồn/ngày); usage, feedback `{summary_id, rating:up}` |
| 15 | Tin tức | `v2-b4.e2e.ts` · FX-8 (tab Tin tức) | Kế thừa B4 | `fx8`, stub | Mỗi bài: tóm tắt, nguồn, `href=source_url`, `rel=noopener noreferrer`; bài `is_simulated` có nhãn “Mô phỏng”; tab có miễn trừ |
| 16 | Quyền truy cập nhóm | `v2-b3-fx6.e2e.ts`; `v2-b3-paper.e2e.ts` | Kế thừa B3 | `fx6_paper.json` | Tài khoản ngoài nhóm: `GET /paper-groups/{id}/leaderboard` = 404 `not_found`; sau thu hồi thành viên UI hiện “Không tìm thấy nhóm.”; join lặp trả cùng portfolio giấy |

**Tổng hợp (C1):** bộ v2 = **62 ca / 15 tệp**, gồm **45 ca kế thừa B1–B4** + **1 ca T37** (kịch bản 13) + **16 ca C1**. Cả 16 kịch bản đều có ca; C1 bổ sung đủ 16 ca lỗi/quyền/thiếu dữ liệu/lặp ở mục 4, trong đó C1-16 kiểm trạng thái trợ lý theo GET `/api/v1/profile`.

## 2. Setup/fixture tái dùng theo gói B

| Gói | Ca | Setup dùng lại |
|---|---|---|
| B1 | `v2-da-tien-te*` | `provision-b1.py` nạp FX-1/FX-2/FX-3; đăng nhập admin 1 lần lấy `storageState` |
| B2 | `v2-sao-ke-theo-doi` | `provision.ts` → `provision-b2.py` (FX-4/FX-5, 25 mã); mỗi ca tự tạo danh mục/danh sách |
| B3 | `v2-b3-*` | `v2-b3-stack.ts`: `psql`, `psqlScript`, `workerOnce`, `createAdmin`, `writeBackendFile` |
| B4 | `v2-b4*` | `provision-b4.py` + `provision-b4-fx3-full.py`; `stackConfig()`; AI luôn `IPRM_AI_PROVIDER=stub` |

## 3. Mapping 14 kịch bản v1 sang v2 (dùng tiếp ở C4)

| # | v1 (`*.e2e.ts`) | v2 tương ứng | Ghi chú hành vi |
|---|---|---|---|
| 1 | `access` T17-13c người dùng thường vào quản trị rồi đăng xuất | `v2-truy-cap-l6` “T17-13c … mở thẳng quản trị, đăng xuất rồi tải lại (v2)” | Cùng kết quả: ẩn link, báo “Không có quyền truy cập”, logout 204, tải lại 401 |
| 2 | `access` T17-13b/d/e quản trị viên xem ba phần + tải lại | `v2-truy-cap-l6` “T17-13b/d/e … vùng quản trị … (v2)” | v2 gộp “Trạng thái đồng bộ” vào ba vùng; cùng 5 endpoint 200 trước/sau reload |
| 3 | `portfolio` T17-13a/d/e tạo danh mục, nạp, mua, Dashboard, bán | `v2-giao-dich-l4` “T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán …” | v2 tách Danh mục/Giao dịch; cùng số dư 498→737, giá vốn 100,40, 3 dòng sổ |
| 4 | `portfolio` T07 mất phản hồi, gửi lại cùng yêu cầu | `v2-giao-dich-l4` “T07(a) …” | Cùng idempotency-key + payload, `idempotent-replayed=true`, cùng id, 1 dòng |
| 5 | `portfolio` T07 danh mục trống, lỗi form, mua ngoài phiên | `v2-giao-dich-l4` “T07(b) …” | Cùng trạng thái rỗng, `aria-invalid`, 422 `non_trading_session` |
| 6 | `portfolio` T10 Dashboard có phiên thiếu giá | `v2-danh-muc-giu-lua-chon` “T10 · Hiệu suất Danh mục v2 … TWR —” | v2 dùng khối Hiệu suất + `missing_prices`; cùng cặp AAPL · 2026-10-12 |
| 7 | `risk` T13 mở từ chi tiết danh mục | `v2-rui-ro-l5` ca 1 | Cùng đối chiếu `getRisk` + “Dữ liệu mô phỏng” |
| 8 | `risk` T13 mở từ Dashboard, giữ kỳ/as_of | `v2-rui-ro-l5` ca 2 | v2 giữ kỳ 3M qua liên kết, cùng đối chiếu API |
| 9 | `risk` T13 đủ 20 lợi suất | `v2-rui-ro-l5` ca 3 | Cùng MSFT history, volatility `ok`, ≥20 quan sát |
| 10 | `risk` T13 lịch sử ngắn hiện — + lý do | `v2-rui-ro-l5` ca 4 | Cùng `insufficient_data`/`insufficient_observations` |
| 11 | `risk` T13 thiếu giá hiện cặp mã/phiên | `v2-rui-ro-l5` ca 5 | Cùng `missing_prices` + MDD `—` |
| 12 | `risk` T13 NAV bằng 0 | `v2-rui-ro-l5` ca 6 | Cùng bảng rỗng + “NAV bằng 0 tại ngày chốt.” |
| 13 | `risk` T13 21 mã, heatmap 20 | `v2-rui-ro-l5` ca 7 | Cùng “Hiển thị 20 / 21 mã”, ngành “Chưa phân loại” 4,76% |
| 14 | `risk` T13 404 danh mục không tồn tại | `v2-rui-ro-l5` ca 8 | Cùng “Không tải được dữ liệu rủi ro”, không nút Thử lại |

Kết luận mapping: giữ nguyên fixture và kỳ vọng nghiệp vụ; khác biệt chỉ ở tuyến/bố cục v2 (tách màn, khối Hiệu suất, thẻ Tóm tắt AI), đã ánh xạ theo hành vi người dùng và kết quả cuối.

## 4. Ca C1 bổ sung (16 ca)

Cột “Loại” theo nhóm ưu tiên: **Lỗi** (dữ liệu/HTTP sai), **Quyền** (truy cập/đối tượng), **Thiếu** (thiếu dữ liệu/Quan sát), **Lặp** (thao tác lặp/idempotent).

| # | Kịch bản | Spec · tên ca | Loại | Assertion riêng |
|---|---|---|---|---|
| C1-1 | 1 Danh mục VND | `v2-da-tien-te-fx` · “C1 · danh mục tên trống bị chặn tại form…” | Lỗi | `aria-invalid` + câu “Nhập tên danh mục.”; **0** POST `/portfolios`; số danh mục API không đổi |
| C1-2 | 2 Đa tiền | `v2-da-tien-te-fx` · “C1 · đổi ngoại tệ với tỷ giá không phải số…” | Lỗi | POST 422; `#transaction-fx-rate` `aria-invalid`; sổ còn 1 dòng; API `total=1` |
| C1-3 | 3 Nhập sao kê | `v2-sao-ke-theo-doi` · “C1 · nhập sao kê chế độ tất cả hoặc không gì…” | Lỗi | Báo “Không ghi dòng nào.” + 5 dòng lỗi; lô `failed` `rows_ok=0`; sổ 0 dòng |
| C1-4 | 3 Nhập sao kê | `v2-sao-ke-theo-doi` · “C1 · xác nhận ghi cùng lô lần hai…” | Lặp | Lần hai 409 `already_committed`; API `total=25` (không nhân đôi) |
| C1-5 | 4 Theo dõi | `v2-sao-ke-theo-doi` · “C1 · theo dõi: thêm cùng mã lần hai…” | Lặp | Thêm MSA hai lần vẫn **1 dòng**; đổi tên rỗng thì nút “Lưu tên” bị khóa |
| C1-6 | 6 So sánh | `v2-sao-ke-theo-doi` · “C1 · so sánh chỉ số trước khi đủ 20 cặp…” | Thiếu | API `insufficient_data`, `observations<20`, `beta=null`; UI nêu đúng số cặp và “—” + “tối thiểu 20 cặp” |
| C1-7 | 7 Giấy khớp | `v2-c1-paper-access` · “C1 · lệnh giấy số lượng không hợp lệ…” | Lỗi | POST 422; cảnh báo hiện; API danh sách lệnh **rỗng** |
| C1-8 | 8/16 Giấy · quyền nhóm | `v2-c1-paper-access` · “C1 · người ngoài nhóm đọc/đặt lệnh…” | Quyền | POST lệnh, GET lệnh, GET sổ đều **404 `not_found`**; sổ chủ nhóm không đổi |
| C1-9 | 10 Cảnh báo | `v2-c1-alerts-access` · “C1 · ngưỡng cảnh báo không phải số…” | Lỗi | POST 422; cảnh báo nêu `invalid_number`; 0 quy tắc được tạo |
| C1-10 | 10 Cảnh báo | `v2-c1-alerts-access` · “C1 · người dùng thường không đặt được `sync_failed`…” | Quyền | POST 403 `forbidden` + câu UI; `/admin/alerts/evaluate` cũng 403; 0 quy tắc |
| C1-11 | 10 Cảnh báo | `v2-c1-alerts-access` · “C1 · tắt rồi bật lại quy tắc…” | Lặp | Sau Tắt→Bật còn **1** quy tắc, `enabled=true` qua API |
| C1-12 | 11 Thông báo | `v2-c1-alerts-access` · “C1 · chưa đăng nhập không đọc được…” | Quyền | `/notifications` và `/alert-rules` trả **401**; UI chỉ hiện cổng đăng nhập, không thanh điều hướng/chuông |
| C1-13 | 12 Báo cáo | `v2-b4` · “C1 · báo cáo thuộc tài khoản khác…” | Quyền | B đọc danh sách và tải tệp của A đều **404 `not_found`** |
| C1-14 | 14 Tóm tắt AI | `v2-b4` · “C1 · tóm tắt AI khi thiếu dữ liệu…” | Thiếu | Tóm tắt 200; `data_gaps.length>0`; UI hiện “Dữ liệu còn thiếu” đúng câu và giữ miễn trừ nguyên văn |
| C1-15 | 15 Tin tức | `v2-b4` · “C1 · tin tức từ chối days ngoài 1..30…” | Lỗi | `days=0/31` → 422 `validation_error`; `days=30` → 200; tab Tin tức tải được, không cảnh báo, còn miễn trừ |
| C1-16 | 13 Trợ lý AI | `v2-b4-ai-toggle` · “GET /profile giữ công tắc sau reload và đổi tài khoản” | Quyền/Thiếu | A: GET/UI false → PATCH bật → reload GET/UI true → PATCH tắt → reload GET/UI false; cùng trình duyệt đăng nhập B, GET/UI phản ánh false của B. Ca **đã bật**, không còn điều kiện SKIP. |

`C1-16` chờ trực tiếp GET `/api/v1/profile` do UI phát ra ở mỗi lần tải lại/chuyển tài khoản, đối chiếu `assistant_enabled` trong response với radio đang chọn. Kết quả live chưa chạy: preflight RAM ngay trước R1 là 864 MB, dưới ngưỡng 3.072 MB; chi tiết ở `live-run-results-2026-12-09.md`.
