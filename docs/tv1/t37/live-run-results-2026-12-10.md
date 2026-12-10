# Kết quả live Playwright v2 · T37 · lượt 2026-12-10

**Ứng viên kiểm thử:** head `59c45b9d168c2303db0566aafa057e932f57efed`, tree `09560505e3a09c053c6b199cdae060e239657340`, nhánh `tv1/t37-playwright-v2`.
**Mã sản phẩm đã chạy:** `backend`, `frontend/src`, `deploy` không đổi từ `48416e8` đến `59c45b9` (kiểm bằng `git diff`). Ba commit sau `48416e8` chỉ đổi `frontend/e2e/**`.
**Phạm vi:** 62 ca v2 trong 15 tệp, một Playwright worker, chạy tuần tự từng tệp, restart edge trước mỗi tệp đăng nhập, ba lượt liên tiếp trên cùng stack `iprm-c1-t37`.

## Kết luận ngắn

- **Không lượt nào sạch 62/62.** Lượt 2 và lượt 3 có ca không chạy hoặc đỏ do hạ tầng, nên không thể gọi là ba lượt PASS.
- **Lỗi sản phẩm đỏ đúng, lặp lại ở cả ba lượt:** C1-14 (`data_gaps` trùng). Ca rows_ok 25 ≠ 0 đỏ ở lượt 1 và lượt 3; lượt 2 không chạy tới ca này.
- **Ca tỷ giá không phải số (`fx_rate`):** PASS ở lượt 1, lượt 2 và khi chạy riêng. Lượt 3 đỏ do `docker compose exec` treo trong bước chuẩn bị dữ liệu, trước khi ca chạy tới UI. Chi tiết ở mục ca tỷ giá bên dưới.
- **C1-16** (`v2-b4-ai-toggle` · "GET /profile giữ công tắc sau reload và đổi tài khoản") chạy thật và PASS ở cả ba lượt; không có ca nào bị `test.skip`.
- **v1 (14 ca) và đối chiếu 14 cặp v1→v2: CHƯA CHẠY.** Lượt này chỉ có stack v2 (`VITE_UI_V2=true`); không dựng stack v1 riêng.

## Tổng hợp theo lượt

| Lượt | PASS | FAIL sản phẩm | FAIL hạ tầng | KHÔNG CHẠY | Tổng |
|---|---:|---:|---:|---:|---:|
| Lượt 1 | 60 | 2 | 0 | 0 | 62 |
| Lượt 2 | 52 | 1 | 1 | 8 | 62 |
| Lượt 3 | 56 | 2 | 4 | 0 | 62 |

Số liệu lấy từ `json/*.json` của Playwright (`expected` = PASS, `unexpected` = FAIL, `skipped` = KHÔNG CHẠY). Bảng từng ca đầy đủ ở dưới.

## Dấu thời gian và sự kiện theo lượt

Khởi động là khoảng từ `RESET_BEGIN` đến `PROVISION_DONE` trong `timeline.tsv`. Lượt kiểm là khoảng từ `FILE_START` đầu tiên đến `SUITE_END`. Không có sự kiện nào nằm giữa hai khoảng này ngoài các lần restart edge đã ghi trong `edge-restart.log`.

| Lượt | Khởi động (UTC) | Lượt kiểm (UTC) | `Child process … died` | HTTP 502 khi khởi động | HTTP 502 trong lượt kiểm |
|---|---|---|---:|---:|---:|
| Lượt 1 | 01:13:52 → 01:14:33 (41 s) | 01:14:35 → 01:19:22 | 0 | 1 (01:14:07, healthcheck `Wget`) | 0 |
| Lượt 2 | 01:19:23 → 01:20:01 (38 s) | 01:20:03 → 01:35:18 (ca `sao-ke` treo 11 phút, xem I1) | 0 | 0 | 0 |
| Lượt 3 | 01:35:18 → 01:36:15 (57 s) | 01:36:20 → 02:47:55 (tệp `da-tien-te-fx` treo gần 1 giờ, xem I2) | 0 | 1 (01:35:39, healthcheck `Wget`) | 0 |

Các 502 khi khởi động là request `GET /api/v1/health` từ healthcheck của compose (User-Agent `Wget`), bắn trước khi backend sẵn sàng. Chúng không phải lưu lượng của bộ kiểm.

Trong `timeline.tsv` của lượt 1 có một khối khởi động và kiểm cũ (01:07:44 → 01:13:15) trước lượt sạch. Khối đó là lần chạy có mã AI helper đã sửa dở; được lưu tại `runs/_discarded/run1-stale-ai-helper-010719` và không tính vào bảng. JSON của lượt 1 có `startTime` 01:16:01, khớp với lượt sạch.

**Dựng stack:** đo `\Memory\Available MBytes` trước khi dựng: **3.976 MB** (ngưỡng 3.072 MB), nên đã dựng một lần với tag `iprm-c1-t37-*:local`. Ba lượt sau đó chỉ reset (`down -v`, `up -d --wait`) trên cùng image, không đo RAM lại trước mỗi lượt. Lượt kiểm không bị chặn vì RAM.

## Bảng từng ca (62 ca · ba lượt)

Ký hiệu: **PASS**; **FAIL · sản phẩm** là lỗi trong ứng dụng đã xác nhận bằng phản hồi thật (xem mục lỗi sản phẩm); **FAIL · hạ tầng** là lỗi môi trường, chưa phải lỗi sản phẩm; **KHÔNG CHẠY** là ca bị bỏ sau lỗi hạ tầng của tệp.

| # | Tệp | Ca | Lượt 1 | Lượt 2 | Lượt 3 |
|---:|---|---|---|---|---|
| 1 | v2-b3-bell-mock | B3 chuông · tải, rỗng, lỗi, bàn phím và đánh dấu đã đọc | PASS | PASS | PASS |
| 2 | v2-b3-fx6 | FX-6 · ba tài khoản, khớp lệnh bằng worker thật và đối chiếu đáp án | PASS | PASS | PASS |
| 3 | v2-b3-fx7 | FX-7 · worker lịch sử khớp đáp án, lịch sử quy tắc và chuông qua API thật | PASS | PASS | PASS |
| 4 | v2-b3-fx7 | FX-7 · endpoint admin, đánh dấu đã đọc và đổi tài khoản A→B với phản hồi tới muộn | PASS | PASS | PASS |
| 5 | v2-b3-paper | B3 · tạo nhóm, tham gia và giữ nguyên lệnh sai lô trên API thật | PASS | PASS | PASS |
| 6 | v2-b4-ai-toggle | B4 FX-8 · A bật/tắt trợ lý AI qua tải lại; B đăng nhập thấy đúng trạng thái của B | PASS | PASS | PASS |
| 7 | v2-b4-ai-toggle | B4 FX-8 · GET /profile giữ công tắc sau reload và đổi tài khoản | PASS | PASS | PASS |
| 8 | v2-b4 | FX-3 · báo cáo tháng đủ dữ liệu PDF/XLSX đối chiếu API và SHA qua UI | PASS | PASS | PASS |
| 9 | v2-b4 | FX-3 · báo cáo tháng PDF/XLSX nhận job, hoàn tất và SHA khớp tệp tải qua UI | PASS | PASS | PASS |
| 10 | v2-b4 | FX-8 · mặc định tắt, lưu bật qua Hồ sơ, tóm tắt có dữ kiện, feedback và tin mô phỏng | PASS | PASS | PASS |
| 11 | v2-b4 | B4 đổi danh mục · phản hồi Tin tức đến muộn của danh mục cũ không ghi đè | PASS | PASS | PASS |
| 12 | v2-b4 | B4 đổi phiên · phản hồi GET tài khoản cũ không ghi đè trạng thái tài khoản mới | PASS | PASS | PASS |
| 13 | v2-b4 | B4 lỗi báo cáo · 422 gắn trường, 429 khóa nút theo Retry-After | PASS | PASS | PASS |
| 14 | v2-b4 | B4 poll · queued → running → done và failed qua phản hồi kiểm soát | PASS | PASS | PASS |
| 15 | v2-b4 | B4 trợ lý lỗi · tóm tắt xử lý 429, 503 và 422 từ phản hồi kiểm soát | PASS | PASS | PASS |
| 16 | v2-b4 | C1 · báo cáo thuộc tài khoản khác trả 404 cho cả danh sách và tệp | PASS | PASS | PASS |
| 17 | v2-b4 | C1 · tóm tắt AI khi thiếu dữ liệu nêu dữ liệu còn thiếu, giữ câu miễn trừ | FAIL · sản phẩm: C1-14 (data_gaps trùng) | FAIL · sản phẩm: C1-14 (data_gaps trùng) | FAIL · sản phẩm: C1-14 (data_gaps trùng) |
| 18 | v2-b4 | C1 · tin tức từ chối days ngoài 1..30 và tab vẫn tải được với days hợp lệ | PASS | PASS | PASS |
| 19 | v2-c1-alerts-access | C1 · ngưỡng cảnh báo không phải số bị 422, không tạo quy tắc | PASS | PASS | PASS |
| 20 | v2-c1-alerts-access | C1 · người dùng thường không đặt được quy tắc sync_failed và không gọi được admin | PASS | PASS | PASS |
| 21 | v2-c1-alerts-access | C1 · tắt rồi bật lại quy tắc giữ đúng một quy tắc và trạng thái cuối | PASS | PASS | PASS |
| 22 | v2-c1-alerts-access | C1 · chưa đăng nhập không đọc được thông báo/quy tắc và không thấy điều hướng | PASS | PASS | PASS |
| 23 | v2-c1-paper-access | C1 · lệnh giấy số lượng không hợp lệ bị 422, không thêm lệnh | PASS | PASS | PASS |
| 24 | v2-c1-paper-access | C1 · người ngoài nhóm đọc/đặt lệnh trên danh mục giấy nhận 404 | PASS | PASS | PASS |
| 25 | v2-da-tien-te-fx | B1/FX-1 · mua bán VND qua form khớp phí, thuế, tiền mặt, giá vốn, lãi và NAV | PASS | PASS | FAIL · hạ tầng: ERR_NETWORK_CHANGED |
| 26 | v2-da-tien-te-fx | B1/FX-2 · ghi stock_dividend qua form, đúng asset_id/sàn và nắm giữ sau ghi | PASS | PASS | FAIL · hạ tầng chưa xác nhận: timeout 45 s |
| 27 | v2-da-tien-te-fx | B1/FX-3 · đổi ngoại tệ, số dư từng đồng tiền, NAV/lãi và missing_fx | PASS | PASS | PASS |
| 28 | v2-da-tien-te-fx | B1 · cùng symbol hai sàn gửi đúng asset_id và lịch sử phân biệt sàn | PASS | PASS | PASS |
| 29 | v2-da-tien-te-fx | C1 · danh mục tên trống bị chặn tại form, không gửi yêu cầu tạo | PASS | PASS | FAIL · hạ tầng: ERR_NETWORK_CHANGED |
| 30 | v2-da-tien-te-fx | C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng | PASS | PASS | FAIL · hạ tầng: docker ETIMEDOUT |
| 31 | v2-da-tien-te | B1 · tạo danh mục VND, ghi nạp và đổi ngoại tệ qua form v2 | PASS | PASS | PASS |
| 32 | v2-da-tien-te | B1 · form chọn sàn trước, lọc mã và hiện phí dự kiến theo biểu phí | PASS | PASS | PASS |
| 33 | v2-da-tien-te | B1 · danh mục đa tiền seed hiện tiền theo đồng tiền, lãi giá/lãi tỷ giá và phân bổ Sàn/Tiền tệ | PASS | PASS | PASS |
| 34 | v2-danh-muc-giu-lua-chon | giữ T17 qua Khung và trạng thái → Danh mục (desktop, light) | PASS | PASS | PASS |
| 35 | v2-danh-muc-giu-lua-chon | giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, light) | PASS | PASS | PASS |
| 36 | v2-danh-muc-giu-lua-chon | giữ T17 qua Khung và trạng thái → Danh mục (desktop, dark) | PASS | PASS | PASS |
| 37 | v2-danh-muc-giu-lua-chon | giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, dark) | PASS | PASS | PASS |
| 38 | v2-danh-muc-giu-lua-chon | T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR — | PASS | PASS | PASS |
| 39 | v2-giao-dich-l4 | T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán và tải lại sổ | PASS | PASS | PASS |
| 40 | v2-giao-dich-l4 | T07(a) · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu | PASS | PASS | PASS |
| 41 | v2-giao-dich-l4 | T07(b) · danh mục trống, lỗi form và mua ngoài phiên | PASS | PASS | PASS |
| 42 | v2-giao-dich-l4 | bổ sung L4 · rút tiền, 409 thiếu số dư, phân trang và đổi danh mục | PASS | PASS | PASS |
| 43 | v2-rui-ro-l5 | T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | PASS | PASS | PASS |
| 44 | v2-rui-ro-l5 | T13 · mở Rủi ro từ Danh mục giữ kỳ đang xem và đối chiếu cùng kỳ, as_of | PASS | PASS | PASS |
| 45 | v2-rui-ro-l5 | T13 · chỉ số đủ 20 lợi suất khớp getRisk | PASS | PASS | PASS |
| 46 | v2-rui-ro-l5 | T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk | PASS | PASS | PASS |
| 47 | v2-rui-ro-l5 | T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk | PASS | PASS | PASS |
| 48 | v2-rui-ro-l5 | T13 · NAV bằng 0 hiện bảng rỗng và lý do | PASS | PASS | PASS |
| 49 | v2-rui-ro-l5 | T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại | PASS | PASS | PASS |
| 50 | v2-rui-ro-l5 | T13 · lỗi 404 khi mở danh mục không tồn tại | PASS | PASS | PASS |
| 51 | v2-sao-ke-theo-doi | FX-4 · nhập fx4_import.csv qua form, xem trước 25/5, ghi valid_only và nhập lại 0 dòng | PASS | FAIL · hạ tầng: docker ETIMEDOUT | PASS |
| 52 | v2-sao-ke-theo-doi | FX-4 · danh mục giấy báo 403 forbidden khi xác nhận ghi | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 53 | v2-sao-ke-theo-doi | theo dõi · tạo, đổi tên, thêm/bỏ mã, giá có as_of, xóa danh sách | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 54 | v2-sao-ke-theo-doi | bộ lọc · lọc kết hợp đúng tham số và phân trang | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 55 | v2-sao-ke-theo-doi | FX-5 · beta 1,20; ca phẳng và dưới 20 cặp hiện đúng lý do | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 56 | v2-sao-ke-theo-doi | C1 · nhập sao kê chế độ tất cả hoặc không gì: có dòng lỗi thì ghi 0 dòng | FAIL · sản phẩm: rows_ok 25 ≠ 0 | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | FAIL · sản phẩm: rows_ok 25 ≠ 0 |
| 57 | v2-sao-ke-theo-doi | C1 · xác nhận ghi cùng lô lần hai trả 409 và không nhân đôi giao dịch | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 58 | v2-sao-ke-theo-doi | C1 · theo dõi: thêm cùng mã lần hai không nhân bản, đổi tên rỗng bị khóa | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 59 | v2-sao-ke-theo-doi | C1 · so sánh chỉ số trước khi đủ 20 cặp hiện lý do, không bịa số | PASS | KHÔNG CHẠY (bỏ sau lỗi hạ tầng của tệp) | PASS |
| 60 | v2-truy-cap-l6 | T17-13b/d/e · quản trị viên xem đủ vùng quản trị qua HTTPS và tải lại (v2) | PASS | PASS | PASS |
| 61 | v2-truy-cap-l6 | T17-13c · người dùng thường mở thẳng quản trị, đăng xuất rồi tải lại (v2) | PASS | PASS | PASS |
| 62 | v2-truy-cap-l6 | F4 · A chọn ?p=X, đăng xuất; B đăng nhập về mặc định và không chạm X | PASS | PASS | PASS |

## Lỗi hạ tầng (không tính là lỗi sản phẩm)

**I1 · lượt 2, `v2-sao-ke-theo-doi`:** ca đầu "FX-4 · nhập fx4_import.csv…" báo `spawnSync docker ETIMEDOUT` sau khoảng 11 phút (01:24:08 → 01:35:08). Tám ca còn lại trong tệp bị KHÔNG CHẠY. Trong đó có ca "C1 · nhập sao kê chế độ tất cả hoặc không gì", nên lượt 2 **không kiểm được** lỗi sản phẩm rows_ok ở ca này.

**I2 · lượt 3, `v2-da-tien-te-fx`:** tệp chạy từ 01:38:02 đến 02:43:57, gần 1 giờ 6 phút.
- FX-1 (`B1/FX-1 · mua bán VND…`): `page.goto: net::ERR_NETWORK_CHANGED` tại `https://localhost:28961/#/danh-muc`, 390 ms.
- FX-2 (`B1/FX-2 · ghi stock_dividend…`): hết 45 s, sau đó `browserContext.close: Target page, context or browser has been closed`.
- C1 "danh mục tên trống": `ERR_NETWORK_CHANGED` tại cùng URL, 224 ms.
- C1 "đổi ngoại tệ với tỷ giá không phải số": `spawnSync docker ETIMEDOUT` trong `provisionB1` (`v2-da-tien-te-fx.e2e.ts:24`, `execFileSync("docker", ["compose", … "exec", "-T", "backend", "python", "-"])`). Lỗi xảy ra **trước** mọi bước UI của ca, nên ca này không chạy tới kiểm tra UI và POST.

Nguyên nhân gốc **chưa xác nhận**. Có hai dấu hiệu: trình duyệt báo mạng đổi (`ERR_NETWORK_CHANGED`) và lệnh `docker compose exec` không trả về trong gần một giờ. Hai dấu hiệu này không đủ để kết luận nguyên nhân. Log compose không có lỗi backend trong khoảng đó: sau 01:38 không có request nào từ trình duyệt tới edge cho đến 02:43. `execFileSync` không có `timeout`, nên một lệnh Docker treo sẽ chặn cả tệp.

## Ca tỷ giá không phải số (`fx_rate`)

Ca: `v2-da-tien-te-fx.e2e.ts` · "C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng" (dòng 366).

| Lượt | Kết quả | Ghi chú |
|---|---|---|
| Chạy riêng (`fx-single`) | PASS, 1.595 ms | Có trace (`runs/fx-single/test-results/…/trace.zip`) và `fx-rate-validation.json` |
| Lượt 1 | PASS, 1.054 ms | Cả UI và API đều qua |
| Lượt 2 | PASS, 1.225 ms | Cả UI và API đều qua |
| Lượt 3 | FAIL · hạ tầng, `docker ETIMEDOUT` | Lỗi ở `provisionB1`, trước UI; xem I2 |

**Phản hồi API thực tế** (từ `fx-rate-validation.json`, khớp với trace và log chạy riêng):

- Request: `POST /api/v1/portfolios/{id}/transactions` (ID đã thay bằng `{id}`), header `Origin`, `X-CSRF-Token` và `Idempotency-Key` là ngẫu nhiên, đã che trong bằng chứng.
- Payload mẫu: `{"type":"fx_exchange","trade_date":"2026-11-02","fx_from":"VND","fx_to":"USD","amount":"100000","fee":"0","fx_rate":"abc"}`
- Status: **422**, `durationMs` 10.
- Body: `{"error":{"code":"validation_error","message":"Dữ liệu không hợp lệ.","details":[{"field":"fx_rate","code":"invalid_format","message":"Giá trị không đúng định dạng."}]}}`
- Mong đợi: 422, lỗi trỏ `fx_rate`, sổ không thêm dòng. **Khớp.**

**UI:** ô tỷ giá có `aria-invalid`, `#transaction-fx-rate-error` hiện "Tỷ giá VND/USD phải là chuỗi số thập phân hợp lệ.", và bộ đếm POST đổi ngoại tệ = 0. Ca vẫn kiểm sổ chỉ có giao dịch nạp tiền. **Không có lỗi sản phẩm ở ca này.**

## Lỗi sản phẩm đã xác nhận (cần DO TV2)

Cả hai lỗi đều khiến ca đỏ đúng, không phải lỗi của bộ kiểm. Kiểm thử giữ nguyên assert, không nới lỏng.

### D1 · C1-14 · trùng `data_gaps` trong tóm tắt AI

- **Ca:** `v2-b4.e2e.ts` · "C1 · tóm tắt AI khi thiếu dữ liệu nêu dữ liệu còn thiếu, giữ câu miễn trừ". Đỏ ở cả ba lượt.
- **Endpoint:** `POST /api/v1/portfolios/{id}/assistant/summary`.
- **Request:** tạo tóm tắt cho danh mục thiếu giá (`as_of` 2026-11-30), `kind: portfolio`.
- **Phản hồi thực tế:** HTTP 200. Trong `output.data_gaps` có **17 phần tử, 12 nội dung khác nhau**. Năm nội dung xuất hiện hai lần: "Chưa có số liệu NAV cuối kỳ tại ngày chốt.", "…Giá trị vị thế…", "…Lãi/lỗ chưa thực hiện…", "…Tiền mặt tại ngày chốt: thiếu tỷ giá.", "…TWR từ đầu danh mục…". Ngoài ra có "Chưa có số liệu alloc_0_weight tại ngày chốt.", tức là một mã nội bộ lộ ra trong văn bản người dùng.
- **Phản hồi mong đợi:** mỗi khoảng trống hiện một lần; văn bản không chứa mã kỹ thuật. Khi đó locator của khối "Dữ liệu còn thiếu" chỉ khớp một phần tử.
- **Nguyên nhân đã đọc trong mã:** `backend/app/services/assistant.py` ghép `[{"text": gap} for gap in pack.data_gaps] + report.gaps_kept` mà không khử trùng. Nguyên nhân này khớp với số liệu trong phản hồi. Chưa tái hiện bằng request mới trên stack.
- **Lỗi trong test ban đầu:** commit `59c45b9` ghi nguyên nhân là tab Tin tức ẩn. Đó là **sai**; trace cho thấy hai phần tử khớp đều hiển thị do data_gaps trùng. Commit message không sửa được nếu không viết lại lịch sử, nên đính chính ở đây và trong mô tả PR.
- **SHA:** `59c45b9` (mã sản phẩm như `48416e8`).
- **Bằng chứng:** `runs/run1/test-results/v2-b4/…/trace.zip` và `json/v2-b4.json`, đã che trong bản sao chia sẻ.

### D2 · FX-4 · rows_ok không về 0 khi batch sao kê `all_or_nothing` có lỗi

- **Ca:** `v2-sao-ke-theo-doi.e2e.ts` · "C1 · nhập sao kê chế độ tất cả hoặc không gì: có dòng lỗi thì ghi 0 dòng" (dòng ~417). Đỏ ở lượt 1 và lượt 3.
- **Endpoint:** `GET /api/v1/portfolios/{id}/imports`, lấy `items[0]` sau khi xác nhận ghi.
- **Request:** file 30 dòng, 25 hợp lệ, 5 lỗi, chế độ `all_or_nothing`.
- **Phản hồi thực tế:** `{"status":"failed","rows_total":30,"rows_ok":25,"rows_error":5}`.
- **Phản hồi mong đợi:** `{"status":"failed","rows_ok":0,"rows_error":5}`. Khi batch thất bại, không dòng nào được ghi, nên `rows_ok` phải là 0.
- **Nguyên nhân đã đọc trong mã:** `backend/app/services/imports.py`. Bước preview đặt `rows_ok = len(validation.accepted) + existing` (dòng ~681). Bước xác nhận với `mode == "all_or_nothing" and errors` đặt `status = "failed"` và `rows_error` (dòng ~770) nhưng không đặt lại `rows_ok`.
- **Điều chưa kiểm:** nhãn "Ghi thất bại" trên UI không được kiểm tới, vì assert `rows_ok` đỏ trước. Chưa biết nhãn có hiển thị đúng hay không.
- **SHA:** `59c45b9` (mã sản phẩm như `48416e8`).
- **Bằng chứng:** `runs/run1/test-results/v2-sao-ke-theo-doi/…` và `runs/run3/…`, cùng json.

## Ca bắt buộc kiểm riêng

| Ca | Lượt 1 | Lượt 2 | Lượt 3 |
|---|---|---|---|
| Đăng nhập tài khoản A rồi B: "B4 FX-8 · A bật/tắt trợ lý AI qua tải lại; B đăng nhập thấy đúng trạng thái của B" | PASS | PASS | PASS |
| Phân quyền báo cáo qua tài khoản B: "C1 · báo cáo thuộc tài khoản khác trả 404…" | PASS | PASS | PASS |
| Locator tóm tắt AI thiếu dữ liệu: "C1 · tóm tắt AI khi thiếu dữ liệu…" (D1) | FAIL · sản phẩm | FAIL · sản phẩm | FAIL · sản phẩm |
| Tỷ giá không phải số (`fx_rate`) | PASS | PASS | FAIL · hạ tầng (I2) |
| Nhãn Ghi thất bại khi nhập sao kê (D2) | FAIL · sản phẩm (ca chưa tới nhãn) | KHÔNG CHẠY (I1) | FAIL · sản phẩm (ca chưa tới nhãn) |
| C1-16: "GET /profile giữ công tắc sau reload và đổi tài khoản" | PASS (1.697 ms) | PASS (2.234 ms) | PASS (1.972 ms) |

## Các mục chưa làm và lý do

- **v1 (14 ca) và đối chiếu 14 cặp v1→v2:** CHƯA CHẠY. Lượt này chỉ dựng stack v2; cần stack v1 riêng với `VITE_UI_V2=false`.
- **Tái hiện D1 và D2 bằng request mới trên stack:** chưa làm. Bằng chứng hiện có là phản hồi thật trong trace và json của lượt chạy.
- **Sửa I2 (thêm timeout và thử lại cho `provisionB1`):** chưa làm. Đây là thay đổi test, nên sẽ đổi SHA ứng viên và buộc chạy lại ba lượt.

## Che bí mật và bằng chứng

- Bằng chứng gốc (trace, json, log, timeline) nằm ngoài Git tại `C:\iprm-c1-t37-evidence\runs\`.
- Bản sao để chia sẻ: `C:\iprm-c1-t37-evidence\share\` (286 MB, 178 tệp ZIP, gồm ba lượt và `chain.log`). Đã chạy `frontend/e2e/sanitize-traces.ps1` trên bản sao: 301 lượt thay, 936 mục, 178 ZIP, toàn vẹn CRC đạt, 0 tệp rời.
- Kiểm tra sau che: không tìm thấy giá trị `SECRET_KEY`, `POSTGRES_PASSWORD` hay `ADMIN_PASSWORD` trong tệp rời hoặc trong ZIP; không còn cookie `ipr_session` chưa che trong tệp rời.
- `frontend/e2e/sanitize-traces.test.ps1` trên Windows PowerShell 5.1 (5.1.26100.9818): **KẾT LUẬN: PASS**.
- Bộ B4 không làm đổi tệp đã theo dõi: `git status --short` trên worktree sau ba lượt rỗng.
