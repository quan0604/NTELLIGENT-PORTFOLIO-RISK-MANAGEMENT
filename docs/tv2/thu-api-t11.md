# Thử API định giá, hiệu suất và phân bổ (T11) bằng PowerShell

Kịch bản này dành cho TV1 và người nghiệm thu. Chạy sau khi đã làm theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md): PostgreSQL đang chạy, migration `head` (có `0003`), và đã nạp danh mục mã.

Giá trong kịch bản này là **giá mẫu** từ tệp `price_history_demo.csv`, nạp với cờ `--simulated`. Đây không phải dữ liệu thị trường. Vì vậy mọi phản hồi có giá đều có `is_simulated: true` và `price_source: "fixture"`.

## 1. Chuẩn bị

```powershell
cd backend
$env:PYTHONUTF8 = "1"
uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
```

`PYTHONUTF8` cần khi console Windows dùng bảng mã cp1258 hoặc cp1252: không đặt thì lệnh `seed-assets` có thể dừng với `UnicodeEncodeError` khi in tên tiếng Việt.

Lệnh `import-prices` cho 20 dòng (4 mã × 5 phiên, từ 13 đến 19/10/2026). Kết quả mong đợi: `status=success inserted=20 updated=0 unchanged=0 rejected_lines=0 missing=0`. Chạy lại lệnh thì `inserted=0 unchanged=20`.

Khởi động máy chủ ở cửa sổ khác:

```powershell
cd backend
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 2. Đăng nhập và lấy CSRF token

```powershell
$base = "http://127.0.0.1:8000"
$hdr = @{ Origin = "http://127.0.0.1:5173" }
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$body = @{ email = "thu.t11@example.com"; password = "mat-khau-thu-nghiem-10" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/register" -ContentType "application/json" -Body $body -Headers $hdr -WebSession $session | Out-Null
$login = Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/login" -ContentType "application/json" -Body $body -Headers $hdr -WebSession $session
$csrf = @{ "X-CSRF-Token" = $login.csrf_token }
```

Nếu máy thử đặt `COOKIE_SECURE=true`, cần HTTPS. Trên `127.0.0.1` dùng `COOKIE_SECURE=false` như trong `huong-dan-chay-dev.md`.

> **Bẫy PowerShell.** `-WebSession` giữ luôn các header đã gửi qua `-Headers`, kể cả `Idempotency-Key`. Sau mỗi yêu cầu có khóa gửi lại, chạy `$session.Headers.Remove("Idempotency-Key") | Out-Null` trước khi gửi yêu cầu tiếp theo. Nếu không, lệnh sau sẽ bị 409 `idempotency_key_reused` dù không gửi khóa. Đừng đặt tên biến là `$pid`: đó là biến có sẵn của PowerShell, không ghi đè được. Kịch bản này dùng `$portfolioId`.

## 3. Danh mục và giao dịch

```powershell
$pf = Invoke-RestMethod -Method Post -Uri "$base/api/v1/portfolios" -ContentType "application/json" -Body '{"name":"Thử T11"}' -Headers $csrf -WebSession $session
$portfolioId = $pf.id
$url = "$base/api/v1/portfolios/$portfolioId/transactions"

$deposit = @{ type = "deposit"; trade_date = "2026-10-13"; amount = "1000.00" } | ConvertTo-Json
$dh = @{ "X-CSRF-Token" = $login.csrf_token; "Idempotency-Key" = "nap-tien-thu-01" }
Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json" -Body $deposit -Headers $dh -WebSession $session | Out-Null
$session.Headers.Remove("Idempotency-Key") | Out-Null

$buy = @{ type = "buy"; trade_date = "2026-10-14"; symbol = "AAPL"; quantity = "5"; price = "100.00"; fee = "2.00" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json" -Body $buy -Headers $csrf -WebSession $session | Out-Null
```

Gửi lại lệnh nạp tiền với cùng khóa và cùng nội dung: phản hồi 201 và header `Idempotent-Replayed: true`, cùng `id`. Gửi cùng khóa với số tiền khác (ví dụ `999.00`): 409 `idempotency_key_reused`. Sau mỗi lần thử, nhớ `$session.Headers.Remove("Idempotency-Key")`.

## 4. Định giá, hiệu suất, phân bổ, trạng thái giá

> **Tiếng Việt trong PowerShell 5.1.** Server trả `Content-Type: application/json` không kèm charset. `Invoke-RestMethod` giải mã thiếu theo Latin-1, nên nhãn như `Cổ phiếu` hiện thành `Cá» phiáº¿u`. Đây là cách PowerShell hiển thị, không phải dữ liệu sai. Để đọc đúng:
>
> ```powershell
> $r = Invoke-WebRequest -UseBasicParsing -Uri "$base/api/v1/portfolios/$portfolioId/allocation?dimension=asset_type&as_of=2026-10-15" -WebSession $session
> [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
> ```

Định giá tại 15/10/2026:

```powershell
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$portfolioId/valuation?as_of=2026-10-15" -WebSession $session
```

Kết quả mong đợi (rút gọn):

| Trường | Giá trị |
|---|---|
| `nav` | `"1003.00"` |
| `cash` | `"498.00"` |
| `positions_value` | `"505.00"` |
| `unrealized_pnl` | `"3.00"` |
| `price_source` | `"fixture"`, `is_simulated` = `true` |
| `positions[0]` | `AAPL`, `quantity = "5"`, `price = "101.00"`, `price_date = "2026-10-15"`, `market_value = "505.00"`, `cost_basis = "502.00"` |

Hiệu suất, kỳ toàn bộ lịch sử (`ALL`):

```powershell
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$portfolioId/performance?period=ALL&as_of=2026-10-15" -WebSession $session
```

Kết quả mong đợi: `period = {type: "ALL", start: "2026-10-13", end: "2026-10-15"}`, `twr = {value: "0.30", unit: "percent", status: "ok", observations: 2}`, `net_cash_flow_total = "1000.00"`. Chuỗi `series` có ba điểm:

| Ngày | `nav` | `net_cash_flow` | `daily_return` (%) |
|---|---|---|---|
| 13/10 | `1000.00` | `1000.00` | `null` |
| 14/10 | `1008.00` | `0.00` | `0.80` |
| 15/10 | `1003.00` | `0.00` | `-0.50` |

`baseline` là `{date: "2026-10-12", nav: "0.00"}` vì không có lịch sử trước ngày đầu.

Phân bổ theo mã:

```powershell
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$portfolioId/allocation?dimension=symbol&as_of=2026-10-15" -WebSession $session
```

Kết quả mong đợi: `items = [{key: "AAPL", label: "AAPL", value: "505.00", weight: {value: "50.35", unit: "percent"}}]`, `cash = {value: "498.00", weight: {value: "49.65", unit: "percent"}}`. Tổng trọng số là 100,00. Với `dimension=asset_type`, nhóm là `key = "stock"`, `label = "Cổ phiếu"`. Với `dimension=sector`, nhóm là `key = "Information Technology"`. Cả hai đều cho `value = "505.00"`, trọng số 50,35%.

Trạng thái giá:

```powershell
Invoke-RestMethod -Uri "$base/api/v1/prices/status" -WebSession $session
```

Với dữ liệu mẫu, kết quả là `latest_session_date = "2026-10-19"`, `expected_session_date = "2026-11-13"`, `is_stale = true`. Phiên kỳ vọng là phiên làm việc gần nhất trước ngày hôm nay theo New York (lúc viết kịch bản: 16/11/2026, nên phiên kỳ vọng là 13/11/2026). Dữ liệu mẫu chỉ đến 19/10, nên báo "cũ". Dữ liệu thật sẽ khác khi đồng bộ đều đặn. `last_sync` có `status` và `finished_at` (UTC, kết thúc bằng `Z`). Lần chạy lỗi không có `last_error` trong phản hồi.

Không gửi `as_of` thì định giá lấy phiên có giá mới nhất (`19/10` với dữ liệu mẫu). Gửi `as_of=2026-10-17` (thứ Bảy) thì lùi về `16/10`, không báo lỗi. Gửi `as_of` đúng một phiên XNYS nhưng phiên đó chưa có giá của mã đang nắm giữ thì máy chủ vẫn giữ ngày đó và trả `data_status = missing_prices` kèm danh sách cặp (mã, ngày) thiếu, không lùi sang phiên khác.

## 5. Lỗi cần thấy

| Yêu cầu | Kết quả |
|---|---|
| `GET .../performance?period=WEEK` | 422 `validation_error`, `details[0] = {field: "period", code: "invalid_choice"}`. |
| `GET .../allocation` (không có `dimension`) | 422 `validation_error`, `details[0] = {field: "dimension", code: "required"}`. |
| `GET .../allocation?dimension=color` | 422, `field = dimension`, `code = invalid_choice`. |
| `GET .../valuation?as_of=2026/10/15` | 422, `field = as_of`, `code = invalid_format`. |
| `GET .../valuation?as_of=2026-11-17` (sau hôm nay theo New York, lúc viết kịch bản là 16/11/2026) | 422, `code = in_future`. |
| `GET .../valuation?as_of=2014-12-31` | 422, `code = out_of_range`. |
| Không gửi cookie (chưa đăng nhập) | 401 `unauthenticated`. |
| Mã danh mục không tồn tại | 404 `not_found`. |
| Danh mục của người khác | 404 `not_found`, kể cả khi tham số sai: kiểm tra quyền trước khi kiểm tra tham số. Ca này có trong PostgreSQL test, không thử tay. | |

Các dòng trên đã được thử tay với dữ liệu mẫu, trừ ca danh mục của người khác. Ca đó và toàn bộ bảng tham số nằm trong `backend/tests/test_analytics_t11_params_pg.py`.

## 6. Kiểm tra trước khi nghiệm thu

- Mỗi lệnh trong kịch bản trả đúng số như mục 4. Nếu số lệch, kiểm tra `import-prices` đã chạy đủ 20 dòng và danh mục có `AAPL`.
- Các con số phụ thuộc giá mẫu. Đổi giá trong CSV thì số cũng đổi.
