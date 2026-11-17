# Bàn giao T06 tích hợp · Lưu trữ giá lịch sử trên PostgreSQL

| Mục | Chi tiết |
|---|---|
| Task | T06 tích hợp phía TV2 (lớp lưu trữ cho bộ nhập CSV của TV3) |
| Nhánh | `tv2/t06-tich-hop` (local, chưa push, chưa mở PR) |
| SHA nền (T05) | `76fd444c1ca7b2c4fd4b298da1a124ad79913a01`, có migration 0001 và kết quả QA vòng 4 |
| SHA nền (T02 ERD) | `0d4c9dd5df7af779318e85e6405bcff4dffbb46a`, nguồn ERD `assets`, `price_history`, `price_sync_runs` |
| SHA bộ nhập gốc (TV3) | `05dbcd110f87f5e84ee30b73797937eb684b863a` (nhánh `tv3/t06-du-lieu-gia-lich-su`) |
| SHA sau cherry-pick | `48b0b99` (cùng nội dung, khác SHA vì nằm trên nền T05) |
| SHA ứng viên tích hợp | `581380b` (commit test cuối); lưu trữ ở `a1c5f34`. Bản bàn giao này là commit sau `581380b`. |
| Trạng thái | **Chờ QA TESTER độc lập trên SHA tích hợp.** Đây là tự đánh giá của người làm, không phải nghiệm thu. |

## 1. Nền và phạm vi

- Bộ nhập (`backend/app/market_data/`) và bộ kiểm thử của TV3 nằm trên nhánh TV3, không nằm trên nhánh T05. Tích hợp này đưa bộ nhập lên nền migration của TV2 bằng cherry-pick nguyên commit `05dbcd1`. Nội dung TV3 không đổi.
- Không đổi `docs/hop-dong/openapi.yaml`: T06 chưa có endpoint HTTP.
- Không đổi `docs/tv2/erd.md`. Mục 6 liệt kê các điểm cài đặt khác ERD cần đồng bộ trước khi nghiệm thu.

## 2. Cách lưu trữ

| Thành phần | Vị trí | Vai trò |
|---|---|---|
| Migration 0003 | `backend/migrations/versions/0003_market_data.py` | Tạo `price_sync_runs`, `price_history` trên nền `0002_transactions` (T08, tạo `assets`). Downgrade được. Xem `ban-giao-ghep-t06-t08.md`. |
| Mô hình | `backend/app/db/models.py` (`Asset`, `PriceSyncRun`, `PriceHistory`) | Khớp migration. Test `compare_metadata` kiểm tra. |
| Kho | `backend/app/market_data/sql_repository.py` (`SqlPriceHistoryRepository`) | Ánh xạ `symbol -> asset_id`, upsert theo `(asset_id, session_date)`, đếm inserted/updated/unchanged. |
| Dịch vụ | `backend/app/market_data/service.py` (`run_csv_import`, `ensure_catalog_assets`) | Ghi lượt nhập và lô giá trong một giao dịch. |
| CLI | `backend/app/cli.py`, lệnh `import-prices` | Dùng `DATABASE_URL`. Mã thoát: 0 success, 1 partial hoặc failed, 2 cấu hình, 3 lỗi ghi. |

Ràng buộc PostgreSQL thực thi:

- `uq_price_history_asset_session`: khóa duy nhất `(asset_id, session_date)`.
- `close NUMERIC(24,8)`, `CHECK (close > 0)`.
- `source IN ('csv', 'twelvedata', 'fixture')`, và `CHECK (source <> 'fixture' OR is_simulated)`.
- `assets.symbol` duy nhất và viết hoa (`CHECK symbol = upper(symbol)`).
- `price_sync_runs.status IN ('running', 'success', 'partial', 'failed')`, `trigger IN ('manual_csv', 'manual_api', 'scheduled')`.

Quy tắc ghi:

- Lô giá và cập nhật lượt nằm trong **một** giao dịch. Ghi lượt `running` và commit trước để lượt còn dấu vết.
- Upsert dùng `ON CONFLICT ... DO UPDATE ... WHERE (close, source, is_simulated) IS DISTINCT FROM (EXCLUDED...)`. Dòng không đổi không được cập nhật, nên `sync_run_id` và `updated_at` giữ nguyên.
- Đếm bằng `RETURNING (xmax = 0)`: `true` là thêm mới, `false` là cập nhật, và dòng không trả về là giữ nguyên.
- Lỗi ở bất kỳ bước nào: rollback cả lô, ghi lượt `failed` với `last_error = "Lỗi khi nạp giá: <tên lớp lỗi>"` (không có thông điệp, vì thông điệp SQLAlchemy có thể chứa tham số), rồi ném lại lỗi.
- Giá có hơn 8 chữ số thập phân bị từ chối cả lô (`PricePrecisionError`), không làm tròn âm thầm.

### Cách ghi lượt nhập trong `price_sync_runs`

| Trường | Giá trị ghi |
|---|---|
| `trigger` | `manual_csv` |
| `source` | `csv` (nguồn của lượt là tệp CSV; nguồn từng dòng nằm ở `price_history.source`) |
| `status` | `success`, `partial` hoặc `failed`, theo quy tắc của bộ nhập |
| `symbols_requested` | Số mã khác nhau trong cặp kỳ vọng |
| `records_upserted` | `inserted + updated`. Dòng giữ nguyên không lưu, vì ERD không có cột này. |
| `records_rejected` | Số **dòng** CSV bị từ chối (không phải số lỗi) |
| `missing` | `[{"symbol": ..., "date": "YYYY-MM-DD"}]`, các cặp kỳ vọng không có giá hợp lệ |
| `last_error` | Tóm tắt mã lỗi dòng, ví dụ `Từ chối dòng: non_finite_close x2, ...` (không có giá trị dữ liệu). Hoặc `Lỗi khi nạp giá: <tên lớp>` khi ghi thất bại. |

Chi tiết từng dòng lỗi (số dòng, mã, thông điệp) được trả về `ImportRunReport` và in ra CLI. ERD không có cột để lưu chi tiết này.

## 3. Lệnh tái hiện

Chạy từ `backend/`. Tên DB và mật khẩu là giá trị của môi trường thử nghiệm cục bộ.

```bash
DATABASE_URL="postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm_t06_main" uv run --locked alembic upgrade head
DATABASE_URL="postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm_t06_main" uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
DATABASE_URL="postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm_t06_main" uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
DATABASE_URL="postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm_t06_main" uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo_corrected.csv --simulated
```

Các ca kiểm thử tự động (cần `DATABASE_URL_TEST`):

```bash
uv run --locked pytest tests/test_market_data_pg.py tests/test_migrations_cli_pg.py tests/test_market_data_importer.py -q
uv run --locked pytest -q
```

Trên Windows, đặt `PYTHONIOENCODING=utf-8` khi chạy CLI để in tiếng Việt đúng.

## 4. Kết quả thực tế trên PostgreSQL 17

Các số dưới đây là kết quả chạy thật trên hai DB sạch: `iprm_t06_main` và `iprm_t06_edge`. Migration chạy từ đầu đến `0002`.

### 4.1. Ba lượt trên `iprm_t06_main` (đối chiếu bảng sau mỗi lượt)

| Lượt | CSV | Kết quả CLI | Bảng `price_history` sau lượt |
|---|---|---|---|
| 1, kho rỗng | `price_history_demo.csv` | `status=success inserted=20 updated=0 unchanged=0` | 20 dòng. `AAPL 2026-10-14 = 102.00`. |
| 2, nạp lại | `price_history_demo.csv` | `status=success inserted=0 updated=0 unchanged=20` | 20 dòng, không đổi. `sync_run_id` vẫn là lượt 1. |
| 3, bộ sửa | `price_history_demo_corrected.csv` | `status=success inserted=0 updated=1 unchanged=19` | 20 dòng. Chỉ `AAPL 2026-10-14` đổi thành **102.50**, `sync_run_id` là lượt 3. |

`price_sync_runs` sau ba lượt: `success/upserted 20`, `success/upserted 0`, `success/upserted 1`, đều `rejected 0`, `missing []`, `last_error` rỗng.

### 4.2. Ca sai và ca thiếu phiên trên `iprm_t06_edge`

| Ca | Đầu vào | Kết quả CLI | Bảng giá | `price_sync_runs` |
|---|---|---|---|---|
| Dữ liệu sai | `price_history_demo_invalid_rows.csv` | exit 1, `status=failed`, `rejected_lines=6`, 6 dòng lỗi có mã và ngày | **0 dòng** | `failed`, `records_rejected=6`, `last_error = Từ chối dòng: non_finite_close x2, non_positive_close x2, not_xnys_session x1, unknown_symbol x1` |
| Thiếu phiên | `price_history_demo_missing_session.csv` | exit 1, `status=partial inserted=19`, `missing=GLD 2026-10-15` | **19 dòng** | `partial`, `upserted=19`, `missing=[{"symbol":"GLD","date":"2026-10-15"}]` |

Với ca sai, CLI báo `missing=20` vì nó kiểm tra toàn bộ lịch demo (4 mã × 5 phiên). Bộ kiểm thử của TV3 chỉ kỳ vọng 4 cặp, nên kết quả là 4 cặp. Cả hai cùng đúng, nhưng khác cách đặt kỳ vọng.

### 4.3. Bằng chứng rollback

| Ca | Cách gây lỗi | Kết quả |
|---|---|---|
| A, lỗi ghi thật của PostgreSQL | CSV có `1E+20` ở dòng thứ 4 (`overflow_row3.csv`). Hai dòng trước hợp lệ. | CLI exit 3. `DataError` từ PostgreSQL. **0 dòng giá**, `assets` cũng về 0 (cùng giao dịch). Lượt `failed`, `last_error = Lỗi khi nạp giá: DataError`. |
| B, lỗi giả lập ở lần ghi giá thứ 5 | `inject.py` gọi `run_csv_import` thật, ném `RuntimeError` ở lần ghi giá thứ 5 của lô 20 dòng hợp lệ. | `price writes attempted before failure: 5`. **0 dòng giá** (4 dòng đã ghi bị hủy). Lượt `failed`, `last_error = Lỗi khi nạp giá: RuntimeError`. |

Các ca này cũng có test tự động trong `tests/test_market_data_pg.py`: `test_injected_write_error_mid_batch_rolls_back_whole_batch`, `test_database_numeric_overflow_mid_batch_rolls_back_earlier_rows`, `test_too_many_decimals_fail_the_batch_instead_of_rounding`.

## 5. Kiểm thử

| Lệnh | Kết quả |
|---|---|
| `uv run --locked pytest -q` (không có `DATABASE_URL_TEST`) | `150 passed, 245 skipped in 44.08s` |
| `DATABASE_URL_TEST=… uv run --locked pytest -q` (toàn bộ, PostgreSQL) | `395 passed in 120.29s (0:02:00)` |
| `test_market_data_pg.py` + `test_migrations_cli_pg.py` + `test_market_data_importer.py` | `31 passed in 3.54s` (đợt kiểm tra trước đợt toàn bộ) |
| `docs/hop-dong/kiem_tra_mau.py` | `24 thao tác, 109 ví dụ nhúng, 26 ví dụ trong mau/, 11 endpoint implemented.` Khớp. |

Chưa chạy: `pytest -m postgres` riêng lẻ (đã nằm trong lượt toàn bộ), và kiểm tra lặp của `test_concurrency_pg.py` trên nhánh này.

## 6. Đồng bộ với ERD T02 trước khi nghiệm thu

ERD `docs/tv2/erd.md` không bị sửa. Các điểm dưới đây là cài đặt của tích hợp này, cần Owner quyết định hoặc đưa vào ERD:

1. **`ck_price_history_fixture_simulated`**: ERD ghi "phải được đánh dấu is_simulated = true". Tích hợp này thêm CHECK để PostgreSQL thực thi.
2. **`ck_assets_symbol_upper`** và `uq_assets_symbol`: symbol luôn viết hoa, được thực thi bằng CHECK.
3. **`price_sync_runs.source = 'csv'`** cho lượt CSV. ERD không liệt kê giá trị.
4. **`records_rejected` đếm dòng**, không đếm lỗi. **`records_upserted = inserted + updated`**. Dòng giữ nguyên không được lưu, vì ERD không có cột này.
5. **`last_error`** là tóm tắt mã lỗi hoặc `Lỗi khi nạp giá: <tên lớp>`. Chi tiết dòng không được lưu trong DB.
6. **Giá quá 8 chữ số thập phân** làm hỏng cả lô, không làm tròn. ERD không quy định. Owner cần xác nhận hành vi này.
7. **Không có thay đổi HTTP**: `openapi.yaml` không đổi vì T06 chưa có endpoint.

## 7. Điều còn mở và rủi ro

- Nhánh chưa được push và chưa có PR. QA TESTER cần SHA được đẩy lên để kiểm tra độc lập. Việc đẩy cần được xác nhận.
- `backend/app/market_data/README.md` và `docs/tv3/ban-giao-t06.md` (thuộc TV3) còn ghi "T02 chưa có model/migration", "chờ TV2". Hai tài liệu đó đã lỗi thời sau tích hợp này. Tích hợp không sửa tệp của TV3.
- Bộ nhập cho phép giá có nhiều chữ số thập phân, rồi lớp lưu trữ từ chối cả lô. Nếu muốn từ chối từng dòng, cần đổi bộ nhập của TV3.
- Thông điệp lỗi kiểu dữ liệu của PostgreSQL có thể chứa giá trị sai. Ứng dụng không ghi thông điệp này vào `last_error` và không in ra CLI.
- Hai DB thử nghiệm `iprm_t06_main` và `iprm_t06_edge` được tạo trên cổng 5433 để tái hiện. Container `tj_postgres` (5432) không được đụng tới.
- Ca lỗi ghi giả lập (B) chạy bằng script ngoài repo, nên không nằm trong bằng chứng commit. Cùng ca có test tự động, nên bằng chứng vẫn có trong repo.

## 8. Vòng sửa sau QA trên `b1185a4`

QA độc lập trên `b1185a4` báo hai sai lệch với ERD, chưa có trong mục 6:

- **`assets.sector` là NOT NULL, trái ERD (cho phép NULL).** Đã sửa: migration `0002` và model `Asset` cho `sector` nullable. Bộ nạp danh mục đọc JSON `null` thành `None` (trước đây `str(None)` thành chuỗi `"None"`). Chuỗi rỗng hoặc toàn khoảng trắng bị từ chối. Ngành của bốn mã demo không đổi.
- **`assets.currency` thiếu `CHECK (currency = 'USD')`, trái ERD.** Đã thêm `ck_assets_currency_usd` vào migration và model. PostgreSQL từ chối `EUR`.

Migration `0002` được sửa tại chỗ, không thêm `0003`, vì nhánh chưa push và chưa có DB nào ngoài môi trường cục bộ. Mọi DB đã chạy `0002` cũ phải tạo lại trước khi chạy `upgrade head`.

Lưu ý sau ghép với T08: khi ghép, `0002` của T08 đã được công bố nên giữ nguyên, và các bảng giá chuyển sang `0003` (xem `ban-giao-ghep-t06-t08.md`). Tên ràng buộc `ck_assets_currency_usd` ở đoạn trên trở thành `ck_assets_currency` theo migration T08.

Ca hồi quy: `tests/test_market_data_catalog.py` (ba ca, không cần PostgreSQL) và bốn ca PostgreSQL trong `tests/test_market_data_pg.py` (mã `sector: null` đi từ catalog đến DB, nhập giá cho mã đó, USD được lưu, EUR bị từ chối).

## 9. Điểm dừng

Bàn giao cho Decision Owner để giao một task `QA TESTER` độc lập trên đúng SHA tích hợp (commit cuối của nhánh `tv2/t06-tich-hop`). Kết quả PASS của bộ nhập CSV từ TV3 tiếp tục được dùng làm bằng chứng cho phần bộ nhập. Phần lưu trữ và rollback chỉ được xác nhận bằng các lệnh ở mục 3 và 4, chưa có QA độc lập.
