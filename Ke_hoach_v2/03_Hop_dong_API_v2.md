# Hợp đồng API v2 · Khung endpoint

**Chủ tài liệu:** TV2. **Người duyệt:** TV1, TV3.

Đây là khung để chốt ở T23. Bản chính thức được viết vào `docs/hop-dong/openapi.yaml` (phiên bản `2.0.0`), kèm ví dụ trong `docs/hop-dong/mau/*.json` và `kiem_tra_mau.py`, theo cách làm của v1.

## 0. Quy ước giữ từ v1

**Đường dẫn và xác thực**
- Tiền tố đường dẫn: `/api/v1`.
- Cookie phiên HttpOnly. Mọi request ghi phải có `X-CSRF-Token`.
- Request ghi có `Idempotency-Key`: gửi lại thì nhận đúng kết quả cũ.

**Kiểm tra đầu vào**
- Trường lạ trong body bị từ chối với `422 unknown_field`.

**Lỗi**

| Mã | Ý nghĩa | Ví dụ |
|---|---|---|
| 401 | Chưa đăng nhập | |
| 403 | Không có quyền thao tác | `csrf_failed`, `forbidden` |
| 404 | Tài nguyên không tồn tại, hoặc thuộc người khác | |
| 409 | Xung đột trạng thái | `sync_already_running`, `idempotency_key_reused` |
| 422 | Dữ liệu không hợp lệ | `validation_error`, `non_trading_session`, `insufficient_cash`, `insufficient_quantity` |
| 429 | Vượt hạn mức | `rate_limited`, `ai_quota_exceeded` |

**Số liệu phân tích** luôn có các trường `value`, `unit`, `as_of`, `status`, `reason`, `observations`. Giá trị không xác định được thì `value=null`.

**Trường mới dùng chung (v2)**
- `currency`: mọi số tiền đều kèm loại tiền.
- `is_simulated`: cho biết dữ liệu giá, tỷ giá, chỉ số hay tin tức là mô phỏng.
- `base_currency`: tiền cơ sở của danh mục.

## 1. Endpoint sửa (tương thích ngược)

| Endpoint | Thay đổi | Tương thích |
|---|---|---|
| `POST /portfolios` | Thêm `base_currency` (`USD`\|`VND`, mặc định `VND` cho tài khoản mới theo D-V2-01) và `kind` (`real`\|`paper`, mặc định `real`) | Client v1 không gửi hai trường này vẫn chạy |
| `GET /assets` | Thêm bộ lọc `exchange`, `asset_type`, `sector`, `q`. Phản hồi có thêm `exchange`, `currency`, `lot_size` | Thêm trường, không đổi trường cũ |
| `POST /portfolios/{id}/transactions` | Thêm loại `stock_dividend` và `fx_exchange`. Thêm các trường `currency`, `tax`, `broker_fee_schedule_id` (tuỳ chọn) | Phí và thuế tự tính khi client không gửi `fee`/`tax` và có `fee_schedule`. Client gửi `fee` thì dùng giá trị client gửi |
| `GET /portfolios/{id}/holdings` | `cash` thành mảng theo loại tiền. Thêm `cash_total_base`. Mỗi vị thế có thêm `currency`, `fx_rate`, `market_value_base`, `unrealized_price_gain_base`, `unrealized_fx_gain_base` | **Đổi cấu trúc `cash`.** Giữ trường `cash_amount` cũ cho danh mục chỉ có một loại tiền, đánh dấu deprecated |
| `GET /portfolios/{id}/valuation`, `/performance`, `/allocation`, `/risk` | Thêm `base_currency`. Thêm `allocation` theo `exchange` và `currency`. Thêm trạng thái `missing_fx` | Danh mục USD cũ cho cùng số liệu (FX-0) |

## 2. Endpoint mới

### 2.1 Thị trường và tỷ giá (E1, E2)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/exchanges` | Danh sách sàn: `mic`, tên, múi giờ, tiền, giờ đóng cửa |
| GET | `/exchanges/{mic}/sessions?from&to` | Ngày phiên trong khoảng |
| GET | `/fee-schedules?exchange=` | Biểu phí theo sàn. Dữ liệu demo là mô phỏng |
| GET | `/fx-rates?base&quote&from&to` | Chuỗi tỷ giá, có `is_simulated` |
| POST | `/admin/fx-sync` | Quản trị viên chạy đồng bộ tỷ giá. Trả 202, hoặc 409 nếu đang chạy |

### 2.2 Nhập sao kê (E3)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/import-templates` | Mẫu ánh xạ của hệ thống và của người dùng |
| POST | `/portfolios/{id}/imports` | `multipart/form-data` gồm `file` và `template_id`. Trả `import_batch` ở trạng thái `preview`: `rows_total`, `rows_ok`, `rows_error`, `errors[{row, field, code, message}]`, `sample[]` (20 dòng đầu sau khi chuẩn hoá) |
| POST | `/portfolios/{id}/imports/{batch_id}/commit` | Body `{mode: "all_or_nothing" \| "valid_only"}`. Trả số giao dịch mới tạo và số dòng đã có từ trước |
| GET | `/portfolios/{id}/imports` | Lịch sử các lần nhập |

**Lỗi riêng:**

| Mã | Mã lỗi | Khi nào |
|---|---|---|
| 409 | `already_committed` | Lô đã được ghi |
| 413 | `file_too_large` (ứng dụng), `payload_too_large` (Nginx) | Tệp vượt 2.097.152 byte hoặc thân multipart vượt 3.145.728 byte |
| 422 | `validation_error` | Chi tiết theo trường, ví dụ `invalid_file_type`, `too_many_rows`, `missing_column`, `unknown_template` |
| 429 | `rate_limited` | Quá 20 lần tải lên theo người dùng trong cửa sổ trượt 10 phút. Có `Retry-After`. |

### 2.3 Chỉ số tham chiếu (E4)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/benchmarks` | Danh sách chỉ số |
| GET | `/portfolios/{id}/benchmark?code=VNINDEX&period=1Y&as_of=` | Trả `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`, `series[{date, portfolio_index, benchmark_index}]`. Mỗi chỉ số theo quy ước mục 0. Có `converted_currency` nếu chỉ số khác tiền cơ sở |

### 2.4 Theo dõi và bộ lọc (E7)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET / POST | `/watchlists` | Liệt kê hoặc tạo danh sách theo dõi |
| PATCH / DELETE | `/watchlists/{id}` | Sửa hoặc xoá danh sách |
| POST / DELETE | `/watchlists/{id}/items` | Thêm hoặc bỏ mã |
| GET | `/watchlists/{id}/quotes?as_of=` | Giá đóng cửa và thay đổi so với phiên trước |
| GET | `/screener?exchange&asset_type&sector&price_min&price_max&change_days&change_min&change_max&sort&page` | Bộ lọc mã. Không có trường điểm hay khuyến nghị |

### 2.5 Cảnh báo và thông báo (E5)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET / POST | `/alert-rules` | Liệt kê hoặc tạo quy tắc. Kiểm `kind`, `threshold`, `channels ⊆ {in_app, email, telegram}` |
| PATCH / DELETE | `/alert-rules/{id}` | Sửa hoặc xoá quy tắc |
| GET | `/alert-rules/{id}/events` | Lịch sử kích hoạt |
| GET | `/notifications?unread=` | Danh sách thông báo trong app |
| POST | `/notifications/{id}/read` | Đánh dấu đã đọc |
| POST | `/admin/alerts/evaluate` | Quản trị viên chạy đánh giá một lượt `{as_of}`. Dùng cho QA |

### 2.6 Giao dịch giấy (E8)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/paper-groups` | Tạo nhóm `{name, start_cash, currency, start_date, end_date}`. Trả `join_code` và `portfolio_id` của chủ nhóm |
| POST | `/paper-groups/join` | Tham gia nhóm `{join_code}`. Tự tạo danh mục `kind='paper'`, trả `portfolio_id` của người tham gia; join lặp cùng nhóm trả cùng ID |
| GET | `/paper-groups/{id}/leaderboard?as_of=` | Bảng xếp hạng `[{rank, display_name, twr, mdd, trades}]`. Thành viên xem được; người ngoài nhóm nhận 404 |
| POST | `/portfolios/{id}/paper-orders` | Đặt lệnh `{asset_id, side, quantity}`. Chỉ cho danh mục `paper`. Trả lệnh `pending` hoặc `filled` |
| GET | `/portfolios/{id}/paper-orders` | Danh sách lệnh và trạng thái |

**Lỗi riêng:** sai lô trả `201` với `status=rejected`, `reject_reason=invalid_lot_size`; danh mục không phải `paper` hoặc không thuộc người gọi trả `404 not_found` (runtime không có mã `not_paper_portfolio`); nhóm đã kết thúc trả `409 group_ended` khi tham gia nhóm (`POST /paper-groups/join`) và `422 validation_error` với `details[].code=group_ended` khi đặt lệnh (runtime không có mã `group_closed`). Đối chiếu: `backend/app/services/paper_trading.py`, `paper_groups.py`, `backend/tests/test_paper_fx6_pg.py`, `test_paper_groups_pg.py`.

### 2.7 Báo cáo (E6)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/portfolios/{id}/reports` | Tạo báo cáo `{period_kind, period_start?, period_end?, format, include_ai_summary}`. Trả 202 kèm `report_job` |
| GET | `/portfolios/{id}/reports` | Danh sách báo cáo |
| GET | `/portfolios/{id}/reports/{job_id}` | Trạng thái và `file_sha256` |
| GET | `/portfolios/{id}/reports/{job_id}/file` | Tải tệp, có kiểm quyền. `Content-Disposition` dùng tên tệp an toàn |

### 2.8 Trợ lý AI (E9, chi tiết ở tệp 04)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/portfolios/{id}/assistant/summary` | Body `{as_of?, period?: "1M"}`. Trả `ai_summary` (schema ở tệp 04 mục 3.3). Gọi lại với cùng dữ kiện thì trả bản đã lưu (`cached: true`) |
| GET | `/portfolios/{id}/assistant/news?as_of=&days=7` | Tóm tắt tin của các mã đang nắm. Mỗi tin có `source`, `source_url`, `published_at`, `symbols`, `is_simulated` |
| POST | `/assistant/feedback` | Body `{summary_id, rating: up\|down, reason?}` |
| GET | `/assistant/usage` | Số lượt đã dùng và hạn mức trong ngày |

**Lỗi riêng:**

| Mã | Mã lỗi | Khi nào |
|---|---|---|
| 429 | `ai_quota_exceeded` | Vượt hạn mức gọi AI |
| 503 | `ai_unavailable` | Nhà cung cấp lỗi, hoặc `IPRM_AI_PROVIDER` tắt |
| 422 | `ai_output_rejected` | Đầu ra không qua hàng rào sau hai lần thử. Client hiển thị thông báo trung tính |

## 3. Quy trình chốt hợp đồng (T23)

1. TV2 viết `openapi.yaml` 2.0.0 và ví dụ JSON cho mọi endpoint mới và endpoint sửa. Ví dụ phải có các ca thiếu dữ liệu và ca lỗi.
2. TV3 kiểm: số liệu trong ví dụ phải khớp fixture FX-1 đến FX-7.
3. TV1 kiểm: đủ trường để dựng wireframe T22.
4. `kiem_tra_mau.py` mở rộng để kiểm mọi ví dụ theo schema. Thoát 0 là điều kiện PASS.
5. Sau V1, **mọi thay đổi hợp đồng** phải qua một PR riêng có QA chéo, giống quy trình T11-IMP-doc của v1.

## 4. Nhật ký hợp đồng backend B1–B5

Các mục dưới đây ghi hành vi đã triển khai trên main. Xem [bảng mã lỗi dành cho giao diện](../docs/tv2/ma-loi-ui.md) để phân biệt mã lỗi HTTP và mã chi tiết theo trường.

| Quyết định | Hành vi đã triển khai | Minh chứng |
|---|---|---|
| LĐ-V2-12 | Khi thiếu tỷ giá khiến sổ không thể phát lại, thao tác ghi hoặc đường đọc phải phát lại sổ trả HTTP 422, `error.code=validation_error`. `error.details[0]` có `code=missing_fx`, `field`, `message`, `base`, `quote` và `date` (YYYY-MM-DD). Nếu sổ vẫn đọc được mà chỉ thiếu tỷ giá tại mốc định giá, phản hồi có thể là HTTP 200 với `data_status=missing_fx` và danh sách `missing_fx`. | [PR #42](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/42), [tạo lỗi](../backend/app/services/portfolio_v2.py#L229), [ca ghi và định giá](../backend/tests/test_missing_fx_pg.py), [ca đọc dữ liệu cũ](../backend/tests/test_missing_fx_replay_pg.py). |
| LĐ-V2-13 | Khi tải sao kê, ứng dụng trả 413 `file_too_large` nếu riêng tệp vượt 2.097.152 byte. Nginx trả 413 `payload_too_large` nếu thân multipart vượt 3.145.728 byte. 422 `validation_error` mang mã chi tiết (ví dụ `invalid_file_type`, `too_many_rows`, `missing_column`, `unknown_template`). Giới hạn ứng dụng là 20 lần mỗi người dùng trong cửa sổ trượt 10 phút. Mã 429 `rate_limited` có `Retry-After` bằng `error.retry_after_seconds`. Lần tới được bước kiểm tệp và bị 413/422 vẫn tính. Lần bị chặn trước bước đó hoặc bị 429 không tính. | [PR #43](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/43), [đối chiếu hai lớp](../docs/tv2/b2-doi-chieu-hop-dong-runtime.md#1-nhập-sao-kê-e3), [ca hạn mức](../backend/tests/test_imports_quota_pg.py). |
| LĐ-V2-15 | Người dùng sở hữu danh mục giấy của nhóm nhận HTTP 403 `forbidden` khi ghi tay qua `POST /portfolios/{id}/transactions` hoặc xác nhận ghi sao kê qua `POST /portfolios/{id}/imports/{batch_id}/commit`. Yêu cầu bị từ chối không ghi giao dịch, lô nhập vẫn `preview`. Truy cập danh mục của người khác nhận 404 `not_found` theo quy tắc quyền sở hữu. | [PR #44](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/44), [kiểm ghi tay và xác nhận sao kê](../backend/tests/test_paper_write_guard_pg.py). |
