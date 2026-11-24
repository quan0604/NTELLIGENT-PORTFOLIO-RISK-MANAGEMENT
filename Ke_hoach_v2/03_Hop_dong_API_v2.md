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
| 409 | Xung đột trạng thái | `sync_already_running`, `idempotency_conflict` |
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
| 413 | `file_too_large` | Tệp vượt giới hạn kích thước |
| 422 | `unsupported_file`, `too_many_rows`, `template_mismatch` | Tệp sai loại, quá nhiều dòng, hoặc không khớp mẫu |
| 409 | `batch_not_preview` | Commit một batch không còn ở trạng thái preview |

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

**Lỗi riêng:** sai lô trả `201` với `status=rejected`, `reject_reason=invalid_lot_size`; `422 not_paper_portfolio`; `409 group_closed`.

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
