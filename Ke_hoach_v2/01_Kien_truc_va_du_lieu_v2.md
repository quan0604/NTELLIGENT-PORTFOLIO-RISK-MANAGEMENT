# Kiến trúc và mô hình dữ liệu v2

Chủ tài liệu: TV2. Người duyệt: TV1, TV3. Tài liệu dựa trên cấu trúc mã tại `v1.0`:
- `backend/app/{analytics,api/v1,services,market_data,db,schemas,core}`
- `backend/migrations/versions/0001…0005`
- `frontend/src/features/*`

## 1. Nguyên tắc kiến trúc

- **Giữ Modular Monolith.** Không tách microservice. Thêm module mới dưới `backend/app` theo đúng ba lớp hiện có: `api/v1` → `services` → `analytics` / `market_data`.
- **Engine thuần** nằm trong `backend/app/analytics`. Engine không đọc DB, không gọi mạng, nhận dữ liệu và trả kết quả. Nhờ vậy TV3 kiểm được bằng fixture.
- **Tác vụ nền** (đồng bộ giá, tỷ giá, đánh giá cảnh báo, sinh báo cáo, tóm tắt tin) chạy trong dịch vụ `worker`, dùng chung mã backend.
  - Mỗi tác vụ có một **lệnh CLI chạy một lượt**, để QA gọi trực tiếp mà không chờ lịch.
  - Đồng hồ lấy từ `core/clock.py`, tiêm được khi kiểm.
- **Nhà cung cấp bên ngoài** (giá, tỷ giá, chỉ số, tin tức, email, Claude API) luôn đi qua một **interface** và có ít nhất một **bản stub hoặc fixture**, giống `market_data/twelvedata.py` và `testing/stub_provider.py` của v1.

## 2. Thành phần sau khi mở rộng

```
Trình duyệt ──HTTPS──► edge (Nginx) ──► frontend (React tĩnh)
                              │
                              └──/api──► backend (FastAPI)
                                            │  ├─ api/v1: + exchanges, fx, imports, benchmarks,
                                            │  │          watchlists, screener, alerts, notifications,
                                            │  │          paper, groups, reports, ai
                                            │  ├─ services: + fx, import_service, benchmark, alert,
                                            │  │            notification, paper, report, ai_assistant, news
                                            │  └─ analytics: + fees_vn, fx_convert, benchmark_metrics,
                                            │               paper_matching, alert_eval, report_builder
                                            ▼
                                       postgres (PostgreSQL 17)
                                            ▲
worker (cùng image backend) ── lịch: đồng bộ giá, tỷ giá, chỉ số ─┤
                            ── đánh giá cảnh báo cuối phiên ─────┤
                            ── sinh báo cáo định kỳ ─────────────┤
                            ── tóm tắt tin tức theo lô (AI) ─────┘
                                            │
                     ┌──────────────────────┼─────────────────────────┐
              Nhà cung cấp giá, tỷ giá,   SMTP (MailHog khi demo)   Claude API
              chỉ số, tin tức (stub/fixture                         (stub khi QA)
              khi demo)
```

**Thay đổi Compose:**
- Thêm dịch vụ `worker`, dùng chung image `backend`, lệnh chạy là trình lập lịch.
- Thêm `mailhog` trong profile `demo` để xem email cảnh báo.
- `maintenance` hiện có giữ nguyên.

**Lập lịch:** đề xuất **APScheduler** chạy trong `worker`, lưu trạng thái lượt chạy vào bảng `job_runs`. Không thêm Redis hay Celery ở v2, để giảm thành phần. Nếu cần hàng đợi, xét lại ở v2.x.

## 3. Mô hình dữ liệu

### 3.1 Bảng sửa

| Bảng | Thay đổi | Lý do |
|---|---|---|
| `portfolios` | Bỏ ràng buộc `base_currency = 'USD'`, thay bằng `base_currency IN ('USD','VND')`. Thêm `kind TEXT NOT NULL DEFAULT 'real' CHECK (kind IN ('real','paper'))`. Thêm `paper_group_id` (nullable) | E2, E8 |
| `assets` | Bỏ ràng buộc `currency = 'USD'`, thay bằng `currency IN ('USD','VND')`. `exchange` thành khoá ngoại tới `exchanges.mic`. `asset_type` thêm `'index'` (chỉ dùng cho chỉ số tham chiếu, không cho phép giao dịch). Thêm `lot_size INT` và `tick_rule_id` (nullable). Đổi unique `symbol` thành unique `(symbol, exchange)` | E1, E4 |
| `transactions` | Thêm `currency CHAR(3)`: tiền của giao dịch, bằng tiền niêm yết của mã, hoặc tiền danh mục khi là giao dịch tiền mặt. Thêm `fx_rate NUMERIC(24,8)` (nullable): tỷ giá quy đổi đã chốt khi ghi, nếu khác tiền cơ sở. Thêm `tax NUMERIC(24,8) DEFAULT 0`: thuế bán. Thêm `import_batch_id` (nullable). Thêm `source TEXT DEFAULT 'manual' CHECK (source IN ('manual','import','paper'))` | E1, E2, E3, E8 |
| `price_history` | Thêm `currency CHAR(3)`. Khoá thành `(asset_id, session_date)`, giữ như v1, vì `asset_id` đã gắn với sàn | E1 |

**Tương thích ngược:** migration gán giá trị mặc định để mọi bản ghi v1 thành `currency='USD'`, `exchange='XNYS'`, `kind='real'`, `source='manual'`, `tax=0`, `fx_rate=NULL`. Chạy fixture T03 và T18 sau migration phải cho kết quả y như v1.

### 3.2 Bảng mới

| Bảng | Cột chính | Dùng cho |
|---|---|---|
| `exchanges` | `mic` (PK). Giá trị: XNYS, XNAS, XSTC (HOSE), HSTC (HNX). UPCoM dùng tạm mã nội bộ `UPCOM`; TV3 xác minh lại mã MIC chính thức ở T24. Các cột khác: `name`, `country`, `timezone`, `currency`, `calendar_id`, `price_unit`, `default_lot_size` | E1 |
| `trading_calendars` | `calendar_id`, `session_date`, `is_half_day` | E1 (mở rộng lịch XNYS demo của v1) |
| `fee_schedules` | `id`, `exchange_mic`, `broker_code`, `buy_fee_rate`, `sell_fee_rate`, `min_fee`, `sell_tax_rate`, `effective_from` | E1 (phí theo cấu hình, không đặt cứng) |
| `fx_rates` | `(base, quote, rate_date)` PK, `rate NUMERIC(24,8)`, `source`, `is_simulated` | E2 |
| `benchmarks` | `id`, `code` (VNINDEX, VN30, SPX), `name`, `currency`, `asset_id` (trỏ tới `assets` loại `index`) | E4 |
| `import_templates` | `id`, `code`, `name`, `file_kind` (csv/xlsx), `column_map JSONB`, `date_format`, `decimal_sep`, `owner_user_id` (null = mẫu hệ thống) | E3 |
| `import_batches` | `id`, `portfolio_id`, `template_id`, `file_sha256`, `status` (preview/committed/failed), `rows_total`, `rows_ok`, `rows_error`, `errors JSONB`, `created_by`, `created_at`, `committed_at` | E3 |
| `watchlists`, `watchlist_items` | `id`, `user_id`, `name`; `(watchlist_id, asset_id)` | E7 |
| `alert_rules` | `id`, `user_id`, `portfolio_id` (nullable), `asset_id` (nullable), `kind` (weight_above, drawdown_below, price_change, missing_price, sync_failed), `threshold NUMERIC`, `window_days`, `channels TEXT[]`, `is_active`, `cooldown_hours` | E5 |
| `alert_events` | `id`, `rule_id`, `session_date`, `observed_value`, `status` (fired/sent/suppressed), `dedupe_key` UNIQUE, `created_at` | E5 (chống gửi lặp) |
| `notifications` | `id`, `user_id`, `kind`, `title`, `body`, `link`, `read_at`, `created_at` | E5, E6, E9 |
| `paper_groups` | `id`, `name`, `owner_user_id`, `join_code`, `start_cash`, `currency`, `start_date`, `end_date` | E8 |
| `paper_group_members` | `(group_id, user_id)`, `portfolio_id`, `joined_at` | E8 |
| `paper_orders` | `id`, `portfolio_id`, `asset_id`, `side`, `quantity`, `order_date`, `status` (pending/filled/rejected), `fill_session`, `fill_price`, `reject_reason`, `transaction_id` | E8 |
| `report_jobs` | `id`, `portfolio_id`, `period_kind` (month/quarter/year/custom), `period_start`, `period_end`, `format` (pdf/xlsx), `status`, `file_path`, `file_sha256`, `created_by`, `created_at` | E6 |
| `news_items` | `id`, `source`, `source_url`, `published_at`, `title`, `body_excerpt`, `symbols TEXT[]`, `language`, `is_simulated`, `content_sha256` UNIQUE | E9 |
| `ai_summaries` | `id`, `portfolio_id`, `kind` (portfolio/news), `as_of`, `facts_sha256`, `model`, `prompt_version`, `output JSONB`, `guard_status` (ok/filtered/failed), `input_tokens`, `output_tokens`, `created_by`, `created_at`; UNIQUE `(portfolio_id, kind, facts_sha256, prompt_version)` | E9 (lưu kết quả, tránh gọi lại) |
| `ai_usage` | `(user_id, usage_date)`, `calls`, `input_tokens`, `output_tokens` | E9 (hạn mức) |
| `job_runs` | `id`, `job`, `started_at`, `finished_at`, `status`, `detail JSONB` | Worker |

### 3.3 Kế hoạch migration

| Revision | Nội dung | Task |
|---|---|---|
| `0006_exchanges_currency` | `exchanges`, `trading_calendars`, `fee_schedules`, `fx_rates`; sửa ràng buộc của `portfolios`, `assets`, `transactions`, `price_history`; gán mặc định cho dữ liệu v1 | T26 |
| `0007_imports_watchlists_benchmarks` | `import_templates`, `import_batches`, `watchlists`, `watchlist_items`, `benchmarks` | T29 |
| `0008_alerts_notifications_paper` | `alert_rules`, `alert_events`, `notifications`, `paper_*`, `job_runs` | T32 |
| `0009_reports_ai` | `report_jobs`, `news_items`, `ai_summaries`, `ai_usage` | T35 |

**Mỗi migration phải có:**
- `downgrade` chạy được;
- kiểm thử nâng cấp trên DB chứa dữ liệu v1 (fixture T18);
- ghi số dòng trước và sau.

## 4. Cấu hình mới (biến môi trường, không đưa vào repo)

| Biến | Mặc định demo | Ghi chú |
|---|---|---|
| `IPRM_FX_PROVIDER` | `fixture` | `fixture` hoặc tên nhà cung cấp thật |
| `IPRM_VN_PRICE_PROVIDER` | `fixture` | Giá cổ phiếu VN |
| `IPRM_NEWS_PROVIDER` | `fixture` | Tin tức |
| `IPRM_SMTP_URL` | `smtp://mailhog:1025` | Email cảnh báo và báo cáo |
| `IPRM_TELEGRAM_BOT_TOKEN` | trống | Tuỳ chọn |
| `IPRM_AI_PROVIDER` | `stub` | `stub` hoặc `anthropic` |
| `ANTHROPIC_API_KEY` | trống | Chỉ đặt khi `IPRM_AI_PROVIDER=anthropic`. Không bao giờ gửi về frontend |
| `IPRM_AI_MODEL` | `claude-opus-5-5` | Xem tệp 04 |
| `IPRM_AI_DAILY_LIMIT` | `20` | Số lượt tóm tắt mỗi người mỗi ngày |
| `IPRM_REPORT_DIR` | `/data/reports` | Volume riêng, không phục vụ trực tiếp qua Nginx |

`gen-secrets` sinh thêm các khoá nội bộ cần thiết. README v2 hướng dẫn đặt `.env` với quyền chỉ chủ sở hữu đọc được. Bài học QAC2-F2: trên Windows/NTFS phải đặt ACL thay vì `chmod`.

## 5. Bảo mật bổ sung

- **Phân quyền:**
  - Mọi endpoint mới kiểm quyền sở hữu như v1.
  - Danh mục giấy trong nhóm: thành viên chỉ xem bảng xếp hạng (TWR, hạng), **không** xem giao dịch của người khác.
  - Chủ nhóm chỉ xem bảng xếp hạng và danh sách thành viên.
- **Tệp nhập sao kê:**
  - Giới hạn kích thước 2 MB và 5.000 dòng.
  - Chỉ chấp nhận CSV hoặc XLSX.
  - Không chạy macro. Không lưu tệp gốc sau khi xử lý xong; chỉ lưu SHA-256 và kết quả.
  - Chống CSV injection khi xuất ngược ra XLSX: thoát các ô bắt đầu bằng `=`, `+`, `-`, `@`.
- **Báo cáo:** tải về qua API có kiểm quyền và tên tệp ngẫu nhiên. Nginx không phục vụ thư mục báo cáo trực tiếp.
- **AI:**
  - Chỉ backend gọi Claude API.
  - Dữ liệu gửi đi không chứa email, tên người dùng hay mã danh mục thật.
  - Log không chứa nội dung prompt đầy đủ; chỉ lưu mã băm và số token.
  - Chi tiết ở tệp 04.
- **Giới hạn tốc độ:** áp cho nhập sao kê, tạo báo cáo và gọi AI theo người dùng, dùng cơ chế tương tự giới hạn đăng nhập v1 (`login_attempts`).
- **Kiểm bảo mật v2:** thêm khoảng 15 ca vào `kiem-tra-bao-mat`:
  - truy cập chéo các tài nguyên mới;
  - tải báo cáo của người khác;
  - nhập tệp quá cỡ;
  - CSV injection;
  - prompt injection qua tin tức;
  - vượt hạn mức AI.

## 6. Frontend

**Thư mục tính năng mới** dưới `frontend/src/features/`:
- `markets` (chọn sàn, tiền)
- `imports`
- `watchlist`
- `screener`
- `benchmark` (gộp vào dashboard)
- `alerts`
- `notifications`
- `paper`
- `reports`
- `assistant`

**Quy ước:**
- Định dạng tiền theo tiền của danh mục: VND không có số lẻ, phân tách hàng nghìn bằng dấu chấm; USD có 2 chữ số thập phân.
- Mọi số liệu ghi `as_of`, nguồn giá và nhãn **"Dữ liệu mô phỏng"** khi API trả `is_simulated=true`. Bài học F4: nhãn phải phản ánh đúng nguồn dữ liệu, không phản ánh chế độ build.
- Mỗi màn hình trợ lý AI và báo cáo có câu miễn trừ cố định (tệp 04 mục 3.5).
