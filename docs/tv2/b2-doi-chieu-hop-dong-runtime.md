# V2B2 · Đối chiếu hợp đồng ↔ runtime (E3, E4, E7) — expected/actual cuối

Mục đích: DO đọc expected (hợp đồng sau IMP-2) và actual (runtime, có test chứng minh) để chốt phần còn lại.
Hợp đồng `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v2.json` đã được sửa tối thiểu: chỉ thêm 429 cho
`uploadImport`, một ví dụ 429, mã `rate_limited` trong danh sách mã, và ghi chú `retry_after_seconds`.

Trạng thái: **Khớp** (expected = actual, có test), **Lệch có chủ đích** (ghi rõ lý do), **Chờ DO** (cần quyết định).

## 1. Nhập sao kê (E3)

| Hạng mục | Expected (hợp đồng) | Actual (runtime) | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Loại tệp | `file_kind` csv/xlsx | CSV UTF-8 và XLSX (sheet đầu) | `test_xlsx_fixture_gives_the_same_fx4_outcome` | Khớp |
| Mẫu XLSX | không nêu | `IPRM_STANDARD_XLSX`, cùng cột với `IPRM_STANDARD` | `test_templates_are_listed_with_system_entries` | Chờ DO: đưa vào danh mục mẫu hay chỉ nội bộ |
| Giới hạn kích thước | 413, tệp quá lớn | 413 mã `file_too_large` (đúng mẫu `v2.json`). Tệp > 2 MB bị chặn ở ứng dụng. | `test_oversize_and_invalid_files_do_not_use_quota`, `test_oversize_file_is_rejected_with_413` | Khớp |
| Giới hạn số dòng | 5.000 dòng | 422 `validation_error`, chi tiết `too_many_rows`, tính cả XLSX | `test_xlsx_with_more_than_max_rows_is_rejected` | Khớp |
| Sai loại tệp | không nêu | 422 `validation_error`, chi tiết `invalid_file_type` (chữ ký ZIP/OLE/PDF, byte NUL, XLSX hỏng) | `test_wrong_file_kind_is_rejected_with_422` | Khớp (mã chi tiết, không liệt kê trong `Error.code`) |
| Ô công thức | không nêu | giữ chuỗi `=...`, bị từ chối (`formula_like` cho mã, ghi chú, mã CK) | `test_xlsx_formula_cell_is_rejected`, `test_formula_cells_are_rejected` | Khớp với quy tắc CSV |
| Quota tải lên | không nêu trong `uploadImport` trước IMP-2 | 20 lô xem trước / 10 phút theo người dùng (cửa sổ trượt). Vượt thì 429 `rate_limited`, `retry_after_seconds`, header `Retry-After`. | `test_upload_rate_limit_returns_429_and_recovers_after_the_window`, `test_sliding_window_frees_one_slot_at_a_time`, `test_other_user_is_not_blocked_by_my_quota` | Khớp (đã thêm vào OpenAPI: 429 + ví dụ) |
| Tệp 413/422 có tính quota | không nêu | không tính: chỉ lô xem trước đã tạo được đếm. Ở ngưỡng, 413 vẫn trả 413 (kiểm kích thước trước), còn 422 trả 429 (kiểm quota trước khi đọc tệp). | `test_oversize_and_invalid_files_do_not_use_quota`, `test_at_the_limit_size_is_checked_first_and_file_type_after_quota` | Chờ DO: có đếm cả lần thử lỗi không |
| Yêu cầu đồng thời | không nêu | 25 yêu cầu song song, người dùng có 20 slot: đúng 20 × 202, 5 × 429, không vượt ngưỡng (khóa dòng người dùng) | `test_concurrent_uploads_never_exceed_the_limit` | Khớp |
| Payload 429 | 429 có `Retry-After` và `Error` | `{"error": {code: rate_limited, message, details: [], retry_after_seconds, request_id}}`, header `Retry-After` bằng `retry_after_seconds` | `test_429_payload_matches_the_openapi_definition` | Khớp |
| Phí tường minh | không nêu rõ | phí hợp lệ trong tệp được giữ nguyên (lệnh mua/bán) | `test_fee_from_file_is_kept_and_blank_fee_is_calculated`, `test_explicit_zero_and_blank_fee_tax_are_stored_as_specified[csv|xlsx]` | Khớp |
| Phí bằng 0 | không nêu | giữ 0, không tính lại | cùng test trên | Khớp |
| Phí/thuế bỏ trống | không nêu | engine tính theo biểu phí (quy tắc B1); thuế chỉ với lệnh bán | cùng test trên | Khớp (đối chiếu `mau/v2.json`: Chờ DO) |
| Thuế lệnh mua | không nêu | 422 dòng `tax_not_allowed` | `test_fee_and_tax_rules_produce_row_errors` | Lệch có chủ đích: mã dòng mới |
| Phí/thuế tiền mặt | không nêu | `fee_not_allowed`, `tax_not_allowed` (trước đây bị bỏ qua âm thầm) | cùng test trên | Lệch có chủ đích: mã dòng mới |
| Phí/thuế âm | không nêu | `invalid_fee`, `invalid_tax` | cùng test trên | Lệch có chủ đích: mã dòng mới |
| Khóa idempotency | không nêu | SHA-256 hex 64 ký tự của `external_id` hoặc các trường đã chuẩn hóa (gồm phí, thuế) | `test_imports_pg` (nhập lại thêm 0) | Khớp với giới hạn 8–64 ký tự |
| Lưu tệp gốc | không lưu | không lưu; `staged_rows` xóa khi commit thành công | `test_committed_batch_drops_staged_rows` | Khớp |
| Nhập đồng thời | không nêu | commit khóa dòng danh mục; lần thua nhận 409 `already_committed`; thử lại vẫn 409 | `test_two_batches_with_the_same_rows_create_each_row_once`, `test_two_different_batches_keep_sequence_and_cash_exact`, `test_same_batch_committed_twice_concurrently_applies_once` | Khớp |
| Edge (nginx) | không nêu | nginx chặn thân > 64 KB trước ứng dụng, trả `payload_too_large` (JSON). Tệp import hợp lệ từ 64 KB đến 2 MB **không tới được ứng dụng** qua edge. | `deploy/nginx/default.conf.template`, `test_nginx_limits_body_size_to_64k_with_json_413` | **Lệch, chưa sửa**: cần DO quyết định nâng giới hạn cho đường nhập (xem mục 6) |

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

Trong `Error.code` (đã liệt kê trong OpenAPI): `rate_limited` (429).
Trong `error.details[].code` (validation_error, không liệt kê trong `Error.code`): `invalid_file_type`, `too_many_rows`,
`missing_column`, `unknown_template`, `invalid_fee`, `invalid_tax`, `fee_not_allowed`, `tax_not_allowed`, `limit_reached`,
`duplicate`, `unknown_asset`, và các mã dòng trong `errors[].code` của lô.
Trạng thái HTTP khác: `file_too_large` (413, khớp mẫu), `already_committed` (409, chưa liệt kê trong `Error.code`).

## 5. Thay đổi hợp đồng trong IMP-2 (tối thiểu)

1. `uploadImport`: thêm `429` với header `Retry-After`, mô tả, và ví dụ `rate_limited` (`retry_after_seconds`).
2. `Error.code`: thêm `rate_limited (429 nhập sao kê)` vào danh sách mã.
3. `Error.retry_after_seconds`: mô tả ghi `too_many_attempts` và `rate_limited`.
4. `docs/hop-dong/mau/v2.json`: thêm ví dụ `uploadImport · vượt giới hạn tải lên`.
5. Runtime 413 đổi từ `payload_too_large` sang `file_too_large` để khớp mẫu có sẵn. Tệp `deploy/nginx` vẫn dùng `payload_too_large` (lớp edge, không đổi).

Checker: `docs/hop-dong/kiem_tra_mau.py` pass (162 ví dụ nhúng, 218 ví dụ mẫu, 57/57 ca tự kiểm).

## 6. Việc DO cần quyết định

1. **Edge 64 KB chặn tệp nhập hợp lệ tới 2 MB** (mục 1, dòng cuối). Đề xuất: nâng `client_max_body_size` riêng cho đường `/imports` lên 2 MB + phần mở đầu multipart, giữ 64 KB cho phần còn lại. Chưa sửa vì là cấu hình bảo mật chung của edge.
2. Có đếm lần thử bị 422 vào quota hay không (hiện không).
3. Mẫu `IPRM_STANDARD_XLSX`: danh mục hay nội bộ.
4. Phí/thuế bỏ trống và quy tắc B1: đối chiếu với `mau/v2.json`.
5. Báo giá khi mã thiếu giá: bỏ dòng (hiện tại) hay trả `null`.
6. Ngày chốt `as_of`, cửa sổ 14 ngày, tỷ giá lệch 5 ngày, mã trạng thái của chỉ số.
7. `already_committed` và `invalid_file_type` có đưa vào `Error.code` không.
