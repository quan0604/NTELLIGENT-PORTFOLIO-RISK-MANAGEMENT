# V2B2 · Đối chiếu hợp đồng ↔ runtime (E3, E4, E7)

Mục đích: DO chốt phần còn lệch giữa `docs/hop-dong/openapi.yaml` và hành vi thực trong nhánh
`tv2/v2-b2-nhap-so-sanh-theo-doi`. Tài liệu này không đổi hợp đồng. Mọi thay đổi OpenAPI cần DO duyệt riêng.

Trạng thái ký hiệu: **Khớp** (hợp đồng đã mô tả đúng), **Lệch** (runtime làm khác hoặc thêm mã không có trong
hợp đồng), **Chờ DO** (cần DO chốt trước khi QA).

## 1. Nhập sao kê (E3)

| Hạng mục | Hợp đồng hiện tại | Runtime B2 | Trạng thái |
|---|---|---|---|
| Loại tệp | `file_kind` có `csv`, `xlsx` | CSV UTF-8 và XLSX (sheet đầu tiên, openpyxl) | Khớp |
| Mẫu XLSX | không có mẫu riêng | thêm mẫu hệ thống `IPRM_STANDARD_XLSX` (cùng cột với `IPRM_STANDARD`) | Chờ DO: xác nhận bổ sung mẫu dữ liệu |
| Giới hạn | 2 MB, 5.000 dòng | 2 MB (413 `payload_too_large`), 5.000 dòng (422 `too_many_rows`), tính cả XLSX | Khớp |
| Sai loại tệp | không mô tả | 422 `validation_error`, chi tiết `invalid_file_type`: CSV có chữ ký ZIP/OLE/PDF/byte NUL; XLSX không có chữ ký ZIP hoặc không mở được | Lệch: mã mới, cần DO duyệt |
| Ô công thức XLSX | không mô tả | giữ chuỗi `=...`, bị từ chối như CSV (`formula_like` cho mã, ghi chú, mã CK; còn lại báo lỗi định dạng) | Khớp với quy tắc CSV |
| Phí và thuế từ tệp | không mô tả rõ | lệnh mua/bán: phí hợp lệ được giữ nguyên; ô trống thì engine tính theo biểu phí (quy tắc B1). Thuế chỉ với lệnh bán. | Chờ DO: đối chiếu `docs/hop-dong/mau/v2.json` |
| Thuế lệnh mua | không mô tả | 422 dòng `tax_not_allowed` | Lệch: mã mới |
| Phí, thuế tiền mặt | không mô tả | `fee_not_allowed`, `tax_not_allowed` (trước đây bị bỏ qua âm thầm) | Lệch: mã mới |
| Phí, thuế âm | không mô tả | `invalid_fee`, `invalid_tax` | Lệch: mã mới |
| Khóa idempotency | không mô tả | SHA-256 hex 64 ký tự của `external_id`, hoặc của các trường đã chuẩn hóa (gồm phí, thuế) | Khớp với giới hạn 8–64 ký tự của giao dịch |
| Lưu tệp gốc | không lưu | không lưu; `staged_rows` chỉ giữ trong lúc xem trước và bị xóa khi commit thành công | Khớp |
| Giới hạn tải lên theo người dùng | không mô tả | tối đa 20 lô xem trước trong 10 phút (cửa sổ trượt, đếm theo `created_by`); vượt thì 429 `rate_limited`, `retry_after_seconds` và header `Retry-After`. Cơ chế giống khóa đăng nhập v1. | Lệch: 429 và mã `rate_limited` chưa có trong `uploadImport` của OpenAPI. Cần DO duyệt thêm vào `responses`. |
| Lượt tải lên bị 422/413 | không mô tả | không tính vào giới hạn 429 (chỉ đếm lô xem trước được tạo) | Chờ DO: có cần đếm cả lần thử lỗi không |
| Nhập song song | không mô tả | commit khóa dòng danh mục `FOR UPDATE`; lần thua nhận 409 `already_committed` khi cùng lô; test PG hai phiên đồng thời và thử lại | Khớp |
| Mã lỗi có thể gặp | `validation_error`, `already_committed`, `payload_too_large` | xem mục 4 | Chờ DO |

## 2. Chỉ số so sánh (E4)

| Hạng mục | Hợp đồng hiện tại | Runtime B2 | Trạng thái |
|---|---|---|---|
| Ngày chốt `as_of` | phiên XNYS | `resolve_as_of`: ngày gửi lên được lùi về phiên XNYS gần nhất không sau ngày đó; bỏ qua thì là phiên có giá mới nhất trong kho | Khớp |
| Cửa sổ giá của chỉ số | không mô tả | lấy thêm 14 ngày trước đầu kỳ (`PRICE_LOOKBACK_DAYS`) để có giá phiên trước | Chờ DO: xác nhận số ngày |
| Quy đổi tiền chỉ số khác tiền cơ sở | không mô tả | theo tỷ giá gần nhất, cho phép lệch tối đa 5 ngày (`MAX_STALE_DAYS`); ngày không có tỷ giá thì không có mức | Chờ DO |
| Làm tròn | không mô tả | chuỗi thập phân 8 chữ số cho chỉ số; chuỗi 2 chữ số cho chuỗi mức | Chờ DO |
| Kỳ dữ liệu ít | không mô tả | `insufficient_data` khi dưới 20 quan sát; phương sai bằng 0 thì beta là `zero_variance` | Chờ DO: mã trạng thái |
| Chỉ số bắt buộc | VNINDEX, VN30, SPX | seed mô phỏng qua `seed-markets` (idempotent); FX-5 không phụ thuộc seed | Khớp |
| Đường dẫn phân tích | không gắn cờ | luôn dùng `analytics_v2._core`, không qua `uses_v2_read` | Chờ DO |

## 3. Danh sách theo dõi và bộ lọc mã (E7)

| Hạng mục | Hợp đồng hiện tại | Runtime B2 | Trạng thái |
|---|---|---|---|
| Giới hạn | ≤10 danh sách, ≤100 mã | 422 `validation_error`, chi tiết `limit_reached` | Khớp (mã chi tiết là mã mới) |
| Tên trùng (không phân biệt hoa thường) | không mô tả | 422, chi tiết `duplicate` | Lệch: mã mới |
| Báo giá khi mã thiếu giá | không mô tả | mã không có giá trong cửa sổ 400 ngày tới `as_of` bị **bỏ khỏi danh sách**, không trả dòng `null` | Chờ DO |
| Thay đổi giá | không mô tả | so với phiên trước, 2 chữ số thập phân | Chờ DO |
| Bộ lọc mã | không có trường khuyến nghị | `exchange`, `asset_type`, `price_min/max`, `change_min`, `change_days`, `sort`, `page`, `page_size`; không có trường `recommendation`, `rating`, `signal`, `buy`, `score` | Khớp |
| Mã không hợp lệ ở bộ lọc | `validation_error` | `validation_error` với chi tiết `invalid`, `out_of_range`, `invalid_choice` | Khớp |

## 4. Mã lỗi phát sinh trong B2 (chưa có trong hợp đồng)

Các mã dưới đây đi trong `error.details[].code` hoặc `error.code`. Hợp đồng chỉ mô tả 422, 409, 413 chung.

- Nhập (dòng lỗi và chi tiết): `invalid_file_type`, `invalid_encoding`, `empty_file`, `missing_column`, `too_many_rows`,
  `unknown_template`, `invalid_date`, `unsupported_type`, `missing_symbol`, `invalid_quantity`, `invalid_price`,
  `amount_not_allowed`, `invalid_amount`, `symbol_not_allowed`, `invalid_currency`, `invalid_number`, `invalid_fee`,
  `invalid_tax`, `fee_not_allowed`, `tax_not_allowed`, `formula_like`, `duplicate_external_id`, `duplicate_row`,
  `unknown_symbol`, `ambiguous_symbol`, `currency_mismatch`, `missing_fx`, `insufficient_quantity`, `insufficient_cash`,
  `non_trading_session`, `calendar_missing`, `insufficient_proceeds`, `no_position`, `same_currency`.
- Nhập (trạng thái HTTP): `already_committed` (409), `payload_too_large` (413), `rate_limited` (429, kèm `retry_after_seconds`).
- Danh sách theo dõi: `limit_reached`, `duplicate`, `unknown_asset`, `not_found` (404 khi mã không có trong danh sách).

Đề xuất cho DO: thêm `invalid_file_type`, `rate_limited` và các mã phí/thuế vào `docs/hop-dong/mau/` và `responses`
của `uploadImport`, hoặc chốt tên khác. Mã của engine (`insufficient_cash`, `non_trading_session`, …) đã có sẵn trong
hành vi V2 và không đổi.

## 5. Việc DO cần quyết định

1. Có chấp nhận 429 `rate_limited` cho `uploadImport` (20 lô xem trước trong 10 phút) và cách tính giới hạn này không.
2. Có đưa `invalid_file_type` và các mã phí/thuế vào hợp đồng.
3. Mẫu `IPRM_STANDARD_XLSX`: thêm vào danh sách mẫu hay chỉ là mẫu nội bộ.
4. Quy tắc phí/thuế từ tệp so với `docs/hop-dong/mau/v2.json`.
5. Báo giá thiếu giá: bỏ dòng (hiện tại) hay trả dòng `null`.
6. Cửa sổ giá 14 ngày và tỷ giá lệch 5 ngày cho chỉ số.
