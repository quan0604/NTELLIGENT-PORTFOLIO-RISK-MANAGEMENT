# ERD và kế hoạch migration IPRM v2 · Chốt T23

**Nền:** `f72e384741c9ee42bb153a47376990457fc70141`. Tài liệu này chốt ERD v2 và thứ tự migration; mã migration sản phẩm thuộc T26/T29/T32/T35.

## 1. ERD mức khái niệm

```mermaid
erDiagram
  users ||--o{ portfolios : owns
  users ||--o{ watchlists : owns
  users ||--o{ alert_rules : owns
  users ||--o{ notifications : receives
  users ||--o{ ai_usage : consumes
  portfolios ||--o{ transactions : contains
  portfolios ||--o{ import_batches : imports
  portfolios ||--o{ alert_rules : scopes
  portfolios ||--o{ report_jobs : reports
  portfolios ||--o{ ai_summaries : summarizes
  portfolios ||--o{ paper_orders : places
  assets ||--o{ transactions : referenced
  assets ||--o{ price_history : prices
  assets ||--o{ watchlist_items : watched
  assets ||--o{ alert_rules : targets
  assets ||--o{ paper_orders : orders
  exchanges ||--o{ assets : lists
  exchanges ||--o{ fee_schedules : fees
  exchanges ||--o{ trading_calendars : calendar
  benchmarks ||--|| assets : index_asset
  import_templates ||--o{ import_batches : uses
  import_batches ||--o{ transactions : produces
  alert_rules ||--o{ alert_events : fires
  paper_groups ||--o{ paper_group_members : has
  paper_groups ||--o{ paper_orders : hosts
  paper_orders ||--o| transactions : fills
  job_runs }o--|| job_runs : audit
```

## 2. Bảng sửa và bảng mới

### 2.1 Bảng sửa

| Bảng | Cột / ràng buộc v2 | PK / FK / unique / null / default |
|---|---|---|
| `portfolios` | `base_currency` (`USD`/`VND`), `kind` (`real`/`paper`), `paper_group_id` | PK `id`; FK `user_id`; `base_currency` NOT NULL DEFAULT `'USD'` cho v1, `kind` NOT NULL DEFAULT `'real'`; `paper_group_id` nullable FK |
| `users` | `assistant_enabled`, `assistant_enabled_at` | `assistant_enabled` NOT NULL DEFAULT false; `assistant_enabled_at` nullable; T23 chỉ chốt hợp đồng, migration ở T34/T35 |
| `assets` | `exchange` → `exchanges.mic`; `currency` (`USD`/`VND`); `asset_type` thêm `index`; `lot_size`; `tick_rule_id` | PK `id`; FK `exchange`; unique `(symbol, exchange)` thay unique `symbol`; `lot_size` nullable; `tick_rule_id` nullable |
| `transactions` | `currency`; `fx_rate`; `tax`; `import_batch_id`; `source` | PK `id`; FK `portfolio_id`, `asset_id` nullable; unique `(portfolio_id, sequence)`; `currency` NOT NULL DEFAULT `'USD'`; `tax` NOT NULL DEFAULT 0; `source` DEFAULT `'manual'`; `fx_rate`/`import_batch_id` nullable |
| `price_history` | `currency` | PK `id`; FK `asset_id`; unique `(asset_id, session_date)`; `currency` NOT NULL DEFAULT `'USD'` |

### 2.2 Bảng mới

| Bảng | Cột chính | Ràng buộc chính |
|---|---|---|
| `exchanges` | `mic`, `name`, `country`, `timezone`, `currency`, `calendar_id`, `price_unit`, `default_lot_size` | PK `mic`; `currency` NOT NULL; `default_lot_size` default 1 |
| `trading_calendars` | `calendar_id`, `session_date`, `is_half_day` | PK `(calendar_id, session_date)`; `is_half_day` default false |
| `fee_schedules` | `id`, `exchange_mic`, `broker_code`, `buy_fee_rate`, `sell_fee_rate`, `min_fee`, `sell_tax_rate`, `effective_from` | PK `id`; FK `exchange_mic`; unique `(exchange_mic, broker_code, effective_from)`; rates NOT NULL |
| `fx_rates` | `base`, `quote`, `rate_date`, `rate`, `source`, `is_simulated` | PK `(base, quote, rate_date)`; `rate` NUMERIC(24,8) NOT NULL; `is_simulated` default true cho fixture |
| `benchmarks` | `id`, `code`, `name`, `currency`, `asset_id` | PK `id`; unique `code`; FK `asset_id` → `assets` loại `index` |
| `import_templates` | `id`, `code`, `name`, `file_kind`, `column_map`, `date_format`, `decimal_sep`, `owner_user_id` | PK `id`; unique `code`; `owner_user_id` nullable (mẫu hệ thống); `column_map` JSONB |
| `import_batches` | `id`, `portfolio_id`, `template_id`, `file_sha256`, `status`, `rows_total`, `rows_ok`, `rows_error`, `errors`, `created_by`, `created_at`, `committed_at` | PK `id`; FK `portfolio_id`, `template_id`, `created_by`; `status` preview/committed/failed; `errors` JSONB |
| `watchlists` / `watchlist_items` | `id`, `user_id`, `name`; `(watchlist_id, asset_id)` | PK; FK; unique `(watchlist_id, asset_id)` |
| `alert_rules` | `id`, `user_id`, `portfolio_id`, `asset_id`, `kind`, `threshold`, `window_days`, `channels`, `is_active`, `cooldown_hours` | PK; FKs nullable theo phạm vi; `channels` TEXT[]; `kind` enum 5 giá trị; `is_active` default true |
| `alert_events` | `id`, `rule_id`, `session_date`, `observed_value`, `status`, `dedupe_key`, `created_at` | PK; FK `rule_id`; unique `dedupe_key`; `status` fired/sent/suppressed |
| `notifications` | `id`, `user_id`, `kind`, `title`, `body`, `link`, `read_at`, `created_at` | PK; FK `user_id`; `read_at` nullable |
| `paper_groups` | `id`, `name`, `owner_user_id`, `join_code`, `start_cash`, `currency`, `start_date`, `end_date` | PK; FK `owner_user_id`; unique `join_code`; `start_cash` NUMERIC(24,8) |
| `paper_group_members` | `(group_id, user_id)`, `portfolio_id`, `joined_at` | PK `(group_id, user_id)`; FK; unique `portfolio_id` |
| `paper_orders` | `id`, `portfolio_id`, `asset_id`, `side`, `quantity`, `order_date`, `status`, `fill_session`, `fill_price`, `reject_reason`, `transaction_id` | PK; FKs; `status` pending/filled/rejected; `transaction_id` nullable unique |
| `report_jobs` | `id`, `portfolio_id`, `period_kind`, `period_start`, `period_end`, `format`, `status`, `file_path`, `file_sha256`, `created_by`, `created_at` | PK; FKs; `format` pdf/xlsx; `file_sha256` nullable khi chưa xong |
| `news_items` | `id`, `source`, `source_url`, `published_at`, `title`, `body_excerpt`, `symbols`, `language`, `is_simulated`, `content_sha256` | PK; unique `content_sha256`; `symbols` TEXT[] |
| `ai_summaries` | `id`, `portfolio_id`, `kind`, `as_of`, `facts_sha256`, `model`, `prompt_version`, `output`, `guard_status`, `input_tokens`, `output_tokens`, `created_by`, `created_at` | PK; FKs; unique `(portfolio_id, kind, facts_sha256, prompt_version)`; `output` JSONB |
| `ai_usage` | `(user_id, usage_date)`, `calls`, `input_tokens`, `output_tokens` | PK `(user_id, usage_date)`; FK `user_id`; counters default 0 |
| `job_runs` | `id`, `job`, `as_of`, `started_at`, `finished_at`, `status`, `detail` | PK `id`; `status` running/success/failed; `detail` JSONB; **thuộc 0008/T32** |

## 3. Kế hoạch migration 0006–0009

| Revision | Thứ tự và FK | Backfill / kiểm dữ liệu v1 | Downgrade | Ảnh hưởng dữ liệu mới |
|---|---|---|---|---|
| `0006_exchanges_currency` | Tạo `exchanges` trước `assets`; `trading_calendars`, `fee_schedules`, `fx_rates` độc lập; sửa cột bảng cũ sau khi có bảng đích | Gán `currency='USD'`, `exchange='XNYS'`, `kind='real'`, `source='manual'`, `tax=0`; đếm `portfolios/assets/transactions/price_history` trước/sau; chạy T03/T18 | Bỏ FK/cột mới, khôi phục constraint USD; chỉ downgrade khi không có dữ liệu VND/FX mới | Thêm bảng/cột; dữ liệu v1 giữ nguyên |
| `0007_imports_watchlists_benchmarks` | FK `import_templates` → `users`; `import_batches` → `portfolios/templates/users`; `watchlists` → `users`; `benchmarks` → `assets` | Không backfill; kiểm bảng rỗng và FK | Drop theo thứ tự con → cha | Bảng mới, không đổi v1 |
| `0008_alerts_notifications_paper` | FK `alert_rules` → `users/portfolios/assets`; `alert_events` → `alert_rules`; `notifications` → `users`; `paper_*` → `users/portfolios/assets`; `job_runs` độc lập | Không backfill; `job_runs` chỉ dùng worker | Drop con → cha; `job_runs` drop cuối | Bảng mới; worker bắt đầu ghi |
| `0009_reports_ai` | FK `report_jobs` → `portfolios/users`; `ai_summaries` → `portfolios/users`; `ai_usage` → `users` | Không backfill; kiểm rỗng | Drop con → cha | Bảng mới, không đổi v1 |

**Quy tắc chung:** mỗi revision có `downgrade` chạy được; kiểm trên DB chứa dữ liệu v1 (fixture T18) và ghi số dòng trước/sau. Không thêm FK chéo revision trước khi bảng đích tồn tại.

**`job_runs` và T23:** bảng sản phẩm thuộc `0008` (T32). T23 dùng schema QA `qa` và bảng `qa.job_runs` do worker tạo bằng `ensure_job_runs()`; không thêm migration sản phẩm, không đụng `tj_postgres` cổng 5432.

## 4. Bảo toàn dữ liệu USD/XNYS v1

1. Trước migration: sao lưu/đếm số dòng các bảng v1.
2. `0006` chỉ thêm bảng/cột và nới constraint; mọi bản ghi cũ nhận mặc định USD/XNYS/real/manual.
3. Sau migration: chạy fixture T03/T18, `demo-flow` 67/67; so số liệu NAV/TWR/MDD/weights với v1.0.
4. Downgrade chỉ khi không có dữ liệu VND/FX mới; nếu có, phải export trước và ghi rõ dữ liệu mất.

## 5. D-V2-01 và `base_currency` khi client cũ tạo danh mục

| Tình huống | Hành vi |
|---|---|
| Tài khoản mới, tạo danh mục không gửi `base_currency` | Mặc định **VND** theo D-V2-01 |
| Tài khoản đã có danh mục v1 (USD/XNYS), tạo danh mục mới không gửi `base_currency` | Giữ **USD** để không đổi hành vi client v1; ghi rõ trong tài liệu API |
| Client v1 tạo danh mục USD, gửi `base_currency` thiếu/không hợp lệ | 422 `validation_error`; không tự đoán |
| Danh mục đã có giao dịch | Không cho đổi `base_currency`; 409/422 theo hợp đồng |
| `holdings.cash` | Giữ **chuỗi Decimal** cho client v1; thêm `cash_by_currency` và `cash_total_base` |

Các trường hợp trên là đề xuất T23; DO/Leader chốt trước khi khóa hợp đồng.
