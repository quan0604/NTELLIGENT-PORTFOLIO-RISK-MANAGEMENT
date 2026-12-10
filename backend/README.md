# Backend IPRM v2

FastAPI + PostgreSQL 17, SQLAlchemy 2, Alembic, uv. Mã nguồn chính ở `app/`. Tài liệu kiến trúc, hợp đồng và
vận hành v2 nằm trong `docs/hop-dong/`, `docs/tv2/` và `docs/tv3/`. README này là điểm vào cho người dựng backend.

## 1. Cấu trúc nhanh

| Đường | Vai trò |
|---|---|
| `app/api/v1/` | Tuyến HTTP theo lịch sử E1–E9 (markets, imports, benchmarks, alerts, reports, watchlists, paper, assistant, …) |
| `app/services/` | Nghiệp vụ: analytics, portfolio, reports, assistant, ai_guard, imports, alerts, paper, auth |
| `app/analytics/` | Engine thuần: định giá, hiệu suất, rủi ro, phân bổ, phí/thuế, đa tiền tệ |
| `app/market_data/` | Catalog, lịch sàn, tỷ giá, importer CSV, adapter Twelve Data (có stub) |
| `app/worker.py`, `app/cli.py`, `app/maintenance.py` | Worker báo cáo/tin, lệnh CLI (seed, run-job), dọn phiên |
| `migrations/versions/` | 0001…0009 (`0009_reports_ai`: report_jobs, news_items, ai_summaries, ai_usage) |
| `tests/` | Pytest; ca cần DB đánh dấu `@pytest.mark.postgres` và cần `DATABASE_URL_TEST` |

## 2. Dựng stack (compose)

Stack đóng gói ở `deploy/` (PostgreSQL, migrate, backend, maintenance, worker, frontend, edge Nginx HTTPS).
Cách dựng đầy đủ, cổng publish và đo thời gian tới healthy: xem `README.md` gốc mục 2.

Bản rút gọn:

```sh
cd deploy
sh gen-secrets.sh                                   # tạo .env (SECRET_KEY, POSTGRES_PASSWORD)
docker compose -f compose.yaml build
docker compose -f compose.yaml up -d --wait         # 5 dịch vụ healthy, migrate exited 0
ADMIN_PASSWORD='...' sh demo-seed.sh admin@example.com
```

- Chỉ `edge` publish cổng (mặc định `127.0.0.1:8080` chuyển hướng, `127.0.0.1:8443` HTTPS).
- Chạy song song nhiều bản: thêm `-p <project>` cho mọi lệnh `docker compose`, đặt `EDGE_HTTP_PORT`,
  `EDGE_HTTPS_PORT`, `IPRM_API_SUBNET`, `ALLOWED_ORIGINS` khác nhau trong `deploy/.env` để tách cổng/mạng.
- Ảnh này dùng cho lần kiểm V2B5: `deploy/compose.v2b5.yaml` chỉ đổi tag image sang `iprm-v2b5-*` để không ghi
  đè tag của project khác; dùng cùng `-f compose.yaml -f compose.v2b5.yaml`.

Kiểm cục bộ không cần stack: `uv run --locked pytest` (ca `postgres` bị skip nếu thiếu `DATABASE_URL_TEST`).

## 3. Cấu hình chính (biến môi trường)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SECRET_KEY` | (bắt buộc) | Ký phiên + CSRF; container từ chối giá trị mẫu |
| `DATABASE_URL` | compose đặt sẵn | `postgresql+psycopg://...` |
| `WEB_CONCURRENCY` | `2` | Số tiến trình uvicorn |
| `IPRM_AI_PROVIDER` | `stub` | `stub` (không gọi mạng) hoặc `anthropic` |
| `IPRM_AI_MODEL` | `claude-opus-5-5` | Model khi provider=anthropic |
| `ANTHROPIC_API_KEY` | (trống) | **Chỉ qua biến môi trường**; không commit, không log |
| `IPRM_AI_DAILY_LIMIT` | `20` | Hạn mức lượt gọi/người/ngày (429 khi vượt) |
| `IPRM_REPORT_DIR` | `/data/reports` | Volume backend đọc (`:ro`), worker ghi |
| `IPRM_SMTP_URL` | (trống) | Ví dụ `smtp://mailpit:1025`; trống thì không gửi email (thông báo in-app vẫn ghi) |
| `IPRM_SMTP_FROM` | `iprm-demo@localhost` | Địa chỉ gửi |

## 4. Worker và hộp thư thử

Service `worker` (xem `deploy/compose.yaml`) chạy các job idempotent theo hai nhịp:

- `build-reports` mỗi `WORKER_REPORT_INTERVAL` giây (mặc định 10): lấy `report_jobs` trạng thái `queued`, tạo tệp
  PDF/XLSX vào volume `iprm_reports`, ghi `file_sha256`, `file_size`; chạy lại không sinh trùng. Lượt không có báo
  cáo queued không ghi dòng `job_runs`.
- `summarize-news`, `match-paper-orders`, `evaluate-alerts`: tối đa mỗi 300 giây một lần. `summarize-news` gom
  `news_items` chưa xử lý, gọi nhà cung cấp theo lô, lưu `summary_text` đã qua G1/G2/G3.

Bắt email cục bộ bằng Mailpit (không có trong compose mặc định): thêm tệp chồng
`deploy/compose.mail.yaml` khi dựng stack. Tệp này đặt `IPRM_SMTP_URL=smtp://mailpit:1025` cho backend và worker,
giao diện web chỉ mở trên `127.0.0.1`.

```
docker compose -f compose.yaml -f compose.mail.yaml up -d --wait
```

Backend gửi qua SMTP không xác thực; SMTP có xác thực chưa được hỗ trợ (xem `app/core/config.py`).

Chạy tay một job: `python -m app.worker --once --job build-reports` (hoặc `--job summarize-news`).

## 5. Báo cáo (report)

- `POST /api/v1/portfolios/{id}/reports` chỉ xếp hàng `202`; **worker** là bên ghi tệp; backend chỉ đọc volume.
- Tải tệp: `GET …/reports/{job_id}/download` trả PDF/XLSX khi `status=done`, có `file_sha256`; kiểm toàn vẹn,
  trả `404 report_not_ready` trước khi xong, `409 integrity_error` nếu tệp bị sửa.
- Xuất XLSX chống **formula injection**: chuỗi bắt đầu bằng `= + - @` được lưu là văn bản (tiền tố nháy đơn) để
  dữ liệu người dùng không thành công thức khi mở tệp.

## 6. Trợ lý AI (E9)

- Bật mặc định **tắt**; người dùng bật ở `PATCH /api/v1/profile` (`assistant_enabled`). Chưa bật → `403 assistant_disabled`.
- `POST …/assistant/summary` dựng **facts pack** từ chính dịch vụ phân tích (không gửi PII), băm `facts_sha256`
  làm khóa cache; bản `ok/filtered` cùng khóa được trả lại, **không** tốn hạn mức.
- Hạn mức đặt chỗ nguyên tử trong `ai_usage`; vượt `IPRM_AI_DAILY_LIMIT` → `429 ai_quota_exceeded`.
- Lỗi/ từ chối/ hết thời gian nhà cung cấp → `503 ai_unavailable`; đầu ra sai schema hoặc vi phạm guard sau một lần
  thử lại → `422 ai_output_rejected` (không lưu).
- `ai_guard` là chốt chặn thuần hàm: **G1** khuyến nghị (gồm khuyến nghị ngầm và mệnh lệnh mua/bán trực tiếp —
  G1-GAP-01), **G2** mọi số phải có nguồn trong `fact_ids`, **G3** chỉ dẫn tiêm lệnh. Câu vi phạm bị loại theo câu.
- **Lượt Anthropic thật chỉ xét sau khi G1-GAP-01 đạt QA chéo và Chủ dự án cấp khóa qua biến môi trường, duyệt chi
  phí.** CI/QA/phát triển dùng `stub`/mock.

## 7. Giới hạn đã biết

- **Upload** (nhập sao kê): tệp ≤ 2 MB và ≤ 5.000 dòng ở ứng dụng (`413 file_too_large`, tính vào quota); Nginx
  chặn thân > 3 MB ở đúng tuyến `POST /imports` (`413 payload_too_large`); toàn cổng HTTPS chặn thân > 64 KB.
- **Quota nhập**: 20 lần tải lên / 10 phút / người dùng (`429 rate_limited`, có `Retry-After`).
- **AI**: 20 lượt / người / ngày; cache theo `facts_sha256`; dữ liệu tin chỉ nhận nguồn `fixture`/`demo-news`.
- **Hiệu năng cache AI**: mỗi lượt summary vẫn dựng facts pack trước khi tra cache (cần cho khóa `facts_sha256`),
  nên kể cả trúng cache vẫn tốn chi phí analytics; đây là biên đã biết khi đo tải O-1.
- **Log**: lỗi DB/nhà cung cấp không in traceback/bí mật; khóa API chỉ đọc phía server, không vào log (xem
  `tests/test_log_hygiene.py`).
- **Phiên bản DB**: schema hiện ở `0009_reports_ai`; V2B5 không thêm migration mới.