# Bàn giao T11-2 · Đồng bộ giá Twelve Data qua API admin

| Mục | Chi tiết |
|---|---|
| Task | T11-2 · TV2 · `POST /api/v1/admin/price-sync`, `GET /api/v1/admin/price-sync-runs` |
| Nhánh | `tv2/t11-api-phan-tich` |
| Nền | `53af06225db2390f2ff0ca1601894ce89e91bf99` (T11-1 đã ghép T06/T08 `5dfd0ac`) |
| Adapter TV3 | `tv3/t12-twelvedata-adapter` @ `b5aba935dad5394c07b6ab2c2e6cfe84e026d0e4` (QA đã đạt) |
| Migration mới | `0004_price_sync_window` (`requested_start`, `requested_end`); head là `0004` |
| SHA ứng viên | Commit ghi trong thông báo bàn giao và đã đẩy lên `origin/tv2/t11-api-phan-tich` |
| Trạng thái | **Chờ kiểm tra độc lập.** Chưa hợp nhất vào `main`. Không mở PR. |

## 1. Phạm vi đã làm

- `POST /api/v1/admin/price-sync` (`adminStartPriceSync`): 202 khi nhận lượt, 409 `sync_already_running`, 503 `price_provider_not_configured` không tạo lượt, 422 theo từng trường.
- `GET /api/v1/admin/price-sync-runs` (`adminListPriceSyncRuns`): mới nhất trước, `limit` 1–100 mặc định 20.
- Thứ tự kiểm tra của POST khớp `openapi.yaml`: phiên (401) → CSRF rồi quyền admin (403) → tham số (422) → đang chạy (409) → cấu hình nhà cung cấp (503).
- Khoảng ngày mặc định theo từng mã; phiên xác định theo lịch XNYS thật (`app/services/calendar.py`, cùng nguồn với `/prices/status`).
- Lượt treo quá 30 phút được chuyển `failed` với `last_error` đúng nội dung trong hợp đồng, rồi yêu cầu mới được chấp nhận.
- Quy tắc F1 (tối đa 8 chữ số thập phân) được áp theo từng dòng trong `parse_price_csv`. Dòng 9 chữ số bị loại, không làm tròn, khóa lỗi giữ giá cũ.
- Migration `0004` thêm `requested_start` và `requested_end`, hai ràng buộc: cùng null hoặc cùng có giá trị, và `manual_csv` không có khoảng.

## 2. Tích hợp adapter (lấy từ `b5aba93`)

| File | Cách tích hợp |
|---|---|
| `backend/app/market_data/twelvedata.py` | Lấy nguyên |
| `backend/app/market_data/csv_importer.py` | Lấy nguyên (thêm cap 8 chữ số, F1) |
| `backend/app/market_data/__init__.py` | Lấy nguyên (export adapter) |
| `backend/app/market_data/data/price_history_demo_precision_limit.csv` | Lấy nguyên |
| `backend/app/market_data/README.md` | Lấy từ adapter, sửa hai đoạn mô tả trạng thái cũ (không còn đúng sau T11-2) |
| `backend/tests/test_twelvedata_adapter.py`, `tests/fixtures/twelvedata/*` | Lấy nguyên |
| `backend/tests/test_market_data_importer.py` | Lấy nguyên. Bản T11 là tập con của bản adapter, không mất test nào |
| `backend/app/market_data/catalog.py` | **Không lấy.** Adapter đổi `sector` thành bắt buộc, trái với ràng buộc T08 đã kiểm chứng (SPY `sector` NULL). Giữ bản T11 |

## 3. Quyết định kỹ thuật cần người kiểm tra xem lại

1. **Đồng bộ chạy trong chính yêu cầu.** Lượt được ghi `running` và commit trước khi gọi nhà cung cấp, nên yêu cầu đồng thời thấy `running` và nhận 409. Phản hồi 202 là ảnh chụp lượt lúc nhận (`status: running`, `finished_at: null`). Trạng thái cuối xem GET. Không dùng `BackgroundTasks` vì phiên DB của dependency không an toàn sau khi phản hồi được gửi. Hệ quả: một POST với nhiều mã có thể mất thời gian dài. Chưa có worker nền.
2. **Khóa một lượt.** `pg_advisory_xact_lock` giữ trong lúc kiểm tra lượt đang chạy và ghi lượt mới. Chưa có test chạy song song thật (xem mục 7).
3. **Khoảng mặc định.** `end` là phiên XNYS gần nhất trước hôm nay (New York), cùng quy tắc với `/prices/status`. `start` là phiên đầu tiên sau phiên có giá mới nhất của mã; mã chưa có giá lấy phiên đầu tiên từ một năm trước `end`. Mã đã đủ giá (`start` sau `end`) không gọi nhà cung cấp. Các mã cùng khoảng được gộp vào một lần gọi adapter; kết quả gộp thành một lượt.
4. **Mã không hoạt động** bị coi là không có trong danh mục (`unknown_symbol`). `symbols` rỗng hoặc bỏ qua nghĩa là mọi mã đang hoạt động.
5. **Ngày không phải phiên trong yêu cầu tường minh** (ví dụ thứ Bảy) trả 422 với mã `not_xnys_session` hoặc `calendar_out_of_coverage` tại trường `start`/`end`. **Hai mã này không có trong hợp đồng.** Chủ hợp đồng cần xác nhận: thêm vào hợp đồng hay chọn mã khác (ví dụ `invalid_format` không phù hợp với nghĩa này).
6. **`last_error`** được ghép từ mã và ngày của từng dòng lỗi, bằng tiếng Việt (ví dụ `AAPL 2026-10-14: giá có nhiều hơn 8 chữ số thập phân`). Lỗi nhà cung cấp ghi số lần thử và mã lỗi, không ghi nội dung phản hồi.
7. **Lỗi ngoài dự kiến** trong lượt: giao dịch bị rollback, lượt ghi `failed` với `Lỗi khi nạp giá: <tên loại lỗi>`. Không ghi thông điệp ngoại lệ (có thể chứa tham số câu lệnh).

## 4. Kết quả kiểm thử

Chạy từ `backend/`. Cần `PYTHONUTF8=1` và `--basetemp` riêng (vì lỗi dọn `pytest-current` trên Windows đã gặp ở T11-1 và adapter).

| Lệnh | Kết quả |
|---|---|
| `pytest` với `DATABASE_URL_TEST` (PostgreSQL 17, DB `iprm_test`, container `iprm-t11-pg`) | **860 passed**, 0 thất bại, 216 s |
| `pytest` không có DB | **447 passed, 413 skipped**, 48 s |
| `tests/test_twelvedata_adapter.py` + `tests/test_market_data_importer.py` | **21 passed** (15 adapter + 6 importer), không DB |
| `tests/test_market_data_pg.py` + importer + adapter, có PG | **43 passed** |
| `tests/test_price_sync_pg.py` (mới) | **26 passed** |
| `tests/test_openapi_runtime_t11.py` (có thêm hai thao tác admin) | Đạt cùng bộ kiểm tra cũ |
| `alembic check` trên DB đã nâng lên `0004` | "No new upgrade operations detected" (model khớp migration) |
| Nâng `0003 → 0004` trên DB có một dòng `manual_csv` cũ | Thành công; dòng cũ có `requested_*` null |
| `alembic downgrade 0003` rồi `upgrade head` | Chạy không lỗi |
| `docs/hop-dong/kiem_tra_mau.py` | **1 lỗi** (xem mục 6) |

### Các ca được chứng minh trên PostgreSQL (qua API thật, phản hồi mô phỏng)

- **Giá 8 chữ số** `100.12345678` được lưu chính xác (`Numeric(24,8)`), so sánh bằng `Decimal`.
- **Lô có giá 9 chữ số** (`too_many_decimals_aapl.json`): `partial`, `missing` có `AAPL 2026-10-14`, `records_rejected=1`, `last_error` nêu mã và ngày, giá cũ của khóa lỗi (`101.20`) được giữ, các dòng hợp lệ vẫn ghi.
- **Lô toàn giá lỗi**: `failed`, không ghi giá nào, 5 cặp vào `missing`.
- **Sau khi sửa dữ liệu** (14/10 thành `102.12345678`): lượt chạy lại `records_upserted=1`, tổng vẫn 5 khóa.
- **Lặp cùng dữ liệu**: `records_upserted=0`, tổng vẫn 5 khóa.
- **Lỗi nhà cung cấp** rồi chạy lại thành công: lượt đầu `failed` không ghi giá; lượt sau `success` ghi 5 giá.
- **409** khi có lượt `running` trong 30 phút (không tạo lượt mới); thứ tự 409 trước 503 khi cả hai đều đúng.
- **503** khi thiếu `TWELVE_DATA_API_KEY`: không tạo lượt, không gọi nhà cung cấp.
- **Lượt treo** quá 30 phút: chuyển `failed`, `finished_at` là thời điểm yêu cầu mới, `last_error` đúng chuỗi hợp đồng.
- **Khoảng mặc định**: `requested_start` và `requested_end` là null; `end` của mọi mã khớp `expected_session_date` của `/prices/status` (2026-11-13 với đồng hồ test); `start` của AAPL là 2026-10-15 (sau 14/10), của SPY là 2025-11-13 (một năm trước).
- **422** theo từng trường và mã: `required`, `in_future`, `out_of_range` (start trước 2015, start sau end, symbols quá 50, limit ngoài khoảng), `invalid_format`, `duplicate`, `unknown_symbol`, `not_xnys_session`.
- **401, 403 (csrf_failed, forbidden)** đúng thứ tự.

### Đối chiếu ví dụ OpenAPI

Các ví dụ riêng của hai thao tác, đối chiếu bằng test (`test_contract_examples_*`):

1. GET 200 `running_and_history` (3 lượt): cùng bộ trường với `PriceSyncRun`.
2. GET 200 `stuck_marked_failed`: `last_error` khớp chuỗi máy chủ tạo ra.
3. POST request `with_window` (SPY, 2026-09-01..2026-10-15) → 202 khớp ví dụ 202 ở mọi trường không phụ thuộc thời gian.
4. POST request `defaults` (`{}`) → 202 với khoảng null.
5. POST 409 `example`: mã và thông điệp khớp.
6. POST 503 `example`: mã và thông điệp khớp.
7. Các phản hồi lỗi chung 401, 403, 422 được kiểm bằng `assert_matches_contract` ở mọi ca.

Hợp đồng chỉ có **7 ví dụ riêng** cho hai thao tác này. Tôi không tái tạo được con số "12 ví dụ" trong brief từ `openapi.yaml`. Nếu brief tính thêm ví dụ dùng chung ở `components/responses`, con số đó cần được chủ brief xác nhận.

## 5. Tái hiện

Chạy từ `backend/` (thay `<mật-khẩu-dev>` bằng mật khẩu của máy bạn, không ghi vào tài liệu):

```bash
cd backend
PYTHONUTF8=1 uv run --locked pytest -q tests/test_twelvedata_adapter.py tests/test_market_data_importer.py
DATABASE_URL_TEST="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5434/iprm_test" PYTHONUTF8=1 uv run --locked pytest -q -p no:cacheprovider --basetemp=C:/iprm-t11-pytest-pg tests/test_price_sync_pg.py tests/test_market_data_pg.py
DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5434/<tên-db>" uv run --locked alembic upgrade head
DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5434/<tên-db>" uv run --locked alembic check
PYTHONUTF8=1 uv run --locked python ../docs/hop-dong/kiem_tra_mau.py
```

Để chạy được bằng nhà cung cấp thật, đặt `TWELVE_DATA_API_KEY` trong cấu hình bí mật của máy chủ. Không đặt khóa vào tài liệu, fixture hay thân yêu cầu.

## 6. Việc chưa xong và cần người khác quyết

- **Trình kiểm tra hợp đồng báo 1 lỗi**: `x-status: implemented` không khớp route. Hai thao tác `adminStartPriceSync` và `adminListPriceSyncRuns` đang là `x-status: planned` trong `docs/hop-dong/openapi.yaml`, trong khi route đã có. Tôi **không sửa hợp đồng** trong vòng này. Chủ hợp đồng cần đổi hai `x-status` thành `implemented` (hoặc cho phép trạng thái khác), và xác nhận hai mã 422 nêu ở mục 3.5.
- **Chưa gọi nhà cung cấp thật**: không có `TWELVE_DATA_API_KEY` trong môi trường này, và phạm vi yêu cầu là phản hồi mô phỏng. Mọi kết quả trên là kiểm chứng logic, không phải kiểm chứng dữ liệu thật.
- **Chưa kiểm tra song song thật**: khóa tư vấn đã có, nhưng chưa có test gửi hai POST đồng thời tới PostgreSQL. Cần QA kiểm tra riêng nếu muốn chứng minh một lượt tại một thời điểm dưới tải.
- **Đồng bộ đồng bộ (synchronous)**: 50 mã, mỗi mã tối đa 3 lần thử và thời gian chờ 10 s có thể làm yêu cầu rất dài. Cần quyết định có worker nền hay không trước khi bật trên môi trường thật.
- **Mã lỗi cho khoảng không phải phiên** và **thông điệp `last_error`** là phần mở rộng so với hợp đồng (mục 3.5 và 3.6).
- **Lịch XNYS** lấy từ `exchange_calendars` (T08), không phải lịch demo của T06 đã giới hạn. Các ca kiểm thử dùng lịch này.

## 7. Sự cố trong quá trình làm (ghi để QA biết)

Trong lúc làm, worktree `C:/iprm-t11` bị `git reset` hai lần lúc 10:53:21 và 10:53:38 (giờ địa phương), tức sau khi tôi đã đưa file adapter vào index nhưng trước khi commit. Reflog cho thấy `HEAD` vẫn ở `53af062`. Kết quả là file adapter đã stage và chỉnh sửa `models.py` đều biến mất. Tôi không xác định được tiến trình nào đã reset. Không có phiên nào đang chạy khi kiểm tra (danh sách phiên cho thấy `isRunning: false`). Tôi khôi phục bằng `git checkout b5aba93 -- <đường dẫn>` cho đúng các file adapter, làm lại chỉnh sửa `models.py`, và kiểm lại kết quả (21 test adapter đạt, toàn bộ hồi quy đạt như mục 4). Không dùng rebase hay amend.

## 8. Commit và đẩy

Commit chỉ gồm các đường dẫn sau (đã stage theo đường dẫn):

- `backend/app/api/v1/admin.py`, `backend/app/api/v1/router.py`
- `backend/app/db/models.py`
- `backend/app/schemas/price_sync.py`, `backend/app/services/price_sync.py`
- `backend/migrations/versions/0004_price_sync_window.py`
- `backend/app/market_data/` (adapter, importer, README)
- `backend/tests/test_price_sync_pg.py`, `backend/tests/test_market_data_pg.py`, `backend/tests/test_openapi_runtime_t11.py`
- `backend/tests/test_twelvedata_adapter.py`, `backend/tests/test_market_data_importer.py`, `backend/tests/fixtures/twelvedata/`
- `docs/tv2/ban-giao-t11-2.md`
