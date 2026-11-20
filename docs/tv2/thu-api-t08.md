# Thử API giao dịch và nắm giữ (T08) bằng PowerShell

Kịch bản này dành cho TV1 và người nghiệm thu. Chạy sau khi đã làm theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md): PostgreSQL đang chạy, migration `head`, và đã nạp danh mục mã.

Các bước dùng một phiên đăng nhập, lấy CSRF token từ phản hồi đăng nhập và gửi kèm mọi yêu cầu ghi. Mật khẩu chỉ là mẫu cho máy thử cục bộ.

## 1. Chuẩn bị

```powershell
cd backend
uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
uv run --locked python -m app.cli create-admin --email quan.tri@example.com
```

Khởi động máy chủ ở cửa sổ khác:

```powershell
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 2. Đăng nhập và lấy CSRF token

```powershell
$base = "http://127.0.0.1:8000"
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$body = @{ email = "thu.nghiem@example.com"; password = "mat-khau-thu-nghiem-10" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/register" -ContentType "application/json" -Body $body -Headers @{ Origin = "http://127.0.0.1:5173" } -WebSession $session | Out-Null
$login = Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/login" -ContentType "application/json" -Body $body -Headers @{ Origin = "http://127.0.0.1:5173" } -WebSession $session
$csrf = @{ "X-CSRF-Token" = $login.csrf_token }
```

Nếu máy thử đặt `COOKIE_SECURE=true`, cần HTTPS. Trên `127.0.0.1` dùng `COOKIE_SECURE=false` như trong `huong-dan-chay-dev.md`.

## 3. Danh mục và danh mục đầu tư

```powershell
Invoke-RestMethod -Uri "$base/api/v1/assets?q=dem" -WebSession $session
$pf = Invoke-RestMethod -Method Post -Uri "$base/api/v1/portfolios" -ContentType "application/json" -Body '{"name":"Thử T08"}' -Headers $csrf -WebSession $session
$pid = $pf.id
```

Kết quả mong đợi: danh sách chỉ có `DEMO`. `q=%` trả danh sách rỗng, vì `%` là ký tự thường.

## 4. Nạp tiền và mua, có khóa gửi lại

```powershell
$deposit = @{ type = "deposit"; trade_date = "2026-10-13"; amount = "1000.00" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/v1/portfolios/$pid/transactions" -ContentType "application/json" -Body $deposit -Headers ($csrf + @{ "Idempotency-Key" = "nap-tien-thu-01" }) -WebSession $session

$buy = @{ type = "buy"; trade_date = "2026-10-14"; symbol = "DEMO"; quantity = "5"; price = "100.00"; fee = "2.00" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/v1/portfolios/$pid/transactions" -ContentType "application/json" -Body $buy -Headers $csrf -WebSession $session
```

Gửi lại lệnh nạp tiền với cùng `Idempotency-Key` và cùng nội dung: phản hồi vẫn là 201 với cùng `id`, và có header `Idempotent-Replayed: true`. Gửi cùng khóa với nội dung khác: 409 `idempotency_key_reused`.

> **Bẫy `WebSession`.** `-WebSession` giữ các header đã gửi qua `-Headers`, kể cả `Idempotency-Key`. Sau bước này, chạy `$session.Headers.Remove("Idempotency-Key") | Out-Null` trước khi gửi yêu cầu không có khóa, nếu không sẽ nhận 409 `idempotency_key_reused` dù không gửi khóa.

## 5. Lỗi cần thấy

| Thao tác | Kết quả mong đợi |
|---|---|
| Mua ngày `2026-09-07` (Labor Day) | 422 `validation_error`, `details[0].code = non_trading_session`, `field = trade_date`. |
| Nạp tiền ngày `2026-10-17` (thứ Bảy) | 201, giữ nguyên `trade_date`. |
| Rút 130 khi có 100 | 409 `insufficient_cash`, `field = amount`, `transaction_id = null`. |
| Bán 6 khi chỉ có 5 | 409 `insufficient_quantity`, `field = quantity`, `symbol = DEMO`. |
| Ngày `2026-11-17` (tương lai theo New York) | 422 `in_future`. |
| Đơn giá `10.12345` | 422 `too_many_decimals`, `field = price`. |
| Mua `quantity = 0.000001`, `price = 0.0001` | 422 `out_of_range`, `field = quantity`. |
| Mua khi chưa đăng nhập | 401. Không gửi `X-CSRF-Token`: 403 `csrf_failed`. |

## 6. Nắm giữ

```powershell
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$pid/holdings?as_of=2026-10-15" -WebSession $session
```

Kết quả mong đợi với chuỗi trên: `cash = "498.00"`, `positions` có `DEMO` với số lượng `5`, `cost_basis = "502.00"`, `average_cost = "100.40"`. Bỏ qua `as_of` thì lấy ngày hôm nay theo giờ New York. `as_of` tương lai hoặc trước `2015-01-01` trả 422.

## 7. Danh sách và số đếm

```powershell
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$pid/transactions?limit=2&offset=0" -WebSession $session
Invoke-RestMethod -Uri "$base/api/v1/portfolios/$pid" -WebSession $session
```

Danh sách sắp theo `(trade_date, sequence)`. `transaction_count` của danh mục bằng số giao dịch đã ghi.
