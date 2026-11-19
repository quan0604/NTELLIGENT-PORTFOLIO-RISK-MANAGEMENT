# Thử đồng bộ giá Twelve Data qua API admin (T11-2) bằng PowerShell

Kịch bản này dành cho TV1 và người nghiệm thu. Chạy sau khi đã làm theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md): PostgreSQL đang chạy, migration `head` (có `0004`), và đã nạp danh mục.

Kịch bản dùng tài khoản **quản trị**. Tài khoản đăng ký thường có vai trò `user` và sẽ nhận 403 ở mọi route admin.

## 1. Chuẩn bị

Đăng ký một tài khoản thử, rồi nâng nó lên `admin` trực tiếp trong CSDL. API không có đường nâng quyền.

```powershell
cd backend
$env:PYTHONUTF8 = "1"
uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
```

```bash
docker exec -i iprm-t11-pg psql -U iprm -d iprm -c "UPDATE users SET role = 'admin' WHERE email = 'admin.t11-2@example.com';"
```

Khởi động máy chủ ở cửa sổ khác, **không** đặt khóa Twelve Data cho lần chạy đầu tiên:

```powershell
cd backend
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Biến `TWELVE_DATA_API_KEY` là tùy chọn. Nếu không đặt, mọi `POST /api/v1/admin/price-sync` trả `503 price_provider_not_configured` và không tạo dòng nào. Đây là hành vi đúng, không phải lỗi khởi động.

## 2. Đăng nhập và lấy CSRF token

```powershell
$base = "http://127.0.0.1:8000"
$hdr = @{ Origin = "http://127.0.0.1:5173" }
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$body = @{ email = "admin.t11-2@example.com"; password = "mat-khau-thu-nghiem-10" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/register" -ContentType "application/json" -Body $body -Headers $hdr -WebSession $session | Out-Null
$login = Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/login" -ContentType "application/json" -Body $body -Headers $hdr -WebSession $session
$csrf = @{ "X-CSRF-Token" = $login.csrf_token }
```

Chỉ gửi `X-CSRF-Token` cho các yêu cầu ghi. Đăng nhập lại thì lấy token mới.

## 3. Không có khóa: 503 và không tạo lượt

```powershell
$body = @{ symbols = @("AAPL"); start = "2026-10-13"; end = "2026-10-15" } | ConvertTo-Json
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/v1/admin/price-sync" -ContentType "application/json" -Body $body -Headers $csrf -WebSession $session
} catch {
  $_.ErrorDetails.Message
}
```

Kết quả mong đợi: HTTP `503`, `error.code` là `price_provider_not_configured`. Sau đó:

```powershell
Invoke-RestMethod -Uri "$base/api/v1/admin/price-sync-runs" -WebSession $session
```

Danh sách rỗng, vì lỗi 503 không tạo dòng `price_sync_runs`.

## 4. Chạy thử với khóa (tùy chọn)

Đặt khóa trong cửa sổ máy chủ, khởi động lại máy chủ, rồi đăng nhập lại như mục 2. Khóa chỉ đọc từ môi trường phía máy chủ. Không đưa khóa vào thân yêu cầu, không ghi khóa vào tài liệu hay commit.

```powershell
$env:TWELVE_DATA_API_KEY = "<khoa-that-cua-ban>"
```

Gửi yêu cầu với khoảng hẹp:

```powershell
$body = @{ symbols = @("AAPL"); start = "2026-10-13"; end = "2026-10-15" } | ConvertTo-Json
$accepted = Invoke-RestMethod -Method Post -Uri "$base/api/v1/admin/price-sync" -ContentType "application/json" -Body $body -Headers $csrf -WebSession $session
$accepted | Format-List id, status, started_at, requested_start, requested_end, symbols_requested
```

Kết quả mong đợi: `202`, `status` là `running`, `finished_at` và `last_error` là rỗng, `requested_start` và `requested_end` đúng như đã gửi. Lượt chạy tiếp tục ở nền, nên đợi vài giây rồi xem lại:

```powershell
Start-Sleep -Seconds 5
$runs = Invoke-RestMethod -Uri "$base/api/v1/admin/price-sync-runs?limit=5" -WebSession $session
$runs.items[0] | Format-List id, status, finished_at, records_upserted, records_rejected, missing, last_error
```

Trạng thái cuối là `success`, `partial` hoặc `failed`. Số đếm và `last_error` được ghi vào cùng bản ghi `id` ở trên. Nếu khóa sai hoặc không có mạng, lượt sẽ `failed` với `last_error` chỉ chứa tên lớp lỗi, không chứa khóa.

Kiểm tra trạng thái giá:

```powershell
Invoke-RestMethod -Uri "$base/api/v1/prices/status" -WebSession $session
```

## 5. Ba lỗi nghiệp vụ thường gặp (không cần khóa)

Mỗi lệnh dưới đây trả 422 và không tạo lượt. Đọc `error.details` để xem trường và mã lỗi.

```powershell
# Chỉ có start: thiếu end, trả 422 required ở end
$b = @{ start = "2026-10-01" } | ConvertTo-Json
# Mã không có trong danh mục: 422 unknown_symbol ở symbols
$b = @{ symbols = @("ZZZZ"); start = "2026-10-13"; end = "2026-10-15" } | ConvertTo-Json
# Ngày kết thúc sau hôm nay (giờ New York): 422 in_future ở end
$b = @{ symbols = @("AAPL"); start = "2026-10-13"; end = "2099-01-01" } | ConvertTo-Json
# Ngày không phải phiên XNYS (7/9/2026 là ngày Lao động): 422 not_xnys_session ở start
$b = @{ symbols = @("AAPL"); start = "2026-09-07"; end = "2026-10-15" } | ConvertTo-Json
# Trường lạ trong thân, kể cả khóa API: 422 unknown_field ở api_key. Khóa không bao giờ đọc từ thân.
$b = @{ symbols = @("AAPL"); start = "2026-10-13"; end = "2026-10-15"; api_key = "khong-dung" } | ConvertTo-Json
```

Gửi từng `$b` với cùng cách như mục 4, hoặc dùng `try/catch` như mục 3.

## 6. Kiểm tra giới hạn và quyền

```powershell
# limit ngoài 1..100: 422 out_of_range ở limit, message "Giới hạn từ 1 đến 100."
Invoke-RestMethod -Uri "$base/api/v1/admin/price-sync-runs?limit=101" -WebSession $session
```

Người dùng không phải admin gửi `POST` nhận `403 forbidden`. Yêu cầu không đăng nhập nhận `401 unauthenticated`. `POST` thiếu `X-CSRF-Token` nhận `403 csrf_failed`.

## 7. Dọn dẹp

Không cần xóa dữ liệu thử. Nếu muốn bắt đầu lại từ đầu, dùng database `iprm_test` riêng cho bài thử này và tạo lại như mục `huong-dan-chay-dev.md`.
