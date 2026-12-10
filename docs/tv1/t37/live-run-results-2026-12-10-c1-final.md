# Kết quả chạy live · C1 giai đoạn 2 (stack iprm-c1-final)

- **Ngày chạy:** 2026-12-10 (giờ Việt Nam, UTC+7).
- **Mã được kiểm:** `da521b3d164f8f145cdae675621ebd0250af403c` (nhánh `tv1/t37-c1-hoan-tat`, PR #87 vẫn Draft).
- **Cây (tree):** `bf02c45d7670f4b32eb8e77848ab87dae74edb96`.
- **Cha:** `191935e4f7e85610a38ae2c03d091b3110268c96`.
- **SHA nền:** `542cd1df036a9d6c7919a6a3fef9978fbc11b65c` (merge-base với `origin/main`).
- **Phạm vi commit này:** chỉ tài liệu. Không đổi `frontend/**`, `backend/**`, hợp đồng hay deploy, nên mã được kiểm vẫn là `da521b3`.
- **Bằng chứng gốc:** lưu ngoài Git trên máy chạy (log từng ca, phản hồi API đã che, log container). Không đưa đường dẫn cá nhân vào tài liệu này.

## 1. Kết luận

- Ba lượt đủ 62 ca v2 trong 15 tệp, trên cùng `da521b3`, một worker, tuần tự, restart edge trước mỗi tệp.
- Mỗi lượt: **60 PASS, 2 FAIL**. Hai ca đỏ là hai lỗi đã biết, đỏ lặp lại ở cả ba lượt:
  - C1-14 (`v2-b4.e2e.ts:1094`): khối "Dữ liệu còn thiếu" có dòng lặp và mã kỹ thuật (lỗi backend, chưa sửa).
  - FX-4 `rows_ok` (`v2-sao-ke-theo-doi.e2e.ts:393`): kỳ vọng mềm `rows_ok` 0, nhận 25 (câu hỏi hợp đồng, mục 11.2 của bàn giao).
- Không có HTTP 502 và không có "Child process … died" trong log của cả ba lượt, cả giai đoạn khởi động lẫn trong lượt.
- Không có `ETIMEDOUT` và `ERR_NETWORK_CHANGED` trong output của ba lượt. Không có ca nào phải retry `goto`.
- Ca `fx_rate` không phải số (C1 · đổi ngoại tệ với tỷ giá không phải số, `v2-da-tien-te-fx`): PASS ở cả ba lượt.

## 2. Kiểm tĩnh (cùng `da521b3`)

| Hạng mục | Kết quả |
|---|---|
| `npm run test:e2e:typecheck` | PASS (rc 0) |
| `frontend/e2e/sanitize-traces.test.ps1` trên Windows PowerShell 5.1.26100.9818 | PASS (rc 0) |
| `git diff --check origin/main...HEAD` | PASS (rc 0) |

## 3. Stack

- Compose project: `iprm-c1-final`. Ảnh tag riêng: `iprm-c1-final-backend:local`, `iprm-c1-final-frontend:local`, `iprm-c1-final-edge:local`, cùng `postgres:17`.
- ID ảnh cục bộ lần dựng đầu (10:30): backend `a8034a2388f2`, frontend `96d125a31a4f`, edge `d810f8c4f791`.
- ID ảnh cục bộ sau lượt 3 (11:00): backend `28f86876e25f`, frontend `02dd9d16d33c`, edge `00a57aadb4e1`. ID thay đổi giữa các lần dựng dù mã không đổi.
- Mỗi lượt dựng lại bằng `up --build --wait`, rồi seed và nạp fixture (`SEED_RC=0`, `PROVISION_RC=0` ở cả ba lượt). AI là stub.
- Cuối cùng: `docker compose -p iprm-c1-final ... down -v --remove-orphans` (rc 0). Không còn container nào của project. Không đụng project khác.

## 4. RAM (Get-Counter `\Memory\Available MBytes`, đo trước mỗi lần dựng)

| Thời điểm | MB | Quyết định |
|---|---|---|
| 10:29 (trước dựng đầu) | 4450 (script đo 4475) | Dựng |
| 10:30 (sau dựng đầu, các container đang chạy) | 1504 | Chỉ đo, không phải cổng dựng |
| Lượt 1, lần 1 (10:33:33) | 1450 | Chặn. Reset lỗi vì script thiếu biến môi trường, stack vẫn chạy, không chạy ca nào |
| Lượt 1, lần 2 (10:33:48) | 1663 | Chặn. Reset đã chạy (rc 0), RAM vẫn thấp |
| Lượt 1, lần 3 (10:39:20) | 2472 | Chặn. Sau khi reset, RAM vẫn dưới ngưỡng |
| Lượt 1, lần 4 (10:44:04) | 3269 | Dựng và chạy |
| Lượt 2 (10:51:02) | 3208 | Dựng và chạy |
| Lượt 3 (10:57:49) | 3049 sau reset, 3880 sau drop_caches | Dựng và chạy |

- Giữa các lần chặn của lượt 1, máy chờ RAM (tối đa 20 phút). RAM dao động trong khoảng 2100 đến 3600 MB; lần chờ gặp ngưỡng ở 10:39 và 10:44.
- Với lượt 3, theo quyền đã được cấp: drop cache trong WSL `docker-desktop` (rc 0), chờ 30 s, rồi đo. Không dùng `docker desktop restart` vì RAM đã đạt ngưỡng sau drop cache. Không đụng Claude, Defender, Cloudflare WARP. Không dừng dịch vụ SQL.
- Lượt 1 đã có ba lần chặn trước khi dựng. Đây là các lần không chạy ca nào và không có stack mới.

## 5. Kết quả từng lượt

| Lượt | Bắt đầu | RAM trước dựng | `up` rc | PASS/FAIL | Child died | HTTP 502 (khởi động) | HTTP 502 (trong lượt) | Thời gian |
|---|---|---|---|---|---|---|---|---|
| 1 | 10:44:04 | 3269 | 0 | 60 / 2 | 0 | 0 | 0 | 10:44 đến 10:50 |
| 2 | 10:51:02 | 3208 | 0 | 60 / 2 | 0 | 0 | 0 | 10:51 đến 10:57 |
| 3 | 10:57:49 | 3880 | 0 | 60 / 2 | 0 | 0 | 0 | 10:58 đến 11:04 |

- Số HTTP 502 khởi động và trong lượt được đếm từ log container edge và backend đầy đủ cho từng lượt, có cả giai đoạn khởi động. Log của cả ba lượt không có mã 502.
- Không đối chiếu System log cho các khoảng này, nên không kết luận được máy có ngủ hay không. Giả thuyết Windows sleep của lượt 2 và 3 trước đó (mục 11.3 của bàn giao) là giả thuyết môi trường, chưa xác nhận nhân quả.

## 6. Kiểm bổ sung trên stack

- **C1-14, request mới (lượt 3 đã dựng):** `POST /api/v1/portfolios/{id}/assistant/summary` với thân `{"as_of": "2026-11-30"}` trên danh mục VN đã seed. HTTP 200. `kind: "portfolio"` trong phản hồi. `output.data_gaps`: 16 phần tử, 11 nội dung khác nhau, 5 lặp, có `alloc_0_weight`. Đây là danh mục seed, không phải danh mục trong ca. Ca C1-14 trong `v2-b4` cho 17 dòng và 12 nội dung khác nhau (lỗi "Expected: 17, Received: 12").
- **FX-4 all_or_nothing:** ca mới trong `v2-sao-ke-theo-doi` tạo danh mục và batch riêng, rồi preview, xác nhận ghi, đọc `GET imports`, đọc sổ trước và sau. Kết quả: `status: failed`, `rows_total: 30`, `rows_error: 5`, `rows_ok: 25` (đo live), nhãn "Ghi thất bại" hiện đúng, sổ 0 trước và 0 sau (hai kiểm này PASS). Đây là ca của spec, không phải lệnh API tự gõ tay.
- **fx_rate "abc":** PASS ở cả ba lượt. Tỷ giá không phải số bị 422 và sổ không thêm dòng.

## 7. Bảng kết quả 62 ca (ba lượt)

| # | Tệp | Ca | Lượt 1 | Lượt 2 | Lượt 3 |
|---|---|---|---|---|---|
| 1 | v2-b3-bell-mock.e2e.ts | B3 chuông · tải, rỗng, lỗi, bàn phím và đánh dấu đã đọc | PASS | PASS | PASS |
| 2 | v2-b3-fx6.e2e.ts | FX-6 · ba tài khoản, khớp lệnh bằng worker thật và đối chiếu đáp án | PASS | PASS | PASS |
| 3 | v2-b3-fx7.e2e.ts | FX-7 · endpoint admin, đánh dấu đã đọc và đổi tài khoản A→B với phản hồi tới muộn | PASS | PASS | PASS |
| 4 | v2-b3-fx7.e2e.ts | FX-7 · worker lịch sử khớp đáp án, lịch sử quy tắc và chuông qua API thật | PASS | PASS | PASS |
| 5 | v2-b3-paper.e2e.ts | B3 · tạo nhóm, tham gia và giữ nguyên lệnh sai lô trên API thật | PASS | PASS | PASS |
| 6 | v2-b4-ai-toggle.e2e.ts | B4 FX-8 · A bật/tắt trợ lý AI qua tải lại; B đăng nhập thấy đúng trạng thái của B | PASS | PASS | PASS |
| 7 | v2-b4-ai-toggle.e2e.ts | B4 FX-8 · GET /profile giữ công tắc sau reload và đổi tài khoản | PASS | PASS | PASS |
| 8 | v2-b4.e2e.ts | B4 lỗi báo cáo · 422 gắn trường, 429 khóa nút theo Retry-After | PASS | PASS | PASS |
| 9 | v2-b4.e2e.ts | B4 poll · queued → running → done và failed qua phản hồi kiểm soát | PASS | PASS | PASS |
| 10 | v2-b4.e2e.ts | B4 trợ lý lỗi · tóm tắt xử lý 429, 503 và 422 từ phản hồi kiểm soát | PASS | PASS | PASS |
| 11 | v2-b4.e2e.ts | B4 đổi danh mục · phản hồi Tin tức đến muộn của danh mục cũ không ghi đè | PASS | PASS | PASS |
| 12 | v2-b4.e2e.ts | B4 đổi phiên · phản hồi GET tài khoản cũ không ghi đè trạng thái tài khoản mới | PASS | PASS | PASS |
| 13 | v2-b4.e2e.ts | C1 · báo cáo thuộc tài khoản khác trả 404 cho cả danh sách và tệp | PASS | PASS | PASS |
| 14 | v2-b4.e2e.ts | C1 · tin tức từ chối days ngoài 1..30 và tab vẫn tải được với days hợp lệ | PASS | PASS | PASS |
| 15 | v2-b4.e2e.ts | C1 · tóm tắt AI khi thiếu dữ liệu nêu dữ liệu còn thiếu, giữ câu miễn trừ | FAIL | FAIL | FAIL |
| 16 | v2-b4.e2e.ts | FX-3 · báo cáo tháng PDF/XLSX nhận job, hoàn tất và SHA khớp tệp tải qua UI | PASS | PASS | PASS |
| 17 | v2-b4.e2e.ts | FX-3 · báo cáo tháng đủ dữ liệu PDF/XLSX đối chiếu API và SHA qua UI | PASS | PASS | PASS |
| 18 | v2-b4.e2e.ts | FX-8 · mặc định tắt, lưu bật qua Hồ sơ, tóm tắt có dữ kiện, feedback và tin mô phỏng | PASS | PASS | PASS |
| 19 | v2-c1-alerts-access.e2e.ts | C1 · chưa đăng nhập không đọc được thông báo/quy tắc và không thấy điều hướng | PASS | PASS | PASS |
| 20 | v2-c1-alerts-access.e2e.ts | C1 · người dùng thường không đặt được quy tắc sync_failed và không gọi được admin | PASS | PASS | PASS |
| 21 | v2-c1-alerts-access.e2e.ts | C1 · ngưỡng cảnh báo không phải số bị 422, không tạo quy tắc | PASS | PASS | PASS |
| 22 | v2-c1-alerts-access.e2e.ts | C1 · tắt rồi bật lại quy tắc giữ đúng một quy tắc và trạng thái cuối | PASS | PASS | PASS |
| 23 | v2-c1-paper-access.e2e.ts | C1 · lệnh giấy số lượng không hợp lệ bị 422, không thêm lệnh | PASS | PASS | PASS |
| 24 | v2-c1-paper-access.e2e.ts | C1 · người ngoài nhóm đọc/đặt lệnh trên danh mục giấy nhận 404 | PASS | PASS | PASS |
| 25 | v2-da-tien-te-fx.e2e.ts | B1 · cùng symbol hai sàn gửi đúng asset_id và lịch sử phân biệt sàn | PASS | PASS | PASS |
| 26 | v2-da-tien-te-fx.e2e.ts | B1/FX-1 · mua bán VND qua form khớp phí, thuế, tiền mặt, giá vốn, lãi và NAV | PASS | PASS | PASS |
| 27 | v2-da-tien-te-fx.e2e.ts | B1/FX-2 · ghi stock_dividend qua form, đúng asset_id/sàn và nắm giữ sau ghi | PASS | PASS | PASS |
| 28 | v2-da-tien-te-fx.e2e.ts | B1/FX-3 · đổi ngoại tệ, số dư từng đồng tiền, NAV/lãi và missing_fx | PASS | PASS | PASS |
| 29 | v2-da-tien-te-fx.e2e.ts | C1 · danh mục tên trống bị chặn tại form, không gửi yêu cầu tạo | PASS | PASS | PASS |
| 30 | v2-da-tien-te-fx.e2e.ts | C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng | PASS | PASS | PASS |
| 31 | v2-da-tien-te.e2e.ts | B1 · danh mục đa tiền seed hiện tiền theo đồng tiền, lãi giá/lãi tỷ giá và phân bổ Sàn/Tiền tệ | PASS | PASS | PASS |
| 32 | v2-da-tien-te.e2e.ts | B1 · form chọn sàn trước, lọc mã và hiện phí dự kiến theo biểu phí | PASS | PASS | PASS |
| 33 | v2-da-tien-te.e2e.ts | B1 · tạo danh mục VND, ghi nạp và đổi ngoại tệ qua form v2 | PASS | PASS | PASS |
| 34 | v2-danh-muc-giu-lua-chon.e2e.ts | T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR — | PASS | PASS | PASS |
| 35 | v2-danh-muc-giu-lua-chon.e2e.ts | giữ T17 qua Khung và trạng thái → Danh mục (desktop, dark) | PASS | PASS | PASS |
| 36 | v2-danh-muc-giu-lua-chon.e2e.ts | giữ T17 qua Khung và trạng thái → Danh mục (desktop, light) | PASS | PASS | PASS |
| 37 | v2-danh-muc-giu-lua-chon.e2e.ts | giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, dark) | PASS | PASS | PASS |
| 38 | v2-danh-muc-giu-lua-chon.e2e.ts | giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, light) | PASS | PASS | PASS |
| 39 | v2-giao-dich-l4.e2e.ts | T07(a) · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu | PASS | PASS | PASS |
| 40 | v2-giao-dich-l4.e2e.ts | T07(b) · danh mục trống, lỗi form và mua ngoài phiên | PASS | PASS | PASS |
| 41 | v2-giao-dich-l4.e2e.ts | T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán và tải lại sổ | PASS | PASS | PASS |
| 42 | v2-giao-dich-l4.e2e.ts | bổ sung L4 · rút tiền, 409 thiếu số dư, phân trang và đổi danh mục | PASS | PASS | PASS |
| 43 | v2-rui-ro-l5.e2e.ts | T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại | PASS | PASS | PASS |
| 44 | v2-rui-ro-l5.e2e.ts | T13 · NAV bằng 0 hiện bảng rỗng và lý do | PASS | PASS | PASS |
| 45 | v2-rui-ro-l5.e2e.ts | T13 · chỉ số đủ 20 lợi suất khớp getRisk | PASS | PASS | PASS |
| 46 | v2-rui-ro-l5.e2e.ts | T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk | PASS | PASS | PASS |
| 47 | v2-rui-ro-l5.e2e.ts | T13 · lỗi 404 khi mở danh mục không tồn tại | PASS | PASS | PASS |
| 48 | v2-rui-ro-l5.e2e.ts | T13 · mở Rủi ro từ Danh mục giữ kỳ đang xem và đối chiếu cùng kỳ, as_of | PASS | PASS | PASS |
| 49 | v2-rui-ro-l5.e2e.ts | T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | PASS | PASS | PASS |
| 50 | v2-rui-ro-l5.e2e.ts | T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk | PASS | PASS | PASS |
| 51 | v2-sao-ke-theo-doi.e2e.ts | C1 · nhập sao kê chế độ tất cả hoặc không gì: có dòng lỗi thì ghi 0 dòng | FAIL | FAIL | FAIL |
| 52 | v2-sao-ke-theo-doi.e2e.ts | C1 · so sánh chỉ số trước khi đủ 20 cặp hiện lý do, không bịa số | PASS | PASS | PASS |
| 53 | v2-sao-ke-theo-doi.e2e.ts | C1 · theo dõi: thêm cùng mã lần hai không nhân bản, đổi tên rỗng bị khóa | PASS | PASS | PASS |
| 54 | v2-sao-ke-theo-doi.e2e.ts | C1 · xác nhận ghi cùng lô lần hai trả 409 và không nhân đôi giao dịch | PASS | PASS | PASS |
| 55 | v2-sao-ke-theo-doi.e2e.ts | FX-4 · danh mục giấy báo 403 forbidden khi xác nhận ghi | PASS | PASS | PASS |
| 56 | v2-sao-ke-theo-doi.e2e.ts | FX-4 · nhập fx4_import.csv qua form, xem trước 25/5, ghi valid_only và nhập lại 0 dòng | PASS | PASS | PASS |
| 57 | v2-sao-ke-theo-doi.e2e.ts | FX-5 · beta 1,20; ca phẳng và dưới 20 cặp hiện đúng lý do | PASS | PASS | PASS |
| 58 | v2-sao-ke-theo-doi.e2e.ts | bộ lọc · lọc kết hợp đúng tham số và phân trang | PASS | PASS | PASS |
| 59 | v2-sao-ke-theo-doi.e2e.ts | theo dõi · tạo, đổi tên, thêm/bỏ mã, giá có as_of, xóa danh sách | PASS | PASS | PASS |
| 60 | v2-truy-cap-l6.e2e.ts | F4 · A chọn ?p=X, đăng xuất; B đăng nhập về mặc định và không chạm X | PASS | PASS | PASS |
| 61 | v2-truy-cap-l6.e2e.ts | T17-13b/d/e · quản trị viên xem đủ vùng quản trị qua HTTPS và tải lại (v2) | PASS | PASS | PASS |
| 62 | v2-truy-cap-l6.e2e.ts | T17-13c · người dùng thường mở thẳng quản trị, đăng xuất rồi tải lại (v2) | PASS | PASS | PASS |

## 8. Hạ tầng đã kiểm

- **CI (cột riêng):** `gh pr checks 87` cho head `da521b3` báo 6/6 pass (run `48464617787`). CI không có job Playwright, nên không tính là kết quả live.
- **Playwright live (cột riêng):** kết quả ở các mục trên, chạy cục bộ trên stack `iprm-c1-final`.

## 9. Chưa chạy và lý do

- v1 (14 ca) và đối chiếu 14 cặp: chưa chạy. QA độc lập làm sau, theo phân công.
- Mục 11.6 của bàn giao (JSDoc retry và `toHaveCount` cho C1-14): đã sửa trong commit sau `bbb0ed8`. Thay đổi này nằm trong `frontend/**`, nên head mới khác `da521b3`. Kết quả của file này không áp cho head mới (mục 11.7 của bàn giao).
