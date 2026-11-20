# Bàn giao T11 (phần 1) · Định giá, hiệu suất, phân bổ, trạng thái giá

| Thông tin | Nội dung |
|---|---|
| Mã task | T11 · TV2, phần 1 (T11-1) |
| Người kiểm tra | TV1 (màn dashboard hiệu suất và phân bổ, theo hợp đồng T11) |
| Trạng thái | **Chờ kiểm tra T11-1.** Đã cập nhật nền lên bản ghép T06/T08 và đã push nhánh. Chưa mở PR, chưa merge vào `main`. Phần T11-2 (đồng bộ giá, Twelve Data, lịch sử đồng bộ) chưa làm. |
| Nhánh | `tv2/t11-api-phan-tich` (worktree `C:\iprm-t11`) |
| SHA nền (T11-1 trước khi cập nhật) | `56972c17e8c0e093671e4916b9bb313eb31da10a` |
| SHA bàn giao | Commit merge `5dfd0ac` (bản ghép T06/T08 đã retest) được hợp nhất vào nhánh. SHA của commit merge này được ghi trong báo cáo bàn giao, không ghi trong file để tránh tự tham chiếu. |
| Nhánh nền | `origin/tv2/t08-giao-dich-nam-giu` tại `7269b4a`, cùng bản ghép T06/T08 `5dfd0ac` (đã đồng bộ `origin/main` `ce72222`) |
| Merge vào nhánh | `origin/tv3/t12-dinh-gia-twr` (`18ed12b`), `origin/main` (`5a5014c`), `tv2/t06-tich-hop` (`c14fa97`), và `tv2/t06-tich-hop` tại `5dfd0ac` ở lượt cập nhật này. Đều là merge commit, không squash, không rebase. |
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
| `backend/app/db/models.py` | Các lớp `Asset`, `Transaction`, `PriceSyncRun`, `PriceHistory`, lấy từ bản ghép T06/T08. `PriceSyncRun` không có `requested_start`, `requested_end` (xem mục 10). |
| `backend/migrations/versions/0003_market_data.py` | Tạo `price_sync_runs` và `price_history` trên nền `0002_transactions` (T08). Đây là migration giá chung của bản ghép. Không còn `0003_price_history.py`. |
| `backend/app/cli.py` | Gộp lệnh `seed-assets` (T08) và `import-prices` (T06), lấy từ bản ghép. |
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

`as_of` mặc định là phiên có giá mới nhất trong kho. Kho trống thì là phiên XNYS gần nhất không sau hôm nay theo New York. `as_of` rơi vào cuối tuần hoặc ngày nghỉ thì lùi về phiên làm việc trước đó. Ngày tường minh là phiên XNYS nhưng kho chưa có giá của mã đang nắm giữ thì vẫn giữ ngày đó: khi hôm nay là phiên `2026-10-15` mà kho mới có giá `2026-10-14`, `as_of=2026-10-15` trả `as_of` là `2026-10-15` và `data_status` là `missing_prices`, không lùi về `2026-10-14`. Ngày tường minh là phiên XNYS nhưng kho chưa có giá của mã đang nắm giữ thì vẫn giữ ngày đó: khi hôm nay là phiên `2026-10-15` mà kho mới có giá `2026-10-14`, `as_of=2026-10-15` trả `as_of = 2026-10-15` và `data_status = missing_prices`, không lùi về `2026-10-14`.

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
| `pytest` với `DATABASE_URL_TEST` (PostgreSQL 17, DB `iprm_test`), sau cập nhật nền | **806 passed**, 20 cảnh báo, 249,7 s |
| `pytest` không có DB, sau cập nhật nền | **419 passed, 387 skipped**, 57,3 s |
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
4. **Hợp đồng và model lệch về `requested_start`, `requested_end`.** Schema `PriceSyncRun` trong `openapi.yaml` vẫn khai báo hai trường này và yêu cầu có mặt. Model đã bỏ chúng ở lượt cập nhật nền, vì không có nơi đọc hoặc ghi trong bốn API T11-1. Không ảnh hưởng bốn thao tác này, vì không thao tác nào trong đó trả `PriceSyncRun`. Khi làm T11-2, thêm cột bằng migration mới rồi đưa vào model. Không sửa `openapi.yaml` ở lượt này.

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

## 10. Cập nhật nền T06/T08 (lượt cập nhật `5dfd0ac`)

### 10.1 File đã giải xung đột

| File | Cách giải |
|---|---|
| `backend/app/db/models.py` | Lấy bản của `5dfd0ac`. Bỏ `requested_start`, `requested_end` khỏi `PriceSyncRun`. Bản T11 khác bản này chỉ ở docstring và hai cột đó. |
| `backend/app/cli.py` | Lấy bản của `5dfd0ac`. Bản T11 khác chỉ ở thứ tự khai báo và docstring, không có chức năng khác. |
| `backend/migrations/versions/0002_market_data.py` | Xóa. Đây là bản T06 cũ, trùng revision `0002` với `0002_transactions`. |
| `backend/migrations/versions/0003_price_history.py` | Xóa. Đây là bản T11 cũ, trùng bảng với `0003_market_data` và có hai cột `requested_*`. |
| `backend/migrations/versions/0003_market_data.py` | Lấy từ `5dfd0ac`. Đây là migration giá chung. |
| `backend/migrations/versions/0002_transactions.py` | Lấy từ `5dfd0ac`, giữ nguyên. |
| `Ke_hoach_phan_cong/04_Theo_doi_tien_do.md` | Gộp tự động, không có xung đột nội dung. |

Hiện chỉ có một head: `0003`. Không còn tham chiếu nào tới `0003_price_history` hay `0002_market_data` trong backend.

### 10.2 Kiểm chứng trên PostgreSQL 17

| Đường | Cơ sở dữ liệu | Kết quả |
|---|---|---|
| DB sạch | `iprm_t11_clean` | `alembic upgrade head` qua 0001, 0002, 0003. Head là 0003. `seed-assets` nạp 6 mã. `import-prices --simulated` ghi 20 dòng, `status=success`, không có dòng bị từ chối hay thiếu. |
| DB đã ở `0002` có giao dịch | `iprm_t11_upgrade` | Dựng bằng mã T08 (`7269b4a`) ở `0002`: 3 giao dịch, 6 mã. Nâng lên `0003` bằng mã T11: vẫn 3 giao dịch. Nạp giá: 20 dòng, lần nạp lặp `unchanged=20`, không ghi trùng. `price_sync_runs` có 2 lần. `assets` có 7 mã (`MSFT` thêm từ danh mục demo). |
| API T08 trên DB nâng cấp | `iprm_t11_upgrade` | `GET /api/v1/assets?q=SPY` trả `sector: null` sau khi nạp giá. Giao dịch `total: 3`. Holdings: tiền mặt `398.00`, DEMO 5 cổ phiếu giá vốn bình quân `100.40`, SPY 2 cổ phiếu giá vốn `50.00`. |
| Trình kiểm tra hợp đồng | `docs/hop-dong/kiem_tra_mau.py` | Đạt: 24 thao tác, 145 ví dụ nhúng, 80 ví dụ trong `mau/`, 19 endpoint implemented. |
| `pytest` PostgreSQL và không DB | Xem mục 5 | Đạt, không có ca lỗi. |

Lệnh dựng DB nâng cấp (thư mục `backend/` của bản T08 đã xuất bằng `git archive 7269b4a`, và thư mục `backend/` của nhánh này):

```bash
# 1. Dựng ở 0002 bằng mã T08
cd <thư-mục-T08>/backend
DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/<tên-db>" uv run --locked alembic upgrade head
DATABASE_URL="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/<tên-db>" uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
# Thêm giao dịch qua API T08 hoặc SQL. Trong kiểm chứng, dùng 3 giao dịch: nạp 1000 ngày 13/10; mua 5 DEMO giá 100 phí 2 ngày 14/10; mua 2 SPY giá 50 ngày 15/10.

# 2. Nâng lên 0003 bằng mã T11
cd backend
DATABASE_URL="…" PYTHONUTF8=1 uv run --locked alembic upgrade head
DATABASE_URL="…" PYTHONUTF8=1 uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
```

### 10.3 Ba ca Dashboard (phản hồi API thật)

Cả ba ca chạy qua route thật, trên `iprm_t11_upgrade`, dùng người dùng và danh mục riêng.

**Ca 1: giá đứng yên, có nạp thêm, TWR `"0.00"`.** Dữ liệu: nạp 1.000 ngày 01/10; mua 5 AAA giá 100 phí 0 ngày 01/10; nạp 500 ngày 05/10. Giá AAA 100 ở mọi phiên từ 01/10 đến 13/11. Giá này được đưa vào kho bằng SQL, nguồn `fixture`, `is_simulated = true`, chỉ trong DB thử, không có trong repo. Gọi `GET /portfolios/{id}/performance?as_of=2026-11-13&period=1M`:

```json
{
  "as_of": "2026-11-13",
  "period": {"type": "1M", "start": "2026-10-13", "end": "2026-11-13"},
  "data_status": "ok", "data_reason": null,
  "twr": {"value": "0.00", "unit": "percent", "status": "ok", "reason": null, "observations": 24},
  "net_cash_flow_total": "0.00",
  "baseline": {"date": "2026-10-12", "nav": "1500.00"}
}
```

**Ca 2: phiên cấp vốn đầu tiên, TWR `null` với `no_nav_baseline`.** Dữ liệu là danh mục seed: nạp 1.000 ngày 13/10. Gọi `performance?as_of=2026-10-13&period=ALL`:

```json
{
  "data_status": "no_data", "data_reason": "no_nav_baseline",
  "twr": {"value": null, "unit": "percent", "status": "no_data", "reason": "no_nav_baseline", "observations": 0},
  "net_cash_flow_total": "1000.00",
  "baseline": {"date": "2026-10-12", "nav": "0.00"}
}
```

**Ca 3: thiếu giá, vẫn trả tiền mặt xác định.** Dữ liệu là danh mục seed, có DEMO 5 cổ phiếu từ 14/10 và không có giá DEMO trong kho. Gọi `valuation?as_of=2026-10-15`:

```json
{
  "data_status": "missing_prices", "data_reason": "missing_prices",
  "nav": null, "cash": "398.00", "positions_value": null,
  "positions": [
    {"symbol": "DEMO", "quantity": "5", "price": null, "price_date": null, "market_value": null, "cost_basis": "502.00", "unrealized_pnl": null},
    {"symbol": "SPY", "quantity": "2", "price": "499.50", "price_date": "2026-10-15", "market_value": "999.00", "cost_basis": "100.00", "unrealized_pnl": "899.00"}
  ],
  "missing_prices": [{"symbol": "DEMO", "date": "2026-10-15"}],
  "missing_prices_total": 1
}
```

Ghi chú: giá mẫu ở `import-prices` chỉ có AAPL, MSFT, SPY, GLD. DEMO không có giá trong kho, nên ca 3 thiếu giá DEMO ở mọi phiên.

### 10.4 Hai ví dụ bán hết và rút hết (hai sổ độc lập)

Mỗi ví dụ dùng một danh mục riêng, không dùng chung giao dịch:

- **`Định giá: chỉ còn tiền mặt, đã bán hết DEMO`** (B1): nạp 1.000 ngày 13/10; mua 5 DEMO giá 100 phí 2 ngày 14/10; bán 2 DEMO giá 120 phí 1 ngày 15/10; bán nốt 3 DEMO giá 120 phí 0 ngày 15/10. Sổ dừng ở đây, chưa rút.
- **`Định giá: NAV về 0 sau khi rút hết`** (B2): B1, cộng rút 1.097 ngày 15/10. Sổ này là danh mục khác với B1, không chia sẻ giao dịch.

Hai ví dụ cùng ngày chốt 15/10 nhưng số liệu khác nhau, nên cần hai sổ. Xem mục 7, điểm 1.

### 10.5 Đối chiếu `/openapi.json` với hợp đồng

Bốn thao tác `getValuation`, `getPerformance`, `getAllocation`, `getPriceStatus`: mã HTTP (200, 401, 404, 422 cho bốn thao tác có tham số; 200, 401 cho `getPriceStatus`), tham số truy vấn và tham số bắt buộc đều khớp. Chỉ khác ở vị trí khai báo `portfolio_id`: runtime khai báo ở mức thao tác, hợp đồng khai báo ở mức đường dẫn. Ý nghĩa giống nhau.

### 10.6 Khai báo `as_of` trong `/openapi.json` (sửa trên nền `53af062`)

Ba thao tác `getValuation`, `getPerformance`, `getAllocation` dùng chung `AsOfQuery` trong `backend/app/api/v1/analytics.py`. Trước đó schema công bố là `anyOf [string, null]`, không có `format` và `pattern`, nên không khớp `components.parameters.AsOf`. Sau sửa, schema là chuỗi `format: date` với `pattern: ^[0-9]{4}-[0-9]{2}-[0-9]{2}$`, và `required: false`.

Khai báo hiện tại dùng `WithJsonSchema` (pydantic) trên `str | None`. Phiên bản trước dùng `json_schema_extra` trên `str`. Cả hai chỉ đổi schema công bố, không đổi kiểm tra. Ba handler giữ `= None`.

Hành vi HTTP không đổi. Ràng buộc định dạng vẫn do service kiểm tra sau xác thực và quyền sở hữu, nên `2026/10/15` vẫn trả 422 `field=as_of`, `code=invalid_format`. Bỏ qua `as_of` vẫn dùng phiên mặc định. Ngày cuối tuần vẫn lùi về phiên XNYS gần nhất trước đó.

Trích `/openapi.json` (tham số `as_of` của `getValuation`; `getPerformance` và `getAllocation` giống hệt):

```json
{"name": "as_of", "in": "query", "required": false, "description": "Ngày chốt YYYY-MM-DD. Bỏ qua thì là phiên có giá mới nhất.", "schema": {"type": "string", "format": "date", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "title": "As Of"}}
```

Kiểm chứng (trên bản sửa `WithJsonSchema`, trừ dòng đầu):

| Lệnh | Kết quả |
|---|---|
| `pytest tests/test_openapi_runtime_t11.py -k as_of` trên `53af062` (chưa sửa) | 3 failed (schema có `anyOf`), 6 passed |
| `pytest tests/test_openapi_runtime_t11.py` | 33 passed, 1 skipped (ca PostgreSQL) |
| `pytest tests/test_analytics_t11_params_pg.py tests/test_analytics_t11_pg.py tests/test_openapi_runtime_t11.py` có PostgreSQL | 93 passed. Gồm: mặc định, cuối tuần, `2026/10/15` → 422 `invalid_format`, `401 → 404 → 422`. |
| `pytest` toàn bộ không có PostgreSQL | 428 passed, 387 skipped |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 145 ví dụ nhúng, 80 ví dụ trong `mau/`, 19 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau. |

Chạy toàn bộ PostgreSQL (815 passed) được thực hiện ở commit `json_schema_extra`. Sau đổi sang `WithJsonSchema`, chỉ chạy các ca liên quan ở bảng trên.
