# Bàn giao T12 · Twelve Data adapter

| Mục | Chi tiết |
|---|---|
| Task | T12 · TV3 · Twelve Data daily-price adapter |
| Nhánh | `tv3/t12-twelvedata-adapter` |
| Trạng thái | **Chờ kiểm tra độc lập** — đây là bàn giao implement; chưa phải QA hay nghiệm thu. |
| Nền sửa F1 | `f5d09c8db4cd5226ce3155b63ba197db9eb67184` |
| Nền lượt TD-1–TD-3 | `b5aba935dad5394c07b6ab2c2e6cfe84e026d0e4` |
| Nền T06 | Hợp đồng T06 tại `05dbcd110f87f5e84ee30b73797937eb684b863a`, được đưa vào nhánh từ `main` bằng commit `20970d1`. T06 xác định khóa logic `(symbol, session_date)` và `PriceHistoryRepository.upsert_by_symbol_and_session_date`. |
| Nền T12 | T12 calculation tham chiếu `28119caf47e0e7474517ca56d90f03341851cc5a`. Nhánh này không chép mã analytics T12 vào PR adapter. |
| Hợp đồng T11 | `b50221c` — POST `/api/v1/admin/price-sync`, `PriceSyncRun`, trường `missing` và cấu hình server `TWELVE_DATA_API_KEY`. |

## Phạm vi triển khai

- `backend/app/market_data/twelvedata.py`: lấy `/time_series` theo mã và khoảng ngày, xác thực, kiểm tra lịch phiên, chuyển phản hồi qua parser T06 và upsert qua protocol T06.
- `backend/tests/test_twelvedata_adapter.py` cùng các phản hồi mô phỏng dưới `backend/tests/fixtures/twelvedata/`.
- `backend/app/market_data/README.md` và tài liệu bàn giao này.
- Không có khóa Twelve Data trong mã, URL, kết quả hoặc log. Mặc định adapter lấy khóa từ biến môi trường phía máy chủ `TWELVE_DATA_API_KEY`; thiếu khóa thì ném `TwelveDataConfigurationError` trước khi tạo kết quả đồng bộ. TV2 ánh xạ trường hợp này thành 503 theo hợp đồng T11 và không tạo `price_sync_runs`.

Yêu cầu gửi đi có `interval=1day`, `adjust=none`, `start_date`, `end_date`, sàn trong catalog và `order=asc`. Khóa được gửi trong header `Authorization: apikey …`. Twelve Data quy định daily bar theo giờ địa phương của sàn; tham số `timezone` bị bỏ qua với interval `1day`. Adapter lấy ngày từ `datetime` của daily bar, không đổi qua UTC, rồi xác nhận mã/ngày với lịch XNYS truyền vào. Hai đầu mút khoảng yêu cầu phải là phiên XNYS nằm trong phạm vi lịch được cấp.

Giá được parse trực tiếp thành `Decimal`, không qua `float`; parser T06 yêu cầu hữu hạn, lớn hơn 0 và không quá 8 chữ số thập phân. Bản ghi chuẩn là `PriceRecord(symbol, session_date, close, source="twelvedata", is_simulated=False)`. Giá thiếu, khóa trùng, ngày ngoài phiên, ngày ngoài khoảng, giá sai và mã phản hồi không khớp đều được trả với mã, ngày và mã lỗi khi phản hồi có đủ thông tin.

Timeout và phản hồi 429/5xx có thể thử lại tối đa ba lần theo cấu hình. Adapter tôn trọng `Retry-After` dạng số trong giới hạn cấu hình. JSON lỗi của nhà cung cấp được giữ dưới dạng `provider_failures` và `last_error`. Sau lỗi cuối, lượt đó không ghi giá cho mã lỗi; các phiên XNYS yêu cầu của mã được liệt kê trong `missing_prices`. Nếu mã khác lấy được giá, các dòng hợp lệ vẫn có thể ghi và lượt tổng là `partial`.

## Bàn giao TV2 · T11 và T12

TV2 gọi `sync_twelvedata_prices(symbols, start_date, end_date, catalog, calendar, repository, ...)`. Không truyền khóa từ thân yêu cầu hay giao diện người dùng; hàm tự đọc cấu hình máy chủ. `repository` phải thực hiện cùng khóa upsert T06. Kết quả có `import_outcome.batch.records`, `errors`, `missing_prices`, `counts`, số lần thử theo mã và lỗi nhà cung cấp. `to_t11_fields()` ánh xạ các trường do adapter sở hữu:

| T11 | Nguồn kết quả |
|---|---|
| `source` | `twelvedata` |
| `status` | `success`, `partial` hoặc `failed` từ lượt nhập |
| `requested_start`, `requested_end` | Khoảng ngày đã truyền |
| `symbols_requested` | Số mã chuẩn hóa, không trùng |
| `records_upserted` | `inserted + updated`; không tính `unchanged` |
| `records_rejected` | Số dòng bị loại, đếm duy nhất theo `(symbol, line_number)` kể cả khi một dòng có nhiều lỗi |
| `missing` | `{symbol, date}` chuyển từ từng `PriceKey` |
| `last_error` | Lỗi nhà cung cấp/lỗi dòng hoặc thông báo còn giá thiếu |

TV2 vẫn tạo và cập nhật `price_sync_runs`, gán `id`, `trigger`, `started_at`, `finished_at`, thực hiện transaction lưu trữ, và dựng phản hồi API. Khi T11 để trống cả `start` và `end`, TV2 phải giải khoảng mặc định trước; do ngày bắt đầu mặc định có thể khác giữa các mã, hãy gọi adapter theo từng mã hoặc nhóm mã có cùng khoảng rồi gộp các trường kết quả vào một lượt đồng bộ. Adapter không tự chọn lịch tương lai hoặc suy diễn ngày ngoài phạm vi lịch.

Khi chuyển giá đã lưu sang T12 `calculate_valuation` hoặc `calculate_performance`, TV2 dựng các hàng mapping có `symbol`, `session_date`, `close` từ bảng `price_history`; `session_date` cần giữ nguyên và `close` có thể giữ `Decimal`. T12 chỉ dùng close đúng phiên định giá và không thay giá cũ. Nhánh adapter hiện không gọi analytics T12 trực tiếp.

## Phản hồi mô phỏng và kết quả đối chiếu

| Phản hồi/ca | Fixture | Kết quả kỳ vọng và kiểm chứng |
|---|---|---|
| Đủ năm phiên AAPL | [`complete_aapl.json`](../../backend/tests/fixtures/twelvedata/complete_aapl.json) | 5 bản ghi hợp lệ, không lỗi/thiếu. `100.12345678` được giữ nguyên thành `Decimal`. |
| Thiếu một phiên | [`missing_session_aapl.json`](../../backend/tests/fixtures/twelvedata/missing_session_aapl.json) | `AAPL/2026-10-15` vào `missing_prices`; bốn giá còn lại được upsert; trạng thái `partial`. |
| Giá không hợp lệ | [`invalid_close_aapl.json`](../../backend/tests/fixtures/twelvedata/invalid_close_aapl.json) | `AAPL/2026-10-14` → `non_finite_close`; `AAPL/2026-10-15` → `non_positive_close`; `AAPL/2026-10-16` → `invalid_close`. Ba cặp trên cũng thiếu giá hợp lệ. |
| Đếm dòng bị loại | Tạo payload trong test | Một dòng `AAPL/2026-10-17` có ngày ngoài phiên và giá 0 tạo hai `ImportIssue`, nhưng T11 `records_rejected` là 1 dòng. |
| Khóa trùng và ngày ngoài phiên | Tạo payload trong test | Dòng lặp `AAPL/2026-10-13` → `duplicate_price_key`; `AAPL/2026-10-17` → `not_xnys_session`. Cặp đầu tiên giữ một dòng hợp lệ; phiên cuối tuần không được upsert. |
| Mã từ metadata không khớp | Tạo payload trong test | `meta.symbol=MSFT` khi yêu cầu AAPL từ chối từng hàng có ngày; các phiên AAPL được đánh dấu thiếu. |
| Timeout rồi thành công | Transport mô phỏng | Lần gọi đầu timeout, lần hai nhận đủ phản hồi; tổng hai lần thử và không cần đổi dữ liệu đầu vào. |
| HTTP 429 rồi thành công | [`rate_limit_429.json`](../../backend/tests/fixtures/twelvedata/rate_limit_429.json), `Retry-After: 0` | Lần đầu 429, lần hai nhận đủ phản hồi; tổng hai lần thử. |
| JSON lỗi nhà cung cấp rồi chạy lại | [`provider_error.json`](../../backend/tests/fixtures/twelvedata/provider_error.json) rồi `complete_aapl.json` | Lượt lỗi trả `failed`, không ghi bản ghi nào, báo code `400` và thiếu năm cặp. Chạy lại cùng khoảng thành công, ghi 5 bản ghi. |
| Đồng bộ nhiều mã, một mã lỗi | Hai phản hồi mô phỏng | AAPL đủ dữ liệu vẫn ghi 5 giá; MSFT lỗi báo riêng và 5 phiên MSFT vào danh sách thiếu; lượt tổng là `partial`. |
| Upsert và sửa giá | `complete_aapl.json`, sau đó thay close 14/10 thành `102.50` trong phản hồi mô phỏng | Lượt 1: 5 insert. Lượt 2 cùng dữ liệu: 5 unchanged, tổng 5 khóa. Lượt 3: 1 update + 4 unchanged; `(AAPL, 2026-10-14)` từ `101.20` thành `102.50`, tổng vẫn 5 khóa. |

Các phản hồi thành công mô phỏng tương ứng schema Twelve Data `meta` và `values[]` với `datetime` và `close`. Xem [Tài liệu Time Series](https://twelvedata.com/docs/market-data/time-series) và [Tài liệu lỗi](https://twelvedata.com/docs/introduction/errors).

## F1 · Giới hạn 8 chữ số thập phân

`parse_price_csv` là bộ phân tích dùng chung cho CSV T06 và adapter Twelve Data. Sau khi đọc `Decimal`, giá có hơn tám chữ số ở phần thập phân trả `too_many_decimals`; lỗi giữ `line_number`, `symbol`, `session_date`. Nếu một cặp mã/ngày không còn dòng hợp lệ trong lượt đó, cặp được đưa vào `missing_prices`. Cách đếm dùng scale của `Decimal`, gồm cả số 0 cuối phần thập phân.

| Ca | Fixture/đầu vào | Kết quả |
|---|---|---|
| CSV đúng giới hạn | [`price_history_demo_precision_limit.csv`](../../backend/app/market_data/data/price_history_demo_precision_limit.csv), dòng 2: `102.12345678` | Chấp nhận nguyên giá trị và nhập dòng hợp lệ. |
| CSV vượt giới hạn | Cùng fixture, dòng 3: `102.123456789` | `too_many_decimals`, `AAPL/2026-10-14`, dòng 3; cặp thiếu; lô có dòng hợp lệ là `partial`. |
| Twelve Data đủ chính xác | [`complete_aapl.json`](../../backend/tests/fixtures/twelvedata/complete_aapl.json) | `100.12345678` giữ nguyên thành `Decimal`; năm bản ghi đủ điều kiện. |
| Twelve Data hỗn hợp và sửa lại | [`too_many_decimals_aapl.json`](../../backend/tests/fixtures/twelvedata/too_many_decimals_aapl.json), sau đó phản hồi sửa 14/10 thành `102.12345678` | Lượt đầu `partial`, 4 dòng khác upsert, lỗi `AAPL/2026-10-14` dòng 3 và giá cũ `101.20` không bị ghi đè. Lượt sửa update đúng khóa một lần; nhập lại cùng phản hồi cho 5 khóa `unchanged`. |
| Chỉ có giá vượt giới hạn | Một phiên AAPL 14/10, close `102.123456789` | `failed`, không upsert; `AAPL/2026-10-14` ở `missing_prices`. |

### Kiểm thử F1

Chạy từ `backend/` bằng lệnh được giao:

```powershell
uv run --locked pytest -q tests/test_twelvedata_adapter.py tests/test_market_data_importer.py
```

Kết quả lượt F1: **21 passed** (`15` adapter + `6` importer). Lượt đầu phát hiện `missing_session_aapl.json` còn giữ một close 9 chữ số; fixture đã được sửa về 8 chữ số và chạy lại toàn bộ hai module đạt 21/21. Chưa chạy lại toàn backend trong lượt F1; số toàn backend ở mục trước thuộc SHA nền.

## Cách tái hiện

Chạy từ `backend/`:

```powershell
uv run --locked pytest -q tests/test_twelvedata_adapter.py tests/test_market_data_importer.py
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t12-td-pytest-accepted-20261117'
uv run --locked pytest
```

Kết quả được tách riêng:

- Kiểm thử adapter và importer T06: **18 passed** (`13` adapter + `5` importer).
- Toàn backend: **163 passed, 228 skipped** trên 391 ca; lượt chạy lại với `--basetemp` riêng hoàn tất trong 45.49 giây.
- Lượt chạy toàn backend đầu tiên cũng đạt 100% ca nhưng pytest thoát lỗi teardown Windows `PermissionError: [WinError 5]` khi dọn `pytest-current`; rerun với thư mục tạm riêng kết thúc mã 0.
- `git diff --check`: đạt. Năm phản hồi JSON mô phỏng parse hợp lệ.

Trong môi trường triển khai thật, truyền `TWELVE_DATA_API_KEY` qua cấu hình bí mật của máy chủ; không đưa khóa vào file fixture hoặc thân yêu cầu.

## TD-1–TD-3 · Giới hạn redirect, miền giá và JSON sâu

| Mục | Chi tiết |
|---|---|
| SHA nền lượt này | `b5aba935dad5394c07b6ab2c2e6cfe84e026d0e4` |
| SHA ứng viên | Commit chứa lượt TD-1–TD-3; SHA cụ thể được gửi kèm thông báo bàn giao để QA độc lập khóa đúng bản. |
| Trạng thái | **Chờ kiểm tra độc lập**. |
| Phạm vi | Transport Twelve Data, parser giá chung CSV/Twelve Data, JSON catalog và hồi quy; không thay đổi OpenAPI, engine hay endpoint đồng bộ của TV2. |

### Quy tắc và kết quả từng ca

| Ca | Đầu vào và cách tái hiện | Kỳ vọng | Kết quả thực tế |
|---|---|---|---|
| TD-1 · Chuyển hướng | `test_default_transport_refuses_cross_server_redirect_without_leaking_key` chạy transport urllib mặc định, hai HTTP server loopback và khóa giả `td-redirect-test-secret`; server nguồn trả `302` tới máy chủ thứ hai. | Không theo redirect; lỗi không thử lại; đích nhận 0 yêu cầu; khóa không xuất hiện trong lỗi, log hoặc output. | **Đạt**: `redirect_not_allowed`, HTTP 302, `retryable=false`, `attempts=1`; nguồn nhận đúng một yêu cầu có Authorization; đích nhận 0; không tìm thấy khóa giả trong lỗi/log/output. |
| TD-1 · Retry và che khóa | Các ca `test_timeout_retries_then_returns_success`, `test_http_429_retries_and_honors_retry_after`, `test_provider_error_message_cannot_echo_server_key` trong cùng module adapter. | Timeout/429 được thử lại theo hợp đồng; khóa server không bị trả lại qua lỗi. | **Đạt**; các ca đều chạy trong lượt 18 test adapter. |
| TD-2 · CSV | `backend/app/market_data/data/price_history_demo_numeric_24_8.csv`, nhập bằng `parse_price_csv`/`import_price_csv` qua `test_csv_numeric_24_8_boundary_and_mixed_upsert`. | Giữ nguyên `9999999999999999.99999999`; loại `10000000000000000` và `1E+400` thành `out_of_range`, có mã/ngày/dòng; lô hỗn hợp vẫn ghi giá hợp lệ, giữ giá cũ ở khóa lỗi và báo thiếu hai cặp. | **Đạt**: giá sát biên được lưu dưới `Decimal` chính xác; một dòng hợp lệ được ghi; lỗi dòng 3 `AAPL/2026-10-14` và dòng 4 `AAPL/2026-10-15`; giá cũ `98.25`/`99.50` không đổi; hai cặp vào `missing_prices`; trạng thái `partial`. |
| TD-2 · Twelve Data | `backend/tests/fixtures/twelvedata/numeric_24_8_aapl.json`, nhập qua `test_numeric_24_8_boundary_rejects_oversized_prices_and_preserves_existing_keys`. | Cùng quy tắc parser với CSV; giá sai không ghi đè, các dòng hợp lệ vẫn được ghi, cặp không có giá hợp lệ được báo thiếu. | **Đạt**: cùng giá sát biên được giữ chính xác; 3 bản ghi hợp lệ được thêm; hai lỗi `out_of_range` ở dòng 3/4 kèm mã/ngày; giá cũ giữ nguyên; hai cặp thiếu; trạng thái `partial`. |
| TD-3 · JSON lồng sâu | HTTP 200 chứa JSON có 5.000 lớp mảng trong `values`, qua transport mô phỏng ở `test_deeply_nested_http_200_json_is_invalid_and_not_retried`. | `invalid_json`, không retry. | **Đạt**: `invalid_json`, `retryable=false`, `attempts=1`, đúng một lời gọi transport. |
| Catalog T11 | `test_catalog_keeps_named_sector_and_maps_json_null_to_none`, `test_catalog_requires_sector_key_even_when_null_is_allowed`, và hai trường hợp tham số của `test_catalog_rejects_empty_or_whitespace_sector`. | Giữ tên ngành không rỗng; JSON `sector:null` thành Python `None`; từ chối thiếu trường, chuỗi rỗng hoặc chỉ có khoảng trắng. | **Đạt**: cả bốn trường hợp kiểm chứng qua module importer. |

Parser dùng chung yêu cầu close là Decimal hữu hạn, lớn hơn 0, nhỏ hơn `10^16` và có không quá 8 chữ số thập phân. `10000000000000000` và `1E+400` đều bị loại với `out_of_range`; `9999999999999999.99999999` nằm trong miền `NUMERIC(24,8)` và không bị chuyển qua float. Với batch hỗn hợp, chỉ các hàng hợp lệ được upsert và giá đang lưu tại khóa lỗi không bị ghi đè.

### Tệp TV2 cần mang sang nhánh T11 và đường CSV T06

- **T11 adapter/catalog:** `backend/app/market_data/twelvedata.py`, `backend/app/market_data/catalog.py`, `backend/app/market_data/csv_importer.py`. Giữ các phụ thuộc T06 hiện có `backend/app/market_data/calendar.py`, `backend/app/market_data/types.py`, và `backend/app/market_data/repository.py` trong nhánh tích hợp. Catalog yêu cầu có trường `sector`, nhưng cho phép `null`; lớp lưu trữ T11 cần ánh xạ tương ứng và gom mã thiếu ngành vào `unclassified` theo hợp đồng.
- **CSV T06:** `parse_price_csv` và `import_price_csv` trong `backend/app/market_data/csv_importer.py` là đường nhập CSV; cùng parser được Twelve Data gọi lại. Mang theo test `backend/tests/test_market_data_importer.py` và fixture `backend/app/market_data/data/price_history_demo_numeric_24_8.csv` để giữ hồi quy miền `NUMERIC(24,8)`.
- **T12 Twelve Data:** mang test `backend/tests/test_twelvedata_adapter.py` và fixture `backend/tests/fixtures/twelvedata/numeric_24_8_aapl.json` nếu muốn chạy lại bằng chứng giá. Hai module kiểm thử là bằng chứng hợp đồng; chúng không thay thế persistence PostgreSQL hoặc kiểm thử endpoint T11.

### Kiểm thử của lượt này

Chạy từ thư mục `backend/` trong PowerShell:

```powershell
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t12-td-final-tests-2'
uv run --locked pytest -q tests/test_twelvedata_adapter.py tests/test_market_data_importer.py --tb=short
```

- Hai module theo đúng lệnh trên: **29 passed**.
- Adapter riêng: `uv run --locked pytest -q tests/test_twelvedata_adapter.py --tb=short` — **18 passed**. Gồm redirect transport thật, timeout, 429, che khóa, miền giá và JSON sâu.
- Importer/catalog riêng: `uv run --locked pytest -q tests/test_market_data_importer.py --tb=short` — **11 passed**. Gồm giới hạn giá CSV và catalog nullable.
- Các lần chạy tách module cũng dùng `PYTEST_ADDOPTS` với thư mục `--basetemp` riêng. Lần thử đầu ở thư mục tạm mặc định gặp `PermissionError: [WinError 5]` trong teardown pytest trên Windows; sau đó chạy lại với `--basetemp` riêng và đạt mã thoát 0. Ban đầu fixture JSON sâu 1.300 lớp không kích hoạt `RecursionError`, nên đã tăng lên 5.000 lớp; ca cuối cùng xác nhận `invalid_json` và không retry.
- Không gửi request tới Twelve Data thật và không xác nhận PostgreSQL/endpoint T11; khóa thật và lớp lưu trữ thuộc môi trường tích hợp TV2.

## Giới hạn kiểm chứng và điểm dừng

Môi trường implement không có biến `TWELVE_DATA_API_KEY` và không có tệp `.env` trong worktree. Vì vậy không gửi request tới dữ liệu thật; chỉ xác nhận hợp đồng HTTP, phân tích phản hồi và upsert bằng transport mô phỏng. T06 hiện chỉ có `PriceHistoryRepository` protocol và repository trong bộ test, chưa có persistence PostgreSQL hoặc ghi `price_sync_runs`; tích hợp lưu trữ và endpoint vẫn thuộc TV2.

Giữ **T12 · Chờ kiểm tra độc lập**. TV2 nhận lượt QA độc lập trên SHA đã đẩy để xác nhận request/response adapter, retry, missing/duplicate/invalid pairs và upsert qua giao diện lưu trữ.

## QA-TDX-01 · Chuẩn hóa ValueError từ JSON số nguyên quá dài

| Mục | Chi tiết |
|---|---|
| SHA nền | `69eb05e62f0371b00e980a81f9dc8d5c0e2a83bc` |
| SHA ứng viên | Commit QA-TDX-01; SHA cụ thể được gửi trong thông báo bàn giao để QA khóa đúng bản. |
| Trạng thái | **Chờ kiểm tra độc lập**. |
| Tệp sửa | `backend/app/market_data/twelvedata.py`, `backend/tests/test_twelvedata_adapter.py`, tài liệu bàn giao này. |

`_json_payload` hiện chuyển `ValueError` phát sinh trong `json.loads` thành `TwelveDataRequestError(code="invalid_json", retryable=False)`. Xử lý `InvalidOperation` và `RecursionError` vẫn được giữ. Không truyền `parse_int` tùy chỉnh, không thay `sys.set_int_max_str_digits`; Python tiếp tục áp dụng giới hạn chuyển đổi số nguyên mặc định.

| Ca | Đầu vào / cách chạy | Kết quả kỳ vọng | Kết quả thực tế |
|---|---|---|---|
| QA-TDX-01 · Fetch một mã | HTTP 200 mô phỏng có giá trị JSON integer dài hơn `sys.get_int_max_str_digits()` hiện hành; `test_oversized_json_integer_is_invalid_and_not_retried`. | Lỗi công khai `invalid_json`, `retryable=false`, đúng một lời gọi transport; giới hạn Python không đổi. | **Đạt**: `invalid_json`, `attempts=1`, một lời gọi; giá trị giới hạn sau hàm bằng trước hàm. |
| QA-TDX-01 · Đồng bộ nhiều mã | AAPL nhận cùng phản hồi integer quá dài; MSFT nhận payload hợp lệ trong `test_oversized_json_integer_fails_only_its_symbol_in_multi_symbol_sync`. | AAPL vào `provider_failures` và cả năm phiên XNYS vào `missing_prices`; MSFT được ghi; trạng thái lượt là `partial`. | **Đạt**: provider failure AAPL là `invalid_json` sau một lần thử; năm ngày AAPL bị thiếu; năm bản ghi MSFT được ghi; lượt `partial`. |
| TD-1 · Redirect | Hồi quy hai máy chủ cục bộ và khóa giả. | Không follow, máy chủ đích 0 yêu cầu, không lộ khóa, không retry. | **Đạt lại** trong bộ adapter. |
| TD-2 · Miền `NUMERIC(24,8)` | CSV và Twelve Data, gồm giá sát biên, `10^16` và `1E+400`. | Giữ nguyên giá sát biên; hai giá ngoài miền lỗi `out_of_range`; giá cũ không đổi và cặp lỗi thiếu. | **Đạt lại** trong cả hai đường nhập. |
| TD-3 · JSON sâu | HTTP 200 JSON sâu 5.000 lớp. | `invalid_json`, không retry. | **Đạt lại**; `RecursionError` vẫn được chuẩn hóa. |
| F1 · Tám chữ số thập phân | CSV và Twelve Data với giá có 8 và 9 chữ số thập phân. | 8 chữ số được giữ; 9 chữ số trả `too_many_decimals`; hàng sai không ghi đè, cặp thiếu được báo. | **Đạt lại** trong bộ importer và adapter. |

### Kiểm thử QA-TDX-01

Chạy từ `backend/` bằng lệnh yêu cầu; để tránh lỗi teardown thư mục tạm của pytest trên Windows, thiết lập thư mục tạm riêng:

```powershell
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t12-qa-tdx-01-exact'
uv run --locked pytest -q tests/test_twelvedata_adapter.py tests/test_market_data_importer.py
```

- Hai module: **31 passed**.
- Adapter riêng: **20 passed**.
- Importer/catalog riêng: **11 passed**.
- Bộ test gộp bao gồm hồi quy TD-1, TD-2, TD-3, F1 và hai ca QA-TDX-01. Không chạy toàn backend trong lượt này.
