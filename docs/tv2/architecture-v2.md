# Kiến trúc IPRM v2 · Chốt T23

**Nền:** `f72e384741c9ee42bb153a47376990457fc70141` (sau PR #37). **Phạm vi:** khung v2, không thay mã nghiệp vụ v1.

## 1. Sơ đồ thành phần

```mermaid
flowchart LR
  B[Trình duyệt] -->|HTTPS| E[edge · Nginx]
  E --> F[frontend · React tĩnh]
  E -->|/api| A[backend · FastAPI]
  A --> D[(PostgreSQL 17)]
  W[worker · APScheduler<br/>dùng chung image backend] --> D
  A --> P[Provider interfaces<br/>giá · FX · chỉ số · tin]
  W --> P
  W --> M[SMTP / MailHog<br/>profile demo]
  A --> M
  W --> AI[AI provider<br/>stub hoặc Claude]
  A --> AI
```

| Thành phần | Trách nhiệm | Ghi chú T23 |
|---|---|---|
| `edge` | TLS, chặn `/docs`, giới hạn tần suất | Không đổi |
| `frontend` | React/TypeScript, gọi `/api/v1` | Chưa thêm màn hình v2 |
| `backend` | API, service, engine thuần, quyền/CSRF/idempotency | Thêm module theo kế hoạch 01 |
| `worker` | Lịch đồng bộ, cảnh báo, báo cáo, tóm tắt tin | Khung APScheduler + CLI một lượt |
| `postgres` | Dữ liệu giao dịch, giá, FX, job_runs | Migration 0006–0009 |
| `mailhog` | Nhận email demo | Profile `demo`, không bật mặc định |
| Provider | Giá/FX/chỉ số/tin/AI | Luôn có stub/fixture |

**Nguyên tắc:** modular monolith; engine thuần trong `analytics/`; worker dùng lại image backend; mọi provider đi qua interface; đồng hồ lấy từ `core/clock.py`.

## 2. Luồng chính v2

1. API xác thực cookie + CSRF; mọi truy vấn danh mục kiểm ownership (404 nếu không thuộc).
2. Ghi giao dịch/tiền tệ đi qua service, giữ sổ chỉ ghi thêm và `Idempotency-Key`.
3. Worker chạy lịch hoặc CLI một lượt, ghi `job_runs`; không phụ thuộc giờ thật khi QA.
4. Dữ liệu ngoài (giá, FX, chỉ số, tin) lấy qua provider; demo dùng fixture/stub, có nhãn `is_simulated`.
5. AI chỉ nhận facts pack đã tính; không tự tính, không ghi, không khuyến nghị.

## 3. Kế hoạch migration

| Revision | Nội dung | Task | Điều kiện |
|---|---|---|---|
| `0006_exchanges_currency` | `exchanges`, `trading_calendars`, `fee_schedules`, `fx_rates`; sửa `portfolios`, `assets`, `transactions`, `price_history` | T26 | Backfill v1 → USD/XNYS; downgrade được |
| `0007_imports_watchlists_benchmarks` | `import_templates`, `import_batches`, `watchlists`, `watchlist_items`, `benchmarks` | T29 | FK tới `users`, `portfolios`, `assets` |
| `0008_alerts_notifications_paper` | `alert_rules`, `alert_events`, `notifications`, `paper_*`, **`job_runs`** | T32 | `job_runs` thuộc T32, không tạo ở T23 |
| `0009_reports_ai` | `report_jobs`, `news_items`, `ai_summaries`, `ai_usage` | T35 | FK tới `users`, `portfolios` |

Thứ tự: `0006` → `0007` → `0008` → `0009`. Mỗi revision có `downgrade`, kiểm trên DB chứa dữ liệu v1 (fixture T18) và ghi số dòng trước/sau.

**T23 và `job_runs`:** không thêm migration sản phẩm. Worker/CLI tạo schema QA riêng (mặc định `qa`) và bảng `qa.job_runs` bằng `ensure_job_runs()` để smoke test. T32 chuyển định nghĩa sang `0008`; T23 chỉ giữ khung và ghi rõ đây là bảng QA.

## 4. Tương thích v1

- Danh mục USD/XNYS v1 giữ nguyên số liệu; fixture T03/T18 và `demo-flow` 67/67 là hồi quy bắt buộc.
- Migration gán mặc định: `currency='USD'`, `exchange='XNYS'`, `kind='real'`, `source='manual'`, `tax=0`, `fx_rate=NULL`.
- `holdings.cash` vẫn là **chuỗi Decimal**; thêm `cash_by_currency` và `cash_total_base` (D-V2-01/T23-F01).
- Client v1 tạo danh mục không gửi `base_currency`: giữ hành vi cũ cho danh mục USD; tài khoản mới mặc định VND theo D-V2-01, nhưng danh mục v1 hiện hữu vẫn USD. Quy tắc chi tiết ở ERD mục 5.
- Decimal: số lượng 6, giá 4, tiền 2; VND 0 chữ số thập phân; `ROUND_HALF_UP` một lần tại biên API.

## 5. Bảo mật và vận hành

- Giữ cookie HttpOnly, CSRF cho mọi ghi, idempotency, ownership, mã lỗi v1.
- Trợ lý AI **mặc định tắt**; bật/tắt qua `PATCH /profile` (`assistant_enabled`, `assistant_enabled_at`); endpoint AI trả 403 `assistant_disabled` khi chưa bật.
- Worker không mở cổng; chỉ đọc/ghi DB và provider.
- MailHog chỉ trong profile demo; không dùng SMTP thật khi chưa có cấu hình.
- Bí mật trong `.env`, không vào repo/log/ảnh; Windows dùng ACL cho `.env`.
- CI chạy backend, frontend, kiểm mẫu và FX-0 trên mỗi PR; chưa có run GitHub cho tới khi được push.
