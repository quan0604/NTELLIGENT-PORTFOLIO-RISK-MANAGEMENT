# Bàn giao ghép T06 lên nền T08 · Lưu trữ giá trên chuỗi migration T08

| Mục | Chi tiết |
|---|---|
| Nhánh | `tv2/t06-tich-hop` (local, chưa push, chưa mở PR) |
| SHA T06 nguồn | `ea6844e3492cca0cbfdb93f95400c383ca948d76` (đã nghiệm thu, sửa F1, F2) |
| SHA nền T08 | `7269b4a97f1b3d06c4e0f0ba00d254e84edfb9f3` (đã retest) |
| SHA ghép | Commit merge trên `tv2/t06-tich-hop`, ghi trong báo cáo bàn giao |
| Trạng thái | Ghép xong. Kiểm thử PostgreSQL đạt 661 ca. Chờ TV1 kiểm tra lại API, TV3 xác nhận T07 trên bản ghép. |

## 1. Chuỗi migration

| Revision | File | Bảng | Nguồn |
|---|---|---|---|
| 0001 | `backend/migrations/versions/0001_auth_portfolio_audit.py` | `users`, `sessions`, `risk_profiles`, `portfolios`, `audit_logs` | T05 |
| 0002 | `backend/migrations/versions/0002_transactions.py` | `assets`, `transactions` | T08, đã công bố, giữ nguyên |
| 0003 | `backend/migrations/versions/0003_market_data.py` | `price_sync_runs`, `price_history` | T06, `down_revision = "0002"` |

Head duy nhất là `0003`. Migration `0002` của T08 không bị sửa. Bảng `assets` có `sector` nullable và ràng buộc `ck_assets_currency` (`currency = 'USD'`), đúng như F1 và F2 của QA T06 yêu cầu.

Kiểm tra head:

```bash
cd backend
uv run --locked alembic heads
```

Kết quả: `0003 (head)`.

## 2. Hai đường nâng cấp đã kiểm trên PostgreSQL 17

| Đường | Cơ sở dữ liệu | Kết quả |
|---|---|---|
| Từ DB sạch | `iprm_t06t08_clean` | `upgrade head` chạy qua 0001, 0002, 0003. Head là 0003. |
| Từ DB đã chạy T08 `0002` có giao dịch | `iprm_t06t08_upgrade` | DB được dựng bằng mã T08 (`7269b4a`) ở revision 0002, nạp 6 mã và 3 giao dịch. Nâng cấp bằng mã ghép lên 0003: còn 3 giao dịch, còn 6 mã, `SPY` có `sector` NULL, `EUR` bị `ck_assets_currency` từ chối, có bảng `price_sync_runs` và `price_history`. |

## 3. Nạp danh mục và giá

Thứ tự bắt buộc: migration, rồi `seed-assets`, rồi `import-prices`. Chạy từ thư mục `backend/`.

```bash
PYTHONUTF8=1 DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/iprm" uv run --locked alembic upgrade head
PYTHONUTF8=1 DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/iprm" uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
PYTHONUTF8=1 DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/iprm" uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
```

Quy tắc cho danh mục:

- `seed-assets` là nguồn chuẩn của bảng `assets`. Tệp JSON có khóa `assets[]` với `symbol`, `name`, `asset_type` (`stock`, `etf`, `gold_etf`), `sector` (chuỗi hoặc `null`), `currency` (`USD`), `exchange`.
- `seed-assets` idempotent: chạy lại không tạo bản ghi trùng.
- `import-prices` chỉ thêm mã còn thiếu vào `assets` và không ghi đè metadata của mã đã có. Lý do: danh mục demo của T06 ghi `SPY` là "Broad Market", còn danh mục T08 để `SPY` sector NULL. Trước khi sửa, `import-prices` làm mất sector NULL của `SPY`.

**Lưu ý Windows.** Trên console cp1252, lệnh `app.cli` in tiếng Việt có thể dừng với `UnicodeEncodeError`. Luôn đặt `PYTHONUTF8=1`. Lệnh idempotent, chạy lại an toàn.

## 4. Kiểm thử

| Lệnh | Kết quả |
|---|---|
| `DATABASE_URL_TEST="postgresql+psycopg://…@127.0.0.1:5433/iprm_test" uv run --locked pytest -q` (toàn bộ) | `661 passed, 21 warnings in 210.77s` |
| Ca mới | `test_price_import_keeps_seeded_asset_metadata` (import không ghi đè SPY), `test_assets_missing_sector_is_json_null` (`GET /api/v1/assets` trả `sector: null` cho SPY, `DEMO` giữ ngành) |
| Ca T06 sửa theo F1, F2 | `test_database_rejects_non_usd_currency_even_outside_orm`, `test_catalog_null_sector_is_stored_as_sql_null_not_string` đạt |

Chưa chạy: `ruff` và `mypy`. Dự án không khai báo cấu hình hai công cụ này và `.venv` không có chúng.

## 5. Việc còn lại

- Chưa push, chưa mở PR. Không có yêu cầu nào về việc này.
- TV1 kiểm tra lại `GET /api/v1/assets` trên bản ghép.
- TV3 xác nhận T07 trên bản ghép.
