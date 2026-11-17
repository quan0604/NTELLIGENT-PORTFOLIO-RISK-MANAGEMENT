# Bàn giao T11 (phần 1) · Định giá, hiệu suất, phân bổ, trạng thái giá

| Thông tin | Nội dung |
|---|---|
| Mã task | T11 · TV2, phần 1 (T11-1) |
| Người kiểm tra | TV1 (màn dashboard hiệu suất và phân bổ, theo hợp đồng T11) |
| Trạng thái | **Code và kiểm thử xong trên nhánh, chờ TV1 nghiệm thu.** Chưa push, chưa mở PR. Phần T11-2 (đồng bộ giá, Twelve Data, lịch sử đồng bộ) chưa làm. |
| Nhánh | `tv2/t11-api-phan-tich` (worktree `C:\iprm-t11`) |
| Nhánh nền | `origin/tv2/t08-giao-dich-nam-giu` tại `7269b4a` |
| Merge vào nhánh | `origin/tv3/t12-dinh-gia-twr` (`18ed12b`), `origin/main` (`5a5014c`), `tv2/t06-tich-hop` (`c14fa97`). Đều là merge commit, không squash, không rebase. |
| Hợp đồng | `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/dinh-gia.json` (từ PR #9, #10). Hợp đồng thắng khi có mâu thuẫn. |

"Chờ nghiệm thu" nghĩa là TV2 làm xong và kiểm được bằng máy. TV1 chưa nghiệm thu.

## 1. Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| `backend/app/services/analytics.py` | Dịch vụ định giá, hiệu suất, phân bổ, trạng thái giá. Gọi engine T12 (`app/analytics/`) và đổi kết quả thành JSON. Không sửa engine. |
| `backend/app/services/prices.py` | Đọc `price_history` theo mã và khoảng ngày, phiên có giá mới nhất, nguồn giá của một phiên, lần đồng bộ gần nhất (`price_sync_runs`). |
| `backend/app/schemas/analytics.py` | Kiểu ra của bốn thao tác. Số tiền và tỷ lệ là chuỗi, không phải số thực. |
| `backend/app/api/v1/analytics.py` | `GET /portfolios/{id}/valuation`, `/performance`, `/allocation` và `GET /prices/status`. |
| `backend/app/api/v1/router.py` | Gắn router mới. |
| `backend/app/db/models.py` | Lớp `PriceSyncRun` và `PriceHistory` (từ T06). Lớp `PriceSyncRun` có `requested_start`, `requested_end`. |
| `backend/migrations/versions/0003_price_history.py` | Tạo `price_sync_runs` và `price_history`, có ràng buộc `CHECK`. Nối sau `0002` (T08). Thay `0002_market_data.py` của T06. |
| `backend/app/cli.py` | Gộp lệnh `seed-assets` (T08) và `import-prices` (T06). |
| `backend/tests/data/asset_catalog_t11.json` | Danh mục thử cho T11: `DEMO` (ngành Information Technology) và `DEMO-B` (không có ngành). |
| `docs/hop-dong/openapi.yaml` | Bốn thao tác T11 chuyển `x-status: planned` thành `implemented`. Không đổi nội dung khác. |
| `backend/tests/test_analytics_t11_pg.py` | Kịch bản A, B1, B2, D, E của `mau/dinh-gia.json`, chạy qua route thật trên PostgreSQL. 28 ca khớp mẫu. |
| `backend/tests/test_analytics_t11_params_pg.py` | 401, 404, 422 theo từng tham số, không có lỗi 500, trạng thái giá ngoài mẫu, đo thời gian hiệu suất. |
| `backend/tests/test_analytics_t11_unit.py` | Kỳ tính có kẹp cuối tháng, làm tròn, nguồn giá, danh sách thiếu giá, sắp xếp phân bổ. Không cần DB. |
| `backend/tests/test_openapi_runtime_t11.py` | Đối chiếu `/openapi.json` với hợp đồng cho bốn thao tác: mã HTTP, đường dẫn, tham số, tags, 401 khi chạy thật. |
| [docs/tv2/thu-api-t11.md](./thu-api-t11.md) | Kịch bản thử tay bằng PowerShell, dành cho TV1. |
| [docs/tv2/huong-dan-chay-dev.md](./huong-dan-chay-dev.md) | Thêm bước nạp giá mẫu `import-prices --simulated`. |

Bảng tiến độ: chỉ dòng T11 được cập nhật.

Không sửa: `backend/app/analytics/` (engine T12), `backend/app/market_data/` (nội dung TV3), `docs/tv1/`, `docs/tv3/` (ngoài các tệp đã nhập qua merge), `backend/tests/fixtures/`. Không thêm thư viện.

## 2. Thứ tự kiểm tra

1. Xác thực (401), rồi quyền sở hữu danh mục (404). Hai bước này đi trước khi đọc tham số.
2. Tham số truy vấn, kiểm bằng tay để có đúng mã lỗi hợp đồng:
   - `period`: `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL`. Sai thì `invalid_choice`.
   - `dimension` (chỉ phân bổ): bắt buộc, `symbol`, `asset_type` hoặc `sector`. Thiếu thì `required`, sai thì `invalid_choice`.
   - `as_of`: đúng `YYYY-MM-DD` bằng chữ số ASCII (`invalid_format`), không sau hôm nay theo New York (`in_future`), không trước `2015-01-01` (`out_of_range`).
3. Tham số sai không bao giờ trả 500: ca quét trong `test_analytics_t11_params_pg.py` gửi các giá trị lạ (chuỗi rỗng, byte `%00`, chữ thường) và chỉ kiểm mã dưới 500.
4. Đọc giao dịch, giá, rồi gọi engine. Vi phạm đầu vào của engine trả 422 `validation_error`.
5. Đổi `Decimal` thành chuỗi ở biên API, làm tròn HALF_UP đúng hai chữ số một lần. Tỷ lệ nhân 100 trước khi làm tròn.

`as_of` mặc định là phiên có giá mới nhất trong kho. Kho trống thì là phiên của hôm nay theo New York. `as_of` rơi vào cuối tuần hoặc ngày nghỉ thì lùi về phiên làm việc trước đó.

## 3. Kỳ tính và điểm bắt đầu

- Kỳ `1M`, `3M`, `6M`, `1Y` lùi theo tháng lịch và kẹp về cuối tháng khi tháng đích ngắn hơn: 31/3 lùi 1 tháng về 28/2 (29/2 nếu năm nhuận). `YTD` bắt đầu 1/1 cùng năm. `ALL` bắt đầu từ giao dịch đầu tiên.
- Điểm bắt đầu hiệu lực là giá trị lớn hơn giữa điểm theo lịch và giao dịch đầu tiên. Ngày chốt trước giao dịch đầu tiên thì điểm bắt đầu bằng ngày chốt.
- `baseline` là phiên làm việc ngay trước điểm bắt đầu hiệu lực. Trong kịch bản thử tay, `baseline` là `2026-10-12` với NAV `0.00`.
- Hiệu suất thời gian gia quyền (TWR) và chuỗi `series` lấy từ engine T12, không tính lại ở API.

## 4. Trạng thái dữ liệu và giá

- `data_status`: `ok`, `missing_prices` (thiếu giá cho một hoặc nhiều mã đang nắm giữ), `no_data` (chưa có giao dịch hoặc chưa có giá). `data_reason` cho biết lý do.
- `missing_prices` liệt kê tối đa 200 dòng, sắp theo ngày rồi mã. `missing_prices_total` là tổng thật, có thể lớn hơn 200.
- `price_source`: nguồn duy nhất của các giá đã dùng. Nhiều nguồn thì `mixed`. Không dùng giá nào thì `null`. `is_simulated` là `true` nếu có ít nhất một giá mô phỏng được dùng.
- `GET /prices/status`: `latest_session_date` là phiên có giá mới nhất. `expected_session_date` là phiên làm việc gần nhất trước ngày hôm nay theo New York. `is_stale` là `true` khi phiên mới nhất cũ hơn phiên kỳ vọng. `last_sync` lấy từ lần đồng bộ mới nhất: `status` và `finished_at` (UTC, kết thúc bằng `Z`). Lần chạy lỗi không trả nội dung lỗi.

## 5. Số liệu kiểm tra

| Lệnh | Kết quả |
|---|---|
| `pytest` với `DATABASE_URL_TEST` (PostgreSQL 17, container `iprm-t11-pg`) | **797 passed**, 20 cảnh báo, 254,4 s |
| `pytest` không có DB | **416 passed, 381 skipped**, 63,0 s |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 80 ví dụ trong `mau/`, **19 implemented**, 5 còn lại là `planned`. Hợp đồng và JSON mẫu khớp nhau. |
| Kịch bản thử tay trong `thu-api-t11.md` | Khớp số: `nav = 1003.00`, `cash = 498.00`, `positions_value = 505.00`, `unrealized_pnl = 3.00`, phân bổ AAPL 50,35% và tiền mặt 49,65%. |
| Hiệu suất `period=ALL`, đo một lần (chỉ báo số, không đặt ngưỡng) | 50 giao dịch × 252 phiên: **1,10 s**, 252 điểm. 200 giao dịch × 252 phiên: **1,71 s**, 252 điểm. |

Đo hiệu suất chạy trên máy phát triển, một lần, PostgreSQL trong Docker. Số chỉ để tham khảo khi TV2 hoặc TV3 cần biết chi phí của `period=ALL`.

## 6. Kịch bản mẫu đã tái hiện

`docs/hop-dong/mau/dinh-gia.json` có 40 ví dụ. 28 ví dụ của bốn thao tác T11 (`getValuation`, `getPerformance`, `getAllocation`, `getPriceStatus`) được chạy qua route thật và so khớp toàn bộ phản hồi (ca `test_*_matches_example_N` trong `test_analytics_t11_pg.py`). 12 ví dụ của `adminListPriceSyncRuns` và `adminStartPriceSync` thuộc T11-2 và chưa được chạy.

- Định giá: đủ giá, thiếu giá, sổ trống, chỉ còn tiền mặt, NAV về 0, `as_of` sau hôm nay (422), danh mục của người khác (404).
- Hiệu suất: `ALL`, `1M`, `3M`, `YTD`; giá trộn nhiều nguồn; thiếu giá; danh mục trống; `as_of` trước giao dịch đầu; kỳ chỉ có phiên cấp vốn đầu; nạp lại sau khi NAV về 0; `1M` sau đoạn thiếu giá; `ALL` bao trùm đoạn thiếu giá.
- Phân bổ: theo mã, loại tài sản, ngành (có mã không có ngành), thiếu giá, NAV về 0, chỉ còn tiền mặt.
- Trạng thái giá: đủ đến phiên kỳ vọng, cũ hơn, kho trống.
- Kịch bản B1 (bán hết DEMO) và B2 (bán hết rồi rút vốn) do tôi dựng để kiểm hai ví dụ cùng ngày chốt 15/10 (xem mục 7).

## 7. Sai lệch và điểm cần chủ hợp đồng

1. **Hai ví dụ cùng ngày chốt 15/10 nhưng khác sổ giao dịch.** `chỉ còn tiền mặt, đã bán hết DEMO` và `NAV về 0 sau khi rút hết` đều dùng ngày 15/10 với số liệu khác nhau. Không có một chuỗi giao dịch nào tạo ra cả hai. Dựng B1 và B2 để tái hiện từng ví dụ. Cần chủ hợp đồng xác nhận đây là hai kịch bản riêng và sửa ngày hoặc số trong mẫu nếu cần.
2. **Danh sách thiếu giá giới hạn 200 dòng nhưng tổng là số thật.** Đúng với hợp đồng. Ghi rõ để TV1 không tính lại tổng từ danh sách.
3. **Đồng bộ giá chưa có.** Route đồng bộ, Twelve Data, `GET /admin/price-sync-runs` thuộc T11-2. Ngoài phạm vi, không làm ở đây.

Các điểm không thuộc T11 nhưng gặp khi thử tay, cần báo người phụ trách:

- **PowerShell giữ header `Idempotency-Key`.** `-WebSession` nhớ header đã gửi qua `-Headers`. Trong `thu-api-t08.md` (mục 4), lệnh mua sau lệnh nạp có khóa sẽ nhận 409 `idempotency_key_reused`, dù không gửi khóa. `thu-api-t11.md` đã có cách xử lý (`$session.Headers.Remove(...)`). Chưa sửa `thu-api-t08.md`.
- **`Content-Type: application/json` không có charset.** `Invoke-RestMethod` trong PowerShell 5.1 giải mã Latin-1, nên tiếng Việt thành chuỗi lỗi. Đây là cách PowerShell hiển thị. JSON theo RFC 8259 là UTF-8, nên API không sai. Cân nhắc thêm `charset=utf-8` cho mọi route trả JSON nếu TV1 gặp khó khăn.

## 8. Việc chưa làm

- Chưa push, chưa mở PR, chưa merge vào `main`. Theo brief, PR do người dùng mở.
- T11-2: route đồng bộ giá, Twelve Data, `GET /admin/price-sync-runs`, `adminStartPriceSync`, `adminListPriceSyncRuns`.
- Chưa có kiểm tra kiểu (`mypy`/`ruff`). `pyproject.toml` chưa cấu hình.
- TV1 chưa chạy tay `thu-api-t11.md` trên máy của họ.

## 9. Cách chạy lại

```bash
cd backend
PYTHONUTF8=1 uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
PYTHONUTF8=1 uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
DATABASE_URL_TEST="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5434/iprm_test" uv run --locked pytest -q
uv run --locked pytest -q tests/test_analytics_t11_unit.py tests/test_openapi_runtime_t11.py
PYTHONUTF8=1 uv run --locked python ../docs/hop-dong/kiem_tra_mau.py
```

Kịch bản thử tay: xem [thu-api-t11.md](./thu-api-t11.md).
