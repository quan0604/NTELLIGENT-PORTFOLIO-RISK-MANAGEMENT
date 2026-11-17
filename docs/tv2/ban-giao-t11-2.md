# Bàn giao T11-2 · Đồng bộ giá Twelve Data qua API admin

| Mục | Chi tiết |
|---|---|
| Task | T11-2 · TV2 · `POST /api/v1/admin/price-sync`, `GET /api/v1/admin/price-sync-runs` |
| Nhánh | `tv2/t11-api-phan-tich` (chỉ ghi bằng merge commit, không rebase, không squash) |
| Nền | `07dd287`. Commit `53af062` là tổ tiên của nó, nên không có fast-forward nào được thực hiện |
| Adapter TV3 | `tv3/t12-twelvedata-adapter` @ `b5aba935dad5394c07b6ab2c2e6cfe84e026d0e4`, merge vào nhánh tại `439acdb` |
| Migration mới | `0004_price_sync_window`: `requested_start`, `requested_end`, chỉ mục unique từng phần; head là `0004` |
| Trạng thái | **Chờ kiểm tra độc lập.** Chưa push, chưa có PR, chưa hợp nhất vào `main` |

## 1. Phạm vi đã làm

- `POST /api/v1/admin/price-sync` (`adminStartPriceSync`): 202 với bản ghi `running` ngay, 409 `sync_already_running`, 503 `price_provider_not_configured` không tạo lượt, 422 theo từng trường.
- `GET /api/v1/admin/price-sync-runs` (`adminListPriceSyncRuns`): mới nhất trước, `limit` 1–100 mặc định 20.
- Thứ tự kiểm tra của POST khớp `openapi.yaml`: phiên và CSRF (401, 403) → quyền admin (403) → tham số (422) → đang chạy (409) → cấu hình nhà cung cấp (503).
- Lượt chạy nền: POST commit dòng `running` rồi trả 202. Tác vụ nền mở session riêng, chạy adapter, ghi giá và cập nhật kết quả vào cùng bản ghi.
- Khoảng ngày mặc định theo từng mã; phiên xác định theo lịch XNYS thật (`app/services/calendar.py`, cùng nguồn với `/prices/status`).
- Lượt treo quá 30 phút được chuyển `failed` với `last_error` đúng chuỗi trong hợp đồng, rồi yêu cầu mới được chấp nhận.
- CSV vẫn nạp bằng CLI `import-prices` (trigger `manual_csv`). Lượt CSV hiện trong `GET /admin/price-sync-runs`.

## 2. Thay đổi chính

| Việc | Tệp | Ghi chú |
|---|---|---|
| Cấu hình khóa | `backend/app/core/config.py` | `twelve_data_api_key: SecretStr`, mặc định rỗng. Khởi động không yêu cầu khóa. |
| Chỉ mục một lượt đang chạy | `backend/app/db/models.py`, `backend/migrations/versions/0004_price_sync_window.py` | Chỉ mục unique từng phần `uq_price_sync_runs_one_running` trên `status WHERE status = 'running'`. Vi phạm được bắt và trả 409. |
| Khoảng yêu cầu | cùng migration 0004 | `requested_start`, `requested_end` (DATE, có thể null). Ràng buộc: cùng null hoặc cùng có, `start <= end`; `manual_csv` không có khoảng. |
| Dịch vụ | `backend/app/services/price_sync.py` | Kiểm tra tham số, khóa tư vấn, đánh dấu treo, tạo lượt, chạy nền, gộp kết quả, audit. |
| Route | `backend/app/api/v1/admin.py` | POST trả 202 và đẩy tác vụ nền. GET liệt kê lượt, mới nhất trước. |
| Audit | `backend/app/services/audit.py` | Thêm `price_sync.started` và `price_sync.finished`. Không ghi khóa, giá hay thông điệp lỗi nhà cung cấp. |
| Thông điệp 422 | `backend/app/services/price_sync.py`, `backend/app/core/errors.py` | Khớp mẫu `dinh-gia.json`: `required`, `in_future`, `duplicate`, `limit` (`Giới hạn từ 1 đến 100.`). |
| Hợp đồng | `docs/hop-dong/openapi.yaml` | `x-status` của hai route đổi thành `implemented`. Quy tắc hợp đồng không đổi. |
| Test | `backend/tests/test_price_sync_pg.py`, `backend/tests/test_price_sync_contract_pg.py`, `backend/tests/test_analytics_t11_params_pg.py` | 43 test PostgreSQL cho lượt đồng bộ, và các test as_of: lễ, cuối tuần, hôm nay chưa có giá. |
| Tài liệu | `docs/tv2/thu-api-t11-2.md`, `docs/tv2/huong-dan-chay-dev.md`, `docs/tv2/thu-api-t08.md`, `docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/dinh-gia.json` | Xem mục 5. |

## 3. Quyết định đã áp dụng

- **Một lượt tại một thời điểm:** khóa tư vấn `pg_advisory_xact_lock` giữ trong lúc kiểm tra và ghi dòng mới, cộng chỉ mục unique từng phần làm chốt cuối.
- **Lượt treo:** `running` có `started_at` cũ hơn 30 phút so với yêu cầu mới được chuyển thành `failed`, `finished_at` là thời điểm chuyển, `last_error` là chuỗi quy định.
- **Khóa:** chỉ đọc từ `TWELVE_DATA_API_KEY` phía server, không nhận từ thân yêu cầu. Khóa không xuất hiện trong phản hồi, log, `audit_logs`, `last_error` hay CSDL. Test quét các nơi này.
- **Lỗi nền:** lỗi ngoài dự kiến thành `failed` với `last_error` chỉ là tên lớp lỗi, không có thông điệp (thông điệp có thể chứa chi tiết nhà cung cấp).
- **Khoảng mặc định theo mã:** `end` là `expected_session_date`. `start` là ngày sau phiên có giá mới nhất của mã, hoặc một năm trước `end` nếu mã chưa có giá. Bỏ trống cả hai thì `requested_start` và `requested_end` là `null`. Chỉ một trong hai thì 422 `required` ở trường còn thiếu.
- **Gộp:** các mã có cùng khoảng được gộp vào một lần gọi adapter. Kết quả các lần gộp thành một lượt.
- **Ghi giá:** `SqlPriceHistoryRepository` với `source = 'twelvedata'`, `is_simulated = false`.
- **Test không gọi mạng:** transport của nhà cung cấp là bản mô phỏng, fixture nằm ở `backend/tests/fixtures/twelvedata/`.

## 4. Kết quả kiểm tra

Chạy trên PostgreSQL 17 (container `iprm-t11-pg`, cổng 5434, database `iprm_test`):

- `pytest` có `DATABASE_URL_TEST`: **879 passed**, 0 failed.
- `pytest` không có DB: **447 passed, 432 skipped**. Các test PostgreSQL bị bỏ qua vì thiếu `DATABASE_URL_TEST`.
- `docs/hop-dong/kiem_tra_mau.py`: 24 thao tác, 145 ví dụ nhúng, 80 ví dụ trong `mau/`, **21 endpoint implemented**, 3 planned (`getRisk`, `adminListUsers`, `adminListAuditLogs`). Hợp đồng và JSON mẫu khớp nhau.
- 12 ví dụ admin trong `dinh-gia.json` đều chạy qua route thật và so với mẫu (`test_admin_example_matches_the_real_route`). Ví dụ 202 so từng trường trừ `id`. Ví dụ lỗi so `error` trừ `request_id`. Ví dụ GET so nguyên phản hồi.
- Đồng thời: hai POST gần như cùng lúc cho đúng một 202 và một 409, và đúng một dòng `running` (`test_two_posts_at_once_give_one_202_and_one_409_and_one_running_row`).

Chưa làm: chạy `ruff` (không cài trong `.venv`); kiểm tra với khóa Twelve Data thật và mạng thật (môi trường này không có khóa và không gọi mạng được).

## 5. Lệch so với brief, cần biết

1. **`backend/app/market_data/catalog.py` giữ bản T06/T08, không lấy bản TV3.** Bản TV3 bắt buộc `sector: str` và làm hỏng bốn test về `sector` NULL: `test_json_null_sector_loads_as_none_not_string`, `test_blank_sector_string_is_rejected`, `test_catalog_null_sector_is_stored_as_sql_null_not_string`, `test_null_sector_asset_takes_prices_and_demo_sectors_stay`. Quy tắc "TV3 thắng" không áp cho tệp này.
2. **Thông điệp 422 đã chỉnh theo mẫu hợp đồng.** Hợp đồng là chuẩn. Ba thông điệp (`required`, `in_future`, `duplicate`) đổi cho khớp `dinh-gia.json`. Thông điệp `limit` thêm vào bảng `FIELD_MESSAGES`.
3. **`x-status` của hai route đổi thành `implemented`.** Brief cho phép. Không đổi quy tắc hợp đồng nào khác.
4. **SHA nền:** brief kỳ vọng origin ở `53af062`, nhưng origin đang ở `07dd287` (commit đẩy trước của chính nhánh này). `53af062` là tổ tiên, nên không ghi đè gì.
5. **Tài liệu:** `docs/tv2/thu-api-t08.md` thêm cảnh báo về `-WebSession` giữ header `Idempotency-Key`. `docs/hop-dong/openapi.yaml` thêm câu phân biệt `as_of` của phân tích và `as_of` của `/holdings`. Hai ví dụ "chỉ còn tiền mặt" và "NAV về 0" trong `dinh-gia.json` nêu rõ là hai kịch bản độc lập. Ghi chú PowerShell 5.1 về UTF-8 đã có sẵn trong `thu-api-t11.md`.

## 6. Câu hỏi cho người nghiệm thu

- `catalog.py` nên theo bản TV3 (và sửa bốn test sector NULL cho khớp), hay giữ bản T06/T08? Phương án hiện tại giữ hành vi `sector` NULL mà hợp đồng T08 đã chốt.

## 7. Vòng ea49: chốt ghi, đúng thời điểm kết thúc, kiểm chứng 202 sớm

- **Chốt ghi giá (nguyên tử với đánh dấu treo).** Trước khi ghi giá, lượt bị khóa dòng bằng `SELECT ... WHERE status = 'running' FOR UPDATE`. Lượt đã bị đánh dấu treo thì không ghi gì. Lượt đã kết thúc bằng chính lượt này thì bước kết thúc cũng kiểm tra lại. Khi lỗi, nhánh xử lý ngoại lệ cũng kiểm tra `running` trước khi ghi `failed`. Việc đánh dấu treo là `UPDATE ... WHERE status = 'running'`, nên không ghi đè lượt đã hoàn tất.
- **`finished_at` theo đồng hồ.** Lấy từ dependency `price_sync_clock` tại lúc kết thúc (cả đường thành công lẫn lỗi), không lấy thời điểm yêu cầu.
- **202 sớm đã kiểm chứng qua HTTP thật.** Test chạy uvicorn trong luồng riêng và giữ phản hồi nhà cung cấp. Client nhận `202` với `status: running`, `finished_at: null`. Sau khi thả phản hồi, GET trả `success`.
- **Hợp đồng.** `x-status: implemented` giữ nguyên. Trình kiểm tra vẫn 21 implemented, 3 planned, khớp.
- **Hai POST tuần tự giống nhau.** Mỗi POST, sau khi lượt trước kết thúc, tạo một lượt riêng. Lượt thứ hai ghi `records_upserted: 0` vì dữ liệu không đổi.

Kết quả (PostgreSQL 17, `iprm_test`): 886 passed, gồm bộ đua `test_price_sync_race_pg.py` (7 test). Không có DB: 447 passed, 439 skipped.

Kiểm chứng test có tác dụng: tắt đồng thời cả hai chốt thì test "lượt treo không ghi đè" thất bại (giá thành `102.50`).

### Đề xuất cho chủ hợp đồng TV2 (chưa gửi)

Trong chi tiết 422 của `POST /admin/price-sync`, `field` là `start` hoặc `end`, và `code` có thể là `not_xnys_session` (ngày không phải phiên XNYS) hoặc `calendar_out_of_coverage` (ngày ngoài phạm vi lịch). Đề xuất ghi rõ hai mã này vào mô tả thao tác trong `openapi.yaml`. Hiện code đã trả đúng, chưa có mô tả hợp đồng. Lưu ý: `calendar_out_of_coverage` không đến được từ đầu vào đã kiểm tra, vì khoảng lịch luôn bao phủ `[2015-01-01, end]`. Đề xuất chỉ thêm mô tả, không đổi quy tắc.

## 8. Ứng viên tích hợp: hợp nhất khai báo as_of (cho QA_TESTER TV1)

- **Nền đã xác minh:** `bbe150d`.
- **Nhánh vào:** `tv2/t11-1-openapi-as-of` tại `4f60739` (cha chung `53af062`; gồm `c14ab6c` và `4f60739`).
- **Merge commit:** `8f4ca4a` (hai cha: `bbe150d`, `4f60739`), merge `--no-ff`, không xung đột.
- **Diff của nhánh vào so với `53af062`:** chỉ gồm `backend/app/api/v1/analytics.py` (khai báo `AsOfQuery` bằng `WithJsonSchema`), `backend/tests/test_openapi_runtime_t11.py` (kiểm thử OpenAPI cho `as_of`) và `docs/tv2/ban-giao-t11-1.md`. Giữ nguyên migration `0004` và các test đồng bộ giá.
- **Hành vi:** `as_of` của `getValuation`, `getPerformance`, `getAllocation` được công bố là `string`, `format: date`, pattern theo hợp đồng, `required: false`, không `anyOf` với null. Ngày sai vẫn qua service và trả 422 `field=as_of`. Thứ tự lỗi vẫn 401, 404, 422.

### Kiểm thử trên PostgreSQL ở `0004`

- Toàn bộ bộ PostgreSQL: **895 passed**, 0 failed. Gồm test OpenAPI `as_of`, mặc định phiên gần nhất, cuối tuần lùi về phiên trước, hôm nay chưa có giá, lễ, thứ tự 401/404/422.
- Bộ không DB: **456 passed, 439 skipped** (test PG bị bỏ qua vì thiếu `DATABASE_URL_TEST`).
- Trình kiểm tra hợp đồng `kiem_tra_mau.py`: 24 thao tác, 145 ví dụ nhúng, 80 ví dụ `mau/`, 21 implemented, khớp.
- Đồng bộ giá: `202` trả trước khi nhà cung cấp phản hồi (uvicorn thật); một lượt chạy tại một thời điểm dưới POST đồng thời; lượt treo không ghi đè; `finished_at` theo đồng hồ; 12 ca admin; F1; migration `0004`.

Cần lưu ý: `ruff` vẫn chưa chạy (không cài trong `.venv`). Chưa kiểm tra với khóa Twelve Data thật và mạng thật.

## 9. Tách gọi nhà cung cấp khỏi giao dịch ghi (nền `1252063`)

Lỗi QA3 trên `bbe150d`: lượt có nhiều nhóm giữ giao dịch và khóa hàng của lượt trong lúc chờ nhà cung cấp ở nhóm sau. Yêu cầu B bị chặn ở bước đánh dấu lượt treo, và lượt treo không đánh dấu được khi đã có ghi trước đó.

Cách sửa, trong `backend/app/services/price_sync.py`, chạy theo ba pha:

1. Đọc kế hoạch nhóm khoảng, rồi commit để kết thúc giao dịch đọc.
2. Tải và chuẩn hóa giá cho mọi nhóm. Repository của pha này không ghi gì. Batch giữ các bản ghi.
3. Giao dịch ghi: khóa dòng lượt (`FOR UPDATE`), chỉ ghi khi lượt còn `running`, số lượng lấy từ `upsert` trên PostgreSQL, chốt trạng thái và `finished_at` trong cùng giao dịch. Nếu lượt đã `failed`, bỏ kết quả nhận muộn và giữ nguyên `last_error` và `finished_at`.

Áp dụng cho cả đường thành công và đường lỗi. Lỗi ở pha tải đi qua `_mark_failed`, cũng có kiểm tra khóa.

Ca tái hiện mục 2 (`tests/test_price_sync_provider_outside_tx_pg.py`, hai tham số `ok` và `runtime_error`):

- A có hai nhóm: SPY từ `2025-11-13` và AAPL từ `2026-10-14`. A nhận nhóm đầu, bị giữ ở nhóm hai.
- Đồng hồ tiến 31 phút, B `POST {symbols: [AAPL], start: 2026-10-14, end: 2026-10-14}` nhận `202` và chạy xong trong yêu cầu đó. Lượt A qua `GET /admin/price-sync-runs` là `failed`, `last_error` là thông điệp treo, `finished_at` là thời điểm bị đánh dấu.
- DB khi A vẫn giữ: `AAPL 2026-10-14 = 1102.50`.
- Thả A với `102.50` (`ok`) hoặc ném `RuntimeError` (`runtime_error`). Sau đó: `AAPL 2026-10-14 = 1102.50`, không có dòng nào của SPY, A vẫn `failed` với `records_upserted = 0`, `finished_at` không đổi, không có bản ghi `price_sync.finished` của A. B là `success` với `records_upserted = 1`.

Lệnh tái hiện trên nền (tạm thời đưa `price_sync.py` về `1252063`):

```bash
git checkout 1252063 -- backend/app/services/price_sync.py
DATABASE_URL_TEST="postgresql+psycopg://…" uv run --locked pytest tests/test_price_sync_provider_outside_tx_pg.py -q
git checkout HEAD -- backend/app/services/price_sync.py
```

Kết quả trên nền: 2 failed, cả hai với `B bị chặn: lượt A đang giữ khóa hàng trong lúc chờ nhà cung cấp`.

Kết quả hồi quy trên bản sửa (PostgreSQL, nguồn mô phỏng):

| Lệnh | Kết quả |
|---|---|
| `pytest tests/test_price_sync_provider_outside_tx_pg.py tests/test_price_sync_race_pg.py tests/test_price_sync_pg.py tests/test_price_sync_contract_pg.py` | 52 passed |
| Ba lần lặp `tests/test_price_sync_provider_outside_tx_pg.py tests/test_price_sync_race_pg.py tests/test_price_sync_contract_pg.py` | 26 passed mỗi lần |
| `pytest` toàn bộ có PostgreSQL | 897 passed |
| `pytest` toàn bộ không có PostgreSQL | 456 passed, 441 skipped |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 80 ví dụ `mau/`, 21 implemented. Khớp. |

Các ca hồi quy: lượt treo quay lại bằng đường thành công và đường lỗi, hai POST đồng thời (`test_price_sync_contract_pg.py`), `202` trả sớm, `finished_at` theo đồng hồ (`test_price_sync_race_pg.py`), F1 (`test_market_data_pg.py`), 12 mẫu admin, và `as_of` sau ghép (`test_analytics_t11_params_pg.py`).

## 10. Vòng sửa sau kiểm tra độc lập: khóa lúc tạo lượt, nguồn khóa nhà cung cấp, ví dụ 422

Nền: `d4dbd95`. Vòng này không đổi mã ứng dụng. Thay đổi gồm test mới `backend/tests/test_price_sync_admission_pg.py` (ba test) và mô tả `POST /admin/price-sync` trong `docs/hop-dong/openapi.yaml`.

### 10.1 Tuần tự hóa lúc tạo lượt

`test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs`. Yêu cầu đầu bị dừng ngay trước câu kiểm tra lượt `running`, khi đã lấy khóa tư vấn. Yêu cầu thứ hai phải chờ ở `pg_advisory_xact_lock` (`pg_stat_activity` có `wait_event = advisory`) và không thực hiện câu kiểm tra lượt `running`. Sau khi yêu cầu đầu commit: một `202`, một `409 sync_already_running`, và đúng một dòng `price_sync_runs` ở trạng thái `running`.

Lượt đầu không gọi nhà cung cấp (tác vụ nền được thay bằng no-op trong test), để lượt `running` còn nguyên khi đọc kết quả. Hai hàm đọc trạng thái khóa và chờ dùng kết nối mới mỗi lần, vì `pg_stat_activity` giữ ảnh chụp thống kê trong một giao dịch.

### 10.2 Nguồn khóa nhà cung cấp

`test_provider_key_comes_from_server_config_and_a_body_key_is_ignored`. Khóa cấu hình và khóa đặt trong thân yêu cầu là hai giá trị giả khác nhau. Kết quả đối chiếu:

| Khẳng định | Kết quả |
|---|---|
| Yêu cầu có khóa trong thân trả `202`, đúng hợp đồng | đúng |
| Mọi lần gọi transport dùng header `Authorization` của khóa cấu hình | đúng |
| Khóa trong thân không xuất hiện trong header hay URL của lần gọi nào | đúng |
| Không có khóa cấu hình, thân có khóa: `503 price_provider_not_configured`, không gọi nhà cung cấp, không tạo lượt | đúng |

### 10.3 Ví dụ 422 `not_xnys_session`

Mô tả `POST /admin/price-sync` nêu rõ: ngày `start` hoặc `end` không phải phiên XNYS trả `422 not_xnys_session` ở đúng trường đó. Phản hồi `422` của thao tác này có ví dụ riêng với hai `details` (`field: start` và `field: end`). Test `test_contract_422_example_for_non_session_dates_matches_runtime` gửi `2026-11-14` đến `2026-11-15` (thứ Bảy và Chủ nhật) và đối chiếu `code`, `message`, `details` với ví dụ, rồi kiểm tra theo schema.

`calendar_out_of_coverage` không được công bố ở thao tác này. Hiện không có đầu vào đã kiểm tra nào dẫn tới mã đó, vì khoảng lịch luôn bao phủ `[2015-01-01, end]`.

### 10.4 Đột biến và kết quả

Đột biến được áp dụng trên bản sao của cùng tập tệp (không sửa worktree), chạy bộ năm tệp PostgreSQL: `test_price_sync_admission_pg.py`, `test_price_sync_race_pg.py`, `test_price_sync_pg.py`, `test_price_sync_contract_pg.py`, `test_price_sync_provider_outside_tx_pg.py`.

| Đột biến | Test bắt | Mã chuẩn | Bản sao có đột biến |
|---|---|---|---|
| Bỏ riêng `pg_advisory_xact_lock` trong `start_run`, giữ chỉ mục unique từng phần (0004) | `test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs`, lỗi ở khẳng định khóa đang được giữ (`0 >= 1`) | 55 passed | 1 failed, 54 passed. Không test cũ nào bắt đột biến này. Chỉ mục unique vẫn chặn hai lượt `running`, nên kết quả HTTP vẫn đúng. Test mới bắt được vì kiểm tra thứ tự, không chỉ kết quả. |
| Lấy khóa nhà cung cấp từ thân yêu cầu khi có, nếu không thì từ cấu hình (thêm `api_key` vào `PriceSyncRequest`) | `test_provider_key_comes_from_server_config_and_a_body_key_is_ignored`, ở khẳng định đầu tiên | 55 passed | 1 failed, 54 passed. Phần 503 của test không được chạy tới trên bản sao có đột biến. |

Lệnh áp dụng đột biến khóa tư vấn trên bản sao:

```bash
sed -i '/SELECT pg_advisory_xact_lock(:key)/d' backend/app/services/price_sync.py
```

### 10.5 Kiểm tra sau sửa

| Lệnh | Kết quả |
|---|---|
| `pytest tests/test_price_sync_admission_pg.py` (PostgreSQL) | 3 passed |
| Bộ năm tệp PostgreSQL ở trên | 55 passed |
| `pytest` toàn bộ có PostgreSQL | 900 passed |
| `pytest` toàn bộ không có PostgreSQL | 456 passed, 444 skipped |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 80 ví dụ `mau/`, 21 implemented. Khớp. |

Không chạy `ruff`: môi trường không có công cụ này.

