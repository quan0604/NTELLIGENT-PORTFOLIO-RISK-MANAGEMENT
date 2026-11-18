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


## 9. Vòng đột biến sống (S04) và hợp đồng S06

**Test mới** nằm ở `backend/tests/test_price_sync_mutants_pg.py` (15 ca, PostgreSQL):

| Test | Đột biến nó bắt |
|---|---|
| `test_twenty_parallel_posts_give_one_202_nineteen_409_and_one_running_row` | (a) đồng thời: 20 luồng qua rào chắn, đúng 1 lần 202, 19 lần 409 `sync_already_running`, không 500, một dòng `running` |
| `test_api_key_is_absent_from_every_output_of_every_outcome[8 kịch bản]` | (c) khóa lọt ra ngoài: thành công, một mã lỗi, mọi mã lỗi, giá sai, lỗi bất ngờ có khóa trong thông điệp, lượt treo, thiếu khóa (503), đang chạy (409). Quét phản hồi, nhật ký, `audit_logs`, mọi cột của `price_sync_runs` |
| `test_api_key_field_in_body_is_refused_and_never_used[api_key, apikey, TWELVE_DATA_API_KEY, Authorization]` | (d) khóa từ thân: 422 `unknown_field` ở đúng trường, nhà cung cấp không được gọi, không tạo lượt |
| `test_unexpected_background_error_marks_failed_with_clock_finished_at_and_class_name_only` | (i) `finished_at`: lỗi bất ngờ đặt `failed`, `finished_at` lấy từ đồng hồ và lớn hơn `started_at`, `last_error` là `Lỗi khi nạp giá: RuntimeError` |
| `test_failed_background_run_is_visible_in_history_with_finished_at` | (i) lịch sử GET phản ánh cùng kết quả |

Hai test cũ cũng bắt đột biến: `test_database_refuses_a_second_running_row` (a, khi bỏ chỉ mục) và các test trong `test_price_sync_race_pg.py` (i).

**Sửa mã theo S04:**
- `PriceSyncRequest` đặt `extra="forbid"`. Trước đó Pydantic bỏ qua trường lạ, nên `api_key` trong thân bị im lặng bỏ qua thay vì 422 `unknown_field`. Hành vi này khớp các schema đã có (`transactions`, `portfolio`, `auth`).

**Hợp đồng theo S06** (`docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/dinh-gia.json`):
- Mô tả `adminStartPriceSync` nêu `start` và `end` phải là phiên XNYS; ngày khác phiên trả 422 `not_xnys_session` ở trường tương ứng.
- Mã `not_xnys_session` được thêm vào danh sách `ErrorDetail.code`.
- Ví dụ mới `Chạy đồng bộ: ngày không phải phiên XNYS` (422, `nghiep_vu: true`, `start = 2026-09-07`). Danh sách ví dụ admin tăng từ 12 lên 13; ca `test_there_are_thirteen_admin_examples_and_each_has_a_handler` cập nhật theo.
- `kiem_tra_mau.py`: 24 thao tác, 145 ví dụ nhúng, 81 ví dụ `mau/`, 21 implemented, 3 planned.

**Ghi chú về `last_error`.** Hợp đồng và brief mô tả `last_error` chỉ có tên lớp lỗi. Mã hiện giữ tiền tố `Lỗi khi nạp giá: ` (cùng định dạng với lượt T06 tích hợp và các test cũ). Phần sau dấu hai chấm chỉ là tên lớp, không có thông điệp. Nếu chủ hợp đồng muốn đúng từng chữ "chỉ tên lớp", phải đổi cả T06 và các test liên quan; chưa làm.

**Kết quả đột biến trên mã đã gộp** (HEAD `9c4933c`, sau khi gộp `d4dbd95`). Mỗi đột biến chạy trên bản sao tạm lấy bằng `git archive` (`backend/` và `docs/`), không đụng cây làm việc. Sáu tệp test PostgreSQL: `test_price_sync_mutants_pg.py`, `test_price_sync_race_pg.py`, `test_price_sync_provider_outside_tx_pg.py`, `test_price_sync_contract_pg.py`, `test_price_sync_pg.py`, `test_migrations_cli_pg.py`. PostgreSQL 17 trong container `iprm-t11-pg`, cổng 5434, DB `iprm_test`.

| Đột biến | Thay đổi trong bản sao | Kết quả | Test thất bại |
|---|---|---|---|
| baseline | không đổi | 80 passed | — |
| a1 | bỏ `op.create_index` trong migration `0004` (chỉ mục unique từng phần) | bị bắt: 3 failed, 77 passed | `test_price_sync_contract_pg.py::test_database_refuses_a_second_running_row`; `test_migrations_cli_pg.py::test_upgrade_downgrade_upgrade_runs_clean`; `test_migrations_cli_pg.py::test_migration_matches_orm_models` |
| a2 | bỏ `pg_advisory_xact_lock` trong `start_run` | **sống sót**: 80 passed | — |
| c | `last_error` ghi `"{tên lớp}: {thông điệp}"` thay vì chỉ tên lớp | bị bắt: 4 failed, 76 passed | `[loi_bat_ngo]` của test quét khóa; `test_unexpected_background_error_marks_failed_…`; `test_failed_background_run_is_visible_in_history_…`; `test_finished_at_comes_from_the_clock_on_failure` |
| d | `extra="forbid"` đổi thành `extra="ignore"` | bị bắt: 5 failed, 75 passed | `test_api_key_field_in_body_is_refused_and_never_used` với `api_key`, `apikey`, `TWELVE_DATA_API_KEY`, `Authorization`; `test_admin_example_matches_the_real_route[Chạy đồng bộ: khóa API trong thân]` |
| i | bỏ `run.finished_at = when` trong `_mark_failed` | bị bắt: 3 failed, 77 passed | `test_unexpected_background_error_marks_failed_…`; `test_failed_background_run_is_visible_in_history_…`; `test_finished_at_comes_from_the_clock_on_failure` |
| g1 | trong `_commit_results`, thay `_lock_running_run` bằng truy vấn không lọc `status = 'running'` | bị bắt: 3 failed, 77 passed | `test_stale_run_cannot_write_prices_or_overwrite_its_failure`; `test_held_second_group_does_not_block_stale_takeover_and_late_results_are_discarded[ok]`; `test_second_post_gets_409_fast_while_provider_is_slow_then_takes_over_after_30_minutes` |
| g2 | bỏ `.with_for_update()` trong `_lock_running_run` | **sống sót**: 80 passed | — |

Đột biến g1 và g2 do người viết vòng này tự định nghĩa, vì mã đã gộp không còn `_GuardedRepository`; chúng thay cho cặp kiểm tra/ghi cũ. Các nhãn b, e, f, h, j của vòng 1 không có trong bản ghi hiện tại nên không chạy được; không báo kết quả cho chúng.

**Lỗ hổng còn lại (vòng trên, `9c4933c`): a2 và g2 sống sót.** Đã đóng ở `17ade10`, xem dưới.

**Chạy lại ở `17ade10`** (sau gộp `1033c1a` và test FOR UPDATE, `17ade10`): bộ đột biến chạy trên bản sao lấy bằng `git archive` của `17ade10` (`backend/` và `docs/`), chín tệp PostgreSQL: sáu tệp của vòng trên, cộng `test_price_sync_admission_pg.py`, `test_price_sync_row_lock_pg.py`, `test_openapi_runtime_t11.py`. DB riêng `iprm_test_a1` trên PostgreSQL 17, cổng 5434.

| Đột biến | Kết quả | Test thất bại |
|---|---|---|
| baseline | 131 passed | — |
| a1 bỏ chỉ mục unique (0004) | bị bắt: 3 failed | `test_database_refuses_a_second_running_row`; `test_upgrade_downgrade_upgrade_runs_clean`; `test_migration_matches_orm_models` |
| a2 bỏ `pg_advisory_xact_lock` | **bị bắt**: 1 failed | `test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs` (test mới, `1033c1a`) |
| c `last_error` có thông điệp | bị bắt: 4 failed | `[loi_bat_ngo]`; `test_unexpected_background_error_…`; `test_failed_background_run_is_visible_…`; `test_finished_at_comes_from_the_clock_on_failure` |
| d `extra="ignore"` | bị bắt: 6 failed | 4 ca `test_api_key_field_in_body_is_refused_and_never_used`; `test_admin_example_matches_the_real_route[… khóa API trong thân]`; `test_provider_key_…_is_refused` |
| i bỏ `finished_at` khi lỗi | bị bắt: 3 failed | `test_unexpected_background_error_…`; `test_failed_background_run_is_visible_…`; `test_finished_at_comes_from_the_clock_on_failure` |
| g1 bỏ kiểm tra `status = 'running'` khi ghi | bị bắt: 4 failed | `test_stale_run_cannot_write_prices_…`; `test_held_second_group_…[ok]`; `test_second_post_gets_409_fast_…`; `test_stale_mark_waits_for_the_row_lock_…` (test mới) |
| g2 bỏ `.with_for_update()` | **bị bắt**: 1 failed | `test_stale_mark_waits_for_the_row_lock_and_cannot_revert_a_finished_run` (test mới, `17ade10`) |

**Không còn đột biến sống sót** trong bộ này. Với g2, test mới giữ hai kết nối thật: lượt A giữ khóa hàng sau khi kiểm tra `running`, lượt B đánh dấu treo phải chờ. Trên mã thật, B chờ và không ghi đè gì, A commit thành `success` có giá. Đây khác với kịch bản trong brief (B đánh dấu A failed trước khi A ghi giá): với khóa hàng, B không thể hoàn tất trong lúc A đang giữ khóa, nên kịch bản đó không xảy ra trên mã thật. Đột biến g2 vì vậy không được xếp "tương đương".

**Thay đổi khác trong `17ade10`:**
- `GET /portfolios/{id}/holdings`: `as_of` công bố đúng `{type: string, format: date}`, không nullable, khớp `HoldingsAsOf` của hợp đồng (`WithJsonSchema`, như `AsOfQuery` của T11-1). Test `test_holdings_as_of_schema_equals_the_contract_parameter` so schema với hợp đồng, bỏ qua `title` do FastAPI tự sinh.
- `test_provider_key_comes_from_server_config_and_a_body_key_is_refused` (trước là `…_is_ignored`): kỳ vọng `422 unknown_field` khi thân có khóa, theo S10. Bản gốc trên `d4dbd95` kỳ vọng `202` và đỏ sau khi gộp `9c4933c`.

**Kiểm tra ở `17ade10`:**
- PostgreSQL 17, DB `iprm_test_a1`: 921 passed (toàn bộ suite).
- Không DB: 457 passed, 464 skipped.
- `docs/hop-dong/kiem_tra_mau.py`: 24 thao tác, 145 ví dụ nhúng, 82 ví dụ `mau/`, 21 implemented, 3 planned (24 − 21). Khớp.

## 10. Tách gọi nhà cung cấp khỏi giao dịch ghi (nền `1252063`)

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

## 11. Vòng sửa sau kiểm tra độc lập: khóa lúc tạo lượt, nguồn khóa nhà cung cấp, ví dụ 422

Nền: `d4dbd95`. Vòng này không đổi mã ứng dụng. Thay đổi gồm test mới `backend/tests/test_price_sync_admission_pg.py` (ba test) và mô tả `POST /admin/price-sync` trong `docs/hop-dong/openapi.yaml`.

### 11.1 Tuần tự hóa lúc tạo lượt

`test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs`. Yêu cầu đầu bị dừng ngay trước câu kiểm tra lượt `running`, khi đã lấy khóa tư vấn. Yêu cầu thứ hai phải chờ ở `pg_advisory_xact_lock` (`pg_stat_activity` có `wait_event = advisory`) và không thực hiện câu kiểm tra lượt `running`. Sau khi yêu cầu đầu commit: một `202`, một `409 sync_already_running`, và đúng một dòng `price_sync_runs` ở trạng thái `running`.

Lượt đầu không gọi nhà cung cấp (tác vụ nền được thay bằng no-op trong test), để lượt `running` còn nguyên khi đọc kết quả. Hai hàm đọc trạng thái khóa và chờ dùng kết nối mới mỗi lần, vì `pg_stat_activity` giữ ảnh chụp thống kê trong một giao dịch.

### 11.2 Nguồn khóa nhà cung cấp

`test_provider_key_comes_from_server_config_and_a_body_key_is_refused`. Khóa cấu hình và khóa đặt trong thân yêu cầu là hai giá trị giả khác nhau. Kết quả đối chiếu:

| Khẳng định | Kết quả |
|---|---|
| Khóa trong thân: `422 unknown_field` ở trường `api_key` (S10, `additionalProperties: false`), không gọi nhà cung cấp, không tạo lượt, khóa không có trong phản hồi | đúng |
| Yêu cầu hợp lệ (không có khóa trong thân): `202`, đúng hợp đồng | đúng |
| Mọi lần gọi transport dùng header `Authorization` của khóa cấu hình | đúng |
| Không có khóa cấu hình: `503 price_provider_not_configured`, không gọi nhà cung cấp, không tạo lượt | đúng |

Test này đã sửa theo S10: bản gốc trên `d4dbd95` kỳ vọng `202` khi thân có khóa. Sau khi gộp `9c4933c` (từ chối trường lạ) nó đỏ với `422`, nên đã đổi kỳ vọng sang `422 unknown_field`. Tên test đổi từ `..._is_ignored` thành `..._is_refused`.

### 11.3 Ví dụ 422 `not_xnys_session`

Mô tả `POST /admin/price-sync` nêu rõ: ngày `start` hoặc `end` không phải phiên XNYS trả `422 not_xnys_session` ở đúng trường đó. Phản hồi `422` của thao tác này có ví dụ riêng với hai `details` (`field: start` và `field: end`). Test `test_contract_422_example_for_non_session_dates_matches_runtime` gửi `2026-11-14` đến `2026-11-15` (thứ Bảy và Chủ nhật) và đối chiếu `code`, `message`, `details` với ví dụ, rồi kiểm tra theo schema.

`calendar_out_of_coverage` không được công bố ở thao tác này. Hiện không có đầu vào đã kiểm tra nào dẫn tới mã đó, vì khoảng lịch luôn bao phủ `[2015-01-01, end]`.

### 11.4 Đột biến và kết quả

Đột biến được áp dụng trên bản sao của cùng tập tệp (không sửa worktree), chạy bộ năm tệp PostgreSQL: `test_price_sync_admission_pg.py`, `test_price_sync_race_pg.py`, `test_price_sync_pg.py`, `test_price_sync_contract_pg.py`, `test_price_sync_provider_outside_tx_pg.py`.

| Đột biến | Test bắt | Mã chuẩn | Bản sao có đột biến |
|---|---|---|---|
| Bỏ riêng `pg_advisory_xact_lock` trong `start_run`, giữ chỉ mục unique từng phần (0004) | `test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs`, lỗi ở khẳng định khóa đang được giữ (`0 >= 1`) | 55 passed | 1 failed, 54 passed. Không test cũ nào bắt đột biến này. Chỉ mục unique vẫn chặn hai lượt `running`, nên kết quả HTTP vẫn đúng. Test mới bắt được vì kiểm tra thứ tự, không chỉ kết quả. |
| Lấy khóa nhà cung cấp từ thân yêu cầu khi có, nếu không thì từ cấu hình (thêm `api_key` vào `PriceSyncRequest`) | `test_provider_key_comes_from_server_config_and_a_body_key_is_refused`, ở khẳng định đầu tiên | 55 passed | 1 failed, 54 passed. Phần 503 của test không được chạy tới trên bản sao có đột biến. |

Lệnh áp dụng đột biến khóa tư vấn trên bản sao:

```bash
sed -i '/SELECT pg_advisory_xact_lock(:key)/d' backend/app/services/price_sync.py
```

### 11.5 Kiểm tra sau sửa

| Lệnh | Kết quả |
|---|---|
| `pytest tests/test_price_sync_admission_pg.py` (PostgreSQL) | 3 passed |
| Bộ năm tệp PostgreSQL ở trên | 55 passed |
| `pytest` toàn bộ có PostgreSQL | 900 passed |
| `pytest` toàn bộ không có PostgreSQL | 456 passed, 444 skipped |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 80 ví dụ `mau/`, 21 implemented. Khớp. |

Không chạy `ruff`: môi trường không có công cụ này.


## 12. Hoãn sang T17

Các mục sau thuộc hạ tầng triển khai, không sửa được trong phạm vi mã của T11-2. Ghi lại để T17 xử lý:

- **Giới hạn kích thước thân yêu cầu ở Nginx** (QA-S08). Trong mã ứng dụng không có giới hạn kích thước thân (đã rà `app/`); giới hạn phải đặt ở tầng proxy.
- **Dọn bảng `sessions`.** Phiên hết hạn chưa bị xóa định kỳ.
- **Khóa `SECRET_KEY` mẫu.** `backend/.env.example` và tài liệu còn giá trị mẫu. Cần cơ chế bắt buộc đổi trước khi triển khai.
- **Rủi ro lộ tài khoản qua mã 429.** Lỗi 429 có `error.retry_after_seconds` và header `Retry-After` (`app/core/errors.py`). T17 cần rà xem thời gian chờ có làm lộ tài khoản tồn tại hay không; chưa kiểm chứng.

**Việc cho TV3:** bản `backend/app/market_data/catalog.py` của TV3 bắt buộc `sector: str`, trái với hợp đồng T08 (`sector` nullable). T11-2 giữ bản T06/T08. TV3 cần sửa bản của họ cho khớp hợp đồng, rồi bốn test sector NULL sẽ đúng trên cả hai bên.

## 11. Kiểm giá sát miền 24,8, lô hỗn hợp và số nguyên quá dài trên nhánh T11

Nền: `tv2/t11-api-phan-tich` tại `04a2b16`, đã chứa adapter `44939be` và tích hợp `b3c984c`. Hai commit sau tích hợp là `d1df958` (kiểm lại PostgreSQL) và `cf0deaa` (mục 10 của T08). Vòng này thêm `backend/tests/test_price_sync_numeric_mixed_pg.py` (ba test), không đổi mã ứng dụng. SHA chạy kiểm: `e4a39df`.

### 11.1 TD-2: đường CSV T06 và đường API

Dữ liệu: `price_history_demo_numeric_24_8.csv` (đường CSV) và `numeric_24_8_aapl.json` (đường API, nguồn mô phỏng). Giá: `10/13 = 9999999999999999.99999999`, `10/14 = 1E16`, `10/15 = 1E+400`, `10/16 = 101.00`, `10/19 = 103.5`. AAPL có sẵn `10/14 = 101.20` (giá cũ ở khóa lỗi).

| Khẳng định | CSV (`run_csv_import`) | API (`POST /admin/price-sync`) |
|---|---|---|
| Trạng thái lượt | `partial` | `partial` (GET) |
| `records_upserted` | 1 | 3 |
| `records_rejected` | 2 (`out_of_range` x2) | 2 (`out_of_range` x2) |
| `missing` | AAPL 10/14, AAPL 10/15 | AAPL 10/14, AAPL 10/15 |
| DB `10/13` | `9999999999999999.99999999` | `9999999999999999.99999999` |
| DB `10/14` (giữ giá cũ) | `101.20000000` | `101.20000000` |
| DB `10/15` | không có dòng | không có dòng |
| DB `10/16`, `10/19` | không chạy | `101.00000000`, `103.50000000` |
| Lượt nhà cung cấp | không gọi | 1 lần gọi AAPL |

Giá lưu với 8 chữ số thập phân (`NUMERIC(24,8)`). Các so sánh trong test dùng `Decimal`, nên `101.2` và `101.20000000` là một giá trị.

### 11.2 Số nguyên quá dài của một mã (HTTP 200)

AAPL trả HTTP 200 với JSON có số nguyên dài hơn `sys.get_int_max_str_digits()`. MSFT trả đủ năm phiên hợp lệ. Cả hai mã dùng cùng khoảng `2026-10-13..2026-10-19`.

| Khẳng định | Kết quả |
|---|---|
| `POST` nhận lượt | `202`, bản ghi `running` |
| `GET` lịch sử | `partial`, `records_upserted = 5`, `records_rejected = 0` |
| `last_error` | `AAPL: nhà cung cấp lỗi sau 1 lần thử (invalid_json)`, không có `Traceback` |
| `missing` | AAPL đủ năm phiên: 10/13, 10/14, 10/15, 10/16, 10/19 |
| DB MSFT | năm dòng: `310.10`, `311.20`, `312.30`, `313.40`, `314.50` (đều 8 chữ số thập phân) |
| DB AAPL | không có dòng |
| Số lần gọi nhà cung cấp | AAPL 1, MSFT 1 |

Lỗi `invalid_json` không retry nên mỗi mã chỉ gọi một lần. Một mã lỗi không làm lượt thất bại khi mã khác có giá; chỉ khi không có giá nào được ghi thì lượt là `failed`.

### 11.3 Chạy kiểm

| Lệnh | Kết quả (SHA `e4a39df`) |
|---|---|
| `pytest tests/test_price_sync_numeric_mixed_pg.py -v -s` (PostgreSQL) | 3 passed |
| `pytest` toàn bộ có PostgreSQL | 945 passed |
| `pytest` toàn bộ không có PostgreSQL | 467 passed, 478 skipped |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 82 ví dụ `mau/`, 21 implemented. Khớp. |

Minh chứng: `numeric_mixed_run_e4a39df.txt` (dòng `EVIDENCE_*` in JSON của từng ca), `pytest_full_pg.txt`, `pytest_nopg.txt`, `kiem_tra_mau.txt` trong `C:/iprm-dev-t06/evidence/t11-tdx/`.
