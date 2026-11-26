# V2B2 · Đối chiếu hợp đồng ↔ runtime (E3, E4, E7) — expected/actual cuối

Mục đích: DO đọc expected (hợp đồng sau IMP-2) và actual (runtime, có test chứng minh) để chốt phần còn lại.
Hợp đồng `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v2.json` đã được sửa theo IMP-2 (429 `rate_limited`) và IMP-3
(413 tách app/edge, 422 `invalid_file_type`, 409 `already_committed`, schema `ImportRowError` cho lỗi từng dòng). Mục 5b
liệt kê thay đổi IMP-3. Mỗi dòng có Expected (hợp đồng), Actual (runtime) và bằng chứng là tên test.

Trạng thái: **Khớp** (expected = actual, có test), **Lệch có chủ đích** (ghi rõ lý do), **Chờ DO** (cần quyết định).

## 1. Nhập sao kê (E3)

| Hạng mục | Expected (hợp đồng) | Actual (runtime) | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Loại tệp | `file_kind` csv/xlsx | CSV UTF-8 và XLSX (sheet đầu) | `test_xlsx_fixture_gives_the_same_fx4_outcome` | Khớp |
| Mẫu XLSX | không nêu | `IPRM_STANDARD_XLSX`, cùng cột với `IPRM_STANDARD` | `test_templates_are_listed_with_system_entries` | Chờ DO: đưa vào danh mục mẫu hay chỉ nội bộ |
| Giới hạn kích thước (ứng dụng) | 413, tệp quá lớn | Expected: 2 MiB. Actual: tệp trên 2.097.152 byte → 413 `file_too_large`, message "Tệp vượt giới hạn 2 MB (2.097.152 byte).", lần thử đó được tính quota. Tệp đúng 2 MiB qua bước này. | `test_rejected_files_count_toward_the_quota`, `test_413_app_payload_matches_error_schema`, `test_oversize_file_is_rejected_with_413` | Khớp (IMP-3) |
| Giới hạn kích thước (edge) | không nêu | Expected: đường nhập chấp nhận tệp 2 MB cộng multipart. Actual: Nginx chỉ đường `POST /api/v1/portfolios/{id}/imports` có trần 3 MB; 413 từ Nginx là JSON `payload_too_large` (message 3 MB), không có `request_id` của ứng dụng, không tính quota. Mọi đường khác vẫn 64 KB. | `test_nginx_raises_body_limit_to_3m_only_for_the_import_upload_path`, `test_nginx_import_location_matches_only_the_upload_path`, HTTPS ở mục 7 | Khớp (IMP-3, DO duyệt 3m) |
| Giới hạn số dòng | 5.000 dòng | 422 `validation_error`, chi tiết `too_many_rows`, tính cả XLSX | `test_xlsx_with_more_than_max_rows_is_rejected` | Khớp |
| Sai loại tệp | không nêu | 422 `validation_error`, chi tiết `invalid_file_type` (chữ ký ZIP/OLE/PDF, byte NUL, XLSX hỏng) | `test_wrong_file_kind_is_rejected_with_422` | Khớp (mã chi tiết, không liệt kê trong `Error.code`) |
| Ô công thức | không nêu | giữ chuỗi `=...`, bị từ chối (`formula_like` cho mã, ghi chú, mã CK) | `test_xlsx_formula_cell_is_rejected`, `test_formula_cells_are_rejected` | Khớp với quy tắc CSV |
| Quota tải lên | không nêu trong `uploadImport` trước IMP-2 | 20 lô xem trước / 10 phút theo người dùng (cửa sổ trượt). Vượt thì 429 `rate_limited`, `retry_after_seconds`, header `Retry-After`. | `test_upload_rate_limit_returns_429_and_recovers_after_the_window`, `test_sliding_window_frees_one_slot_at_a_time`, `test_other_user_is_not_blocked_by_my_quota` | Khớp (đã thêm vào OpenAPI: 429 + ví dụ) |
| Lần thử bị 413/422 có tính quota | không nêu | Expected (phiếu IMP-3): có tính. Actual: mỗi yêu cầu qua xác thực và quyền sở hữu, tới kiểm tra tệp, được ghi `import.upload_attempt` trong cùng giao dịch và commit trước khi trả 413/422. Gồm 413 `file_too_large`, 422 `invalid_file_type`, 422 `unknown_template`. Thứ tự: quota → kích thước → mẫu → nội dung. Yêu cầu 429 bị rollback, không ghi, không kéo dài cửa sổ. 404 (danh mục không thuộc mình) và 401 không tính. | `test_rejected_files_count_toward_the_quota`, `test_unknown_template_422_counts_as_an_attempt`, `test_at_the_limit_quota_is_checked_before_the_file`, `test_other_user_is_not_blocked_by_my_quota` | Khớp (IMP-3) |
| Quota đúng 20 lần, cửa sổ 10 phút | không nêu | 20 lần mỗi người dùng trong cửa sổ trượt. Lần thứ 21 trả 429 (`retry_after_seconds` là thời gian để lần cũ nhất hết hạn). Lần thứ 21 không kéo dài cửa sổ. | `test_sliding_window_frees_one_slot_at_a_time`, `test_upload_rate_limit_returns_429_and_recovers_after_the_window` | Khớp |
| Yêu cầu đồng thời | không nêu | 25 yêu cầu song song, người dùng có 20 slot: đúng 20 yêu cầu được kiểm (202 hoặc 422), 5 × 429. Nhóm hỗn hợp 10 tệp lỗi và 15 tệp hợp lệ cũng không vượt ngưỡng. | `test_concurrent_uploads_never_exceed_the_limit`, `test_concurrent_rejected_files_still_respect_the_limit` | Khớp |
| Payload 429 | 429 có `Retry-After` và `Error` | `{"error": {code: rate_limited, message, details: [], retry_after_seconds, request_id}}`, header `Retry-After` bằng `retry_after_seconds` | `test_429_payload_matches_the_openapi_definition` | Khớp |
| Payload 422 `invalid_file_type` | `details[].code` trong 422 | Expected: `validation_error`, `details[0]` có `field: file`, `code: invalid_file_type`. Actual: đúng như vậy, validate theo `Error` | `test_422_invalid_file_type_matches_error_schema` | Khớp (IMP-3) |
| Lỗi dòng (202) và lỗi HTTP | không tách | Expected: lỗi dòng nằm trong `ImportBatch.errors` theo `ImportRowError`, không phải HTTP; lỗi HTTP theo `Error`. Actual: xem trước 202 trả dòng lỗi `ImportRowError` (`row`, `field`, `code`, `message`); commit `all_or_nothing` có dòng lỗi trả 200 `status: failed`, không ghi dòng nào. | `test_202_row_errors_match_import_batch_and_row_error_schema`, `test_commit_all_or_nothing_row_errors_are_200_failed_not_http_errors` | Khớp (IMP-3) |
| Lỗi dòng FX-4 (5 dòng) | 30 dòng: 25 hợp lệ, 5 lỗi đúng dòng 26, 27, 28, 29, 30 với mã `non_trading_session`, `unknown_symbol`, `insufficient_quantity`, `invalid_quantity`, `duplicate_external_id`. Không có `external_id` trong `ImportRowError` và trong ví dụ FX-4 (bỏ theo phiếu V2B2-IMP-1 tiếp theo). | Actual: payload thật (preview 202) khớp ví dụ sau sửa: `rows_total` 30, `rows_ok` 25, `rows_error` 5; `errors` là `row`, `code`, `field`, `message`; `sample` là 5 dòng đầu đúng như runtime (`sample` vẫn có `external_id` vì đó là dòng đã chuẩn hóa, không phải `ImportRowError`). Nhập lại cùng tệp: 0 giao dịch mới. Lưu ý: dòng 28 có `message` là chính mã `insufficient_quantity` (engine trả mã làm thông điệp); giữ nguyên runtime, ghi lại để DO quyết định. | `test_fx4_preview_payload_matches_the_contract_example`, `test_fx4_reimport_example_matches_the_runtime_rows`, `test_fx4_preview_reports_25_ok_and_5_errors_without_writing`, `test_fx4_reimport_adds_nothing` | Khớp; thông điệp dòng 28 chờ DO |
| Commit lặp lại | 409 | Expected: `already_committed` 409 theo `Error`. Actual: đúng như vậy; đã thêm ví dụ vào OpenAPI. | `test_409_already_committed_matches_error_schema` | Khớp (IMP-3) |
| Phí tường minh | không nêu rõ | phí hợp lệ trong tệp được giữ nguyên (lệnh mua/bán) | `test_fee_from_file_is_kept_and_blank_fee_is_calculated`, `test_explicit_zero_and_blank_fee_tax_are_stored_as_specified[csv|xlsx]` | Khớp |
| Phí bằng 0 | không nêu | giữ 0, không tính lại | cùng test trên | Khớp |
| Phí/thuế bỏ trống | không nêu | engine tính theo biểu phí (quy tắc B1); thuế chỉ với lệnh bán | cùng test trên | Khớp (đối chiếu `mau/v2.json`: Chờ DO) |
| Thuế lệnh mua | không nêu | 422 dòng `tax_not_allowed` | `test_fee_and_tax_rules_produce_row_errors` | Lệch có chủ đích: mã dòng mới |
| Phí/thuế tiền mặt | không nêu | `fee_not_allowed`, `tax_not_allowed` (trước đây bị bỏ qua âm thầm) | cùng test trên | Lệch có chủ đích: mã dòng mới |
| Phí/thuế âm | không nêu | `invalid_fee`, `invalid_tax` | cùng test trên | Lệch có chủ đích: mã dòng mới |
| Khóa idempotency | không nêu | SHA-256 hex 64 ký tự của `external_id` hoặc các trường đã chuẩn hóa (gồm phí, thuế) | `test_imports_pg` (nhập lại thêm 0) | Khớp với giới hạn 8–64 ký tự |
| Lưu tệp gốc | không lưu | không lưu; `staged_rows` xóa khi commit thành công | `test_committed_batch_drops_staged_rows` | Khớp |
| Nhập đồng thời | không nêu | commit khóa dòng danh mục; lần thua nhận 409 `already_committed`; thử lại vẫn 409 | `test_two_batches_with_the_same_rows_create_each_row_once`, `test_two_different_batches_keep_sequence_and_cash_exact`, `test_same_batch_committed_twice_concurrently_applies_once` | Khớp |
| Edge 64 KB (mọi đường khác) | không nêu | Giữ nguyên: thân > 64 KB bị Nginx chặn trước ứng dụng, trả `payload_too_large` (JSON, message 64 KB). Thân 60 KB tới ứng dụng. | `test_nginx_limits_body_size_to_64k_with_json_413`, `deploy/kiem-tra-bao-mat.ps1` ca (e) | Khớp |
| Tệp nhập 64 KB–2 MB qua edge | không nêu | Trước IMP-3: bị Nginx chặn. Sau IMP-3: đường nhập có trần 3 MB, tệp hợp lệ tới được ứng dụng. | `test_nginx_raises_body_limit_to_3m_only_for_the_import_upload_path`, HTTPS ở mục 7 | Khớp (IMP-3, DO duyệt) |

## 2. Chỉ số so sánh (E4)

| Hạng mục | Expected | Actual | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| FX-5 đủ dữ liệu (25 cặp) | beta 1.2, alpha 0.00504, TE 0.03549648, IR 0.14198591 | khớp từng chữ số; API cùng giá trị | `test_fx5_numbers_are_exact`, `test_fx5_benchmark_endpoint_matches_the_fixture_exactly` | Khớp |
| Phẳng 25 cặp | status ok, beta `undefined`/`zero_variance`, beta và alpha null | status ok, reason null, beta null, beta_status `undefined`, TE > 0 (vì danh mục biến động), IR xác định | `test_flat_benchmark_gives_undefined_beta_and_ok_response`, `test_flat_benchmark_with_25_pairs_is_ok_with_null_beta` | Khớp |
| Thiếu dữ liệu 19 cặp | `insufficient_data`, lý do `insufficient_observations` | status `insufficient_data`, reason `insufficient_observations`, beta/alpha null, observations 19 | `test_short_series_is_insufficient_data`, `test_short_benchmark_with_19_pairs_is_insufficient_data` | Khớp |
| Ngày chốt `as_of` | phiên XNYS | lùi về phiên XNYS gần nhất không sau ngày gửi lên; bỏ qua thì là phiên giá mới nhất | `resolve_as_of` (T08) | Khớp; Chờ DO: xác nhận |
| Cửa sổ giá chỉ số | không nêu | 14 ngày trước đầu kỳ (`PRICE_LOOKBACK_DAYS`) | mã nguồn | Chờ DO |
| Tỷ giá lệch | không nêu | tối đa 5 ngày (`MAX_STALE_DAYS`); thiếu thì chuỗi mức không có ngày đó | `app/analytics/fx_convert.py` | Chờ DO |
| Đường phân tích | không gắn cờ | luôn `analytics_v2._core`, không qua `uses_v2_read` | mã nguồn | Chờ DO |

## 3. Danh sách theo dõi và bộ lọc mã (E7)

| Hạng mục | Expected | Actual | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Giới hạn | ≤10 danh sách, ≤100 mã | 422 `validation_error`, chi tiết `limit_reached` | `test_at_most_ten_watchlists`, `test_items_are_limited_to_one_hundred` | Khớp |
| Tên trùng | không nêu | 422 chi tiết `duplicate` (không phân biệt hoa thường) | `test_duplicate_name_is_rejected_case_insensitively` | Lệch có chủ đích: mã dòng mới |
| Mã thiếu giá | không nêu | mã vẫn nằm trong danh sách watchlist, nhưng **không có** trong báo giá | `test_unpriced_asset_stays_in_watchlist_but_not_in_quotes` | Chờ DO: bỏ dòng (hiện tại) hay trả `null` |
| Thay đổi giá | không nêu | so với phiên trước, 2 chữ số | `test_quotes_show_latest_close_and_change_from_previous_session` | Chờ DO |
| Bộ lọc mã | không có trường khuyến nghị | không có `recommendation`, `rating`, `signal`, `buy`, `score` | `test_screener_has_no_recommendation_fields` | Khớp |
| Tham số lọc sai | `validation_error` | `validation_error` với chi tiết `invalid`, `out_of_range`, `invalid_choice` | `test_screener_rejects_bad_parameters` | Khớp |

## 4. Mã lỗi phát sinh trong B2

Trong `Error.code` (đã liệt kê trong OpenAPI): `rate_limited` (429), `file_too_large` (413, từ ứng dụng),
`payload_too_large` (413, chỉ từ Nginx biên), `already_committed` (409).
Trong `error.details[].code` (validation_error, mô tả ở `ErrorDetail.code`): `invalid_file_type`, `unknown_template`.
Không phải HTTP, nằm trong `errors[]` của lô (kiểu `ImportRowError`, mô tả ở `ImportRowError.code`): `invalid_fee`,
`invalid_tax`, `fee_not_allowed`, `tax_not_allowed`, `missing_symbol`, `duplicate_external_id`, `unknown_symbol`,
`insufficient_quantity`, `non_trading_session`, `invalid_quantity`, `out_of_range` và các mã còn lại. Test
`test_row_error_codes_are_listed_in_the_contract` giữ danh sách này khớp runtime.

## 5. Thay đổi hợp đồng trong IMP-2 (tối thiểu)

1. `uploadImport`: thêm `429` với header `Retry-After`, mô tả, và ví dụ `rate_limited` (`retry_after_seconds`).
2. `Error.code`: thêm `rate_limited (429 nhập sao kê)` vào danh sách mã.
3. `Error.retry_after_seconds`: mô tả ghi `too_many_attempts` và `rate_limited`.
4. `docs/hop-dong/mau/v2.json`: thêm ví dụ `uploadImport · vượt giới hạn tải lên`.
5. Runtime 413 đổi từ `payload_too_large` sang `file_too_large` để khớp mẫu có sẵn. Tệp `deploy/nginx` vẫn dùng `payload_too_large` (lớp edge, không đổi).

Checker: `docs/hop-dong/kiem_tra_mau.py` pass (162 ví dụ nhúng, 218 ví dụ mẫu, 57/57 ca tự kiểm).

## 5b. Thay đổi hợp đồng và runtime trong IMP-3

1. `uploadImport`: 413 tách hai ví dụ, `file_too_large` (ứng dụng) và `payload_too_large` (Nginx 3 MB). 422 có ví dụ `invalid_file_type`. 429 mô tả lại theo quy tắc đếm mới.
2. `commitImport`: 409 có ví dụ `already_committed`. 200 ghi rõ `all_or_nothing` có lỗi dòng trả `status: failed`, không phải HTTP.
3. Schema mới `ImportRowError` cho `ImportBatch.errors` và `ImportCommitResult.errors`, tách khỏi `Error`.
4. `Error.code` và `ErrorDetail.code` liệt kê thêm `file_too_large`, `payload_too_large`, `already_committed`, `invalid_file_type`, `unknown_template`.
5. `docs/hop-dong/mau/v2.json`: thêm ví dụ 413 Nginx, 422 `invalid_file_type`, 409 `already_committed`; sửa thông điệp 413 ứng dụng thành "Tệp vượt giới hạn 2 MB (2.097.152 byte)."
6. Runtime: quota tính lần thử (bảng ở mục 1); 413 ứng dụng dùng thông điệp 2 MiB; route không còn tự kiểm kích thước.
7. Nginx: trần 3 MB chỉ cho `location ~ ^/api/v1/portfolios/[^/]+/imports$`; các đường khác 64 KB, proxy và header giữ nguyên.

Checker sau IMP-3: xem mục 7.

## 6. Việc DO cần quyết định

1. Mẫu `IPRM_STANDARD_XLSX`: danh mục hay nội bộ.
2. Phí/thuế bỏ trống và quy tắc B1: đối chiếu với `mau/v2.json`.
3. Báo giá khi mã thiếu giá: bỏ dòng (hiện tại) hay trả `null`.
4. Ngày chốt `as_of`, cửa sổ 14 ngày, tỷ giá lệch 5 ngày, mã trạng thái của chỉ số.
5. Giới hạn tốc độ theo IP ở edge cho đường nhập: chưa làm, hiện chỉ có giới hạn theo người dùng trong ứng dụng.

Đã đóng trong IMP-3: trần 3 MB cho đường nhập (DO duyệt), đếm lần thử 413/422 vào quota, `already_committed` và `invalid_file_type` trong hợp đồng.

## 7. Bằng chứng IMP-3

Mã nguồn được kiểm ở commit `027e3ef` (cây `cff0a4eb…`, base `9de884e` với cây `c67c2d7f…`). Commit đánh dấu tài liệu này chỉ đổi một tệp `.md`; cây `backend/` và `deploy/` không đổi.

| Mục | Kết quả | Bằng chứng |
|---|---|---|
| Full pytest | 1316 passed, exit 0 | `full_pytest_imp3_wip.log` |
| Checker hợp đồng | exit 0; 166 ví dụ nhúng, 221 ví dụ mẫu, 57/57 ca tự kiểm | `imp3_checker.log` |
| F-02 MT-16-04 | exit 0 | `imp3_f02.log` |
| Oracle T18 | exit 0 | `imp3_t18.log` |
| Oracle T24 | exit 0; 8 dòng PASS | `imp3_t24.log` |
| FX-0 demo-flow, stack sạch `iprm-b2-fx3` | 67/67 PASS, exit 0 | `b2_fx3_demo_flow_027e3ef.log` |
| HTTPS tải lên (16 ca) | EDGE IMP-3 PASS: 90 KB → 202; 1,99 MB (4500 dòng) → 202; trên 2 MiB → app 413 `file_too_large`; trên 3 MiB → Nginx 413 `payload_too_large`; login và commit 100 KB → Nginx 413 | `b2_edge_imp3_027e3ef.log` |
| Smoke API | SMOKE PASS | `b2_fx3_smoke_027e3ef.log` |
| CI | 3 passing, 0 failing, 0 pending (`ccd_pr get_status`, PR #43, draft) | chưa ghi SHA trong phản hồi |

Migration: không đổi trong IMP-3. `audit_logs` đã có sẵn cột và chỉ mục cần thiết.

Stack `iprm-b2-fx2` (135a1a2) đã lưu log (`b2_fx2_stack_logs_135a1a2.txt`) và gỡ kèm volume; chỉ volume của project đó bị xóa. Stack `iprm-b2-fx3` (027e3ef) vẫn chạy.
