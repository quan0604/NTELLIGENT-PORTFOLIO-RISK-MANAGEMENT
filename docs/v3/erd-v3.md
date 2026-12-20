# ERD V3 · mốc schema 0021

Dựa trên metadata `backend/app/db/models.py` và migration đến `0021_password_reset_tokens`; cần QA đối chiếu PostgreSQL thực trên môi trường nghiệm thu. Bảng `alembic_version` do Alembic quản lý.

| Bảng | Khóa chính (PK) | Khóa ngoại (FK) |
|---|---|---|
| `ai_summaries` | id | created_by → users.id, portfolio_id → portfolios.id |
| `ai_usage` | user_id, usage_date | user_id → users.id |
| `alert_events` | id | rule_id → alert_rules.id |
| `alert_rules` | id | asset_id → assets.id, portfolio_id → portfolios.id, user_id → users.id |
| `assets` | id | exchange → exchanges.mic |
| `audit_logs` | id | actor_user_id → users.id |
| `benchmarks` | id | asset_id → assets.id |
| `candles` | instrument_id, interval, open_time, source | instrument_id → instruments.id |
| `chart_drawings` | user_id, instrument_id | instrument_id → instruments.id, user_id → users.id |
| `economic_events` | id | — |
| `exchanges` | mic | — |
| `fee_schedules` | id | exchange_mic → exchanges.mic |
| `feed_status` | id | — |
| `fx_rates` | base, quote, rate_date | — |
| `import_batches` | id | created_by → users.id, portfolio_id → portfolios.id, template_id → import_templates.id |
| `import_templates` | id | owner_user_id → users.id |
| `instrument_flags` | user_id, instrument_id | instrument_id → instruments.id, user_id → users.id |
| `instruments` | id | asset_id → assets.id |
| `job_runs` | id | — |
| `live_quotes` | instrument_id | instrument_id → instruments.id |
| `login_attempts` | key_hash | — |
| `news_items` | id | — |
| `notifications` | id | user_id → users.id |
| `paper_group_members` | group_id, user_id | group_id → paper_groups.id, portfolio_id → portfolios.id, user_id → users.id |
| `paper_groups` | id | owner_user_id → users.id |
| `paper_orders` | id | asset_id → assets.id, portfolio_id → portfolios.id, transaction_id → transactions.id |
| `password_reset_tokens` | id | user_id → users.id |
| `portfolios` | id | paper_group_id → paper_groups.id, user_id → users.id |
| `price_alerts` | id | instrument_id → instruments.id, user_id → users.id |
| `price_history` | id | asset_id → assets.id, sync_run_id → price_sync_runs.id |
| `price_rule_sets` | id | exchange_mic → exchanges.mic |
| `price_sync_runs` | id | triggered_by → users.id |
| `price_tick_bands` | id | rule_set_id → price_rule_sets.id |
| `report_jobs` | id | created_by → users.id, portfolio_id → portfolios.id |
| `risk_profiles` | user_id | user_id → users.id |
| `sessions` | id | user_id → users.id |
| `trading_calendars` | calendar_id, session_date | — |
| `transactions` | id | asset_id → assets.id, created_by → users.id, import_batch_id → import_batches.id, portfolio_id → portfolios.id |
| `user_scripts` | id | user_id → users.id |
| `users` | id | — |
| `watchlist_items` | watchlist_id, asset_id | asset_id → assets.id, watchlist_id → watchlists.id |
| `watchlists` | id | user_id → users.id |

Các migration V3: `0018_chart_drawings`, `0019_user_prefs`, `0020_user_scripts`, `0021_password_reset_tokens`. **Đã xác minh trên PostgreSQL 17 đích `iprm-f12-ngrok-oauth` ngày 20/12/2026:** `alembic_version = 0021_password_reset_tokens`, đủ **42/42 bảng** khớp tuyệt đối với bảng trên (`missing_in_erd=[]`, `extra_in_erd=[]`), `password_reset_tokens` có đủ `PRIMARY KEY (password_reset_tokens_pkey)` và `FOREIGN KEY (password_reset_tokens_user_id_fkey)`.

SQL kiểm tra chỉ đọc (không xuất dữ liệu người dùng):
```sql
SELECT version_num FROM alembic_version;
SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;
SELECT tc.table_name, tc.constraint_type, tc.constraint_name FROM information_schema.table_constraints tc WHERE tc.table_schema = 'public' AND tc.constraint_type IN ('PRIMARY KEY','FOREIGN KEY') ORDER BY 1,2,3;
```
