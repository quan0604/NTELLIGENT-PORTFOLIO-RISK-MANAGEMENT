# Thử API T05 (xác thực, hồ sơ rủi ro, danh mục)

Dành cho TV1. Tài liệu này chạy API thật trên PostgreSQL, không dùng dữ liệu giả. Hợp đồng nằm ở [openapi.yaml](../hop-dong/openapi.yaml). Phản hồi mẫu ở [mau/](../hop-dong/mau/).

Lệnh chạy được viết cho PowerShell trên Windows, từ thư mục gốc dự án.

## 1. Chuẩn bị PostgreSQL

Dự án dùng [compose.dev.yaml](../../compose.dev.yaml), PostgreSQL 17 chỉ mở trên `127.0.0.1`.

```powershell
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml exec postgres createdb -U iprm iprm_test
```

Lệnh `createdb` thứ hai chỉ cần chạy một lần, để tạo cơ sở dữ liệu cho kiểm thử.

> **Cổng 5432 đang bị chiếm.** Nếu máy đã có PostgreSQL khác dùng cổng 5432, đặt biến `IPRM_PG_PORT` trước khi chạy compose, ví dụ `$env:IPRM_PG_PORT = "5433"`. Khi đó `DATABASE_URL` trong `backend\.env` phải dùng cổng 5433.

## 2. Cấu hình backend

```powershell
cd backend
copy .env.example .env
```

Mở `backend\.env` và sửa ba dòng sau:

- `SECRET_KEY`: đặt một chuỗi dài bất kỳ. Tạo nhanh bằng `uv run --locked python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `COOKIE_SECURE=false`: cần cho chạy `http://127.0.0.1` không có HTTPS. Trình duyệt và PowerShell không lưu cookie `Secure` qua HTTP.
- `DATABASE_URL`: khớp cổng PostgreSQL ở mục 1.

File `.env` không được commit. `.gitignore` đã chặn.

## 3. Migration và khởi động API

```powershell
cd backend
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Kiểm tra API sống:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Kết quả đúng là `status : ok`. Health không cần DB.

Tạo tài khoản quản trị viên (nếu cần). Mật khẩu đọc từ biến `ADMIN_PASSWORD` hoặc nhắc nhập, không nhận qua tham số:

```powershell
cd backend
uv run --locked python -m app.cli create-admin --email quan.tri@example.com
```

## 4. Kịch bản thử với hai tài khoản

Các lệnh dưới đây dùng `Invoke-RestMethod`, có cookie và báo lỗi nguyên văn. Chạy trong một cửa sổ PowerShell. Mỗi tài khoản có một `WebRequestSession` riêng, như hai trình duyệt khác nhau.

Khai báo hàm phụ một lần:

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$origin = "http://127.0.0.1:5173"

function Invoke-Api {
    param([string]$Method, [string]$Path, $Body, $Session, [hashtable]$Headers = @{})
    $params = @{ Method = $Method; Uri = "$api$Path"; WebSession = $Session; Headers = $Headers }
    if ($null -ne $Body) {
        $params.ContentType = "application/json; charset=utf-8"
        $params.Body = ($Body | ConvertTo-Json -Depth 5 -Compress)
    }
    try {
        Invoke-RestMethod @params
    } catch {
        Write-Host ("HTTP " + [int]$_.Exception.Response.StatusCode) -ForegroundColor Yellow
        $_.ErrorDetails.Message
    }
}

$sessA = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$sessB = New-Object Microsoft.PowerShell.Commands.WebRequestSession
```

### Bước 1. Đăng ký hai tài khoản

Kết quả đúng: `201` với `user`, không có cookie. Đăng ký không tạo phiên.

```powershell
Invoke-Api POST /auth/register @{ email = "an.nguyen@example.com"; password = "matkhau-dai-va-an-toan" } $null @{ Origin = $origin }
Invoke-Api POST /auth/register @{ email = "binh.tran@example.com"; password = "mot-mat-khau-khac-an-toan" } $null @{ Origin = $origin }
```

Đăng ký lại cùng email trả `409 email_already_registered`. Email viết hoa chữ cái đầu cũng trả 409, vì email được chuẩn hóa chữ thường.

### Bước 2. Đăng nhập và lấy CSRF token

Kết quả đúng: `200` với `csrf_token`, và server đặt cookie `ipr_session`.

```powershell
$loginA = Invoke-Api POST /auth/login @{ email = "an.nguyen@example.com"; password = "matkhau-dai-va-an-toan" } $sessA @{ Origin = $origin }
$csrfA = $loginA.csrf_token
$loginB = Invoke-Api POST /auth/login @{ email = "binh.tran@example.com"; password = "mot-mat-khau-khac-an-toan" } $sessB @{ Origin = $origin }
$csrfB = $loginB.csrf_token
```

Tải lại trang thì gọi `GET /auth/me` để lấy lại `csrf_token`:

```powershell
Invoke-Api GET /auth/me $null $sessA
```

### Bước 3. An lưu hồ sơ rủi ro

Mọi yêu cầu ghi phải có header `X-CSRF-Token`.

```powershell
$profile = @{
    goal = "balanced_growth"; horizon_years = 10; volatility_tolerance = "medium"
    loss_tolerance_pct = "20.00"; liquidity_need = "low"; investment_style = "passive"
}
Invoke-Api PUT /profile/risk $profile $sessA @{ "X-CSRF-Token" = $csrfA }
Invoke-Api GET /profile/risk $null $sessA
```

Kết quả đúng: `risk_category` là `balanced`. Trước khi lưu, `GET /profile/risk` của tài khoản chưa có hồ sơ trả `404 risk_profile_not_set`.

Thử giá trị ngoài miền, ví dụ `horizon_years = 0`. Kết quả đúng: `422 validation_error`, `details` có `field = horizon_years`, `code = out_of_range`.

### Bước 4. Tạo danh mục của A

```powershell
$created = Invoke-Api POST /portfolios @{ name = "Danh mục dài hạn"; description = "Cổ phiếu và ETF nắm giữ nhiều năm" } $sessA @{ "X-CSRF-Token" = $csrfA }
$pidA = $created.id
Invoke-Api GET /portfolios $null $sessA
```

Tạo tên trùng, không phân biệt chữ hoa: `"danh mục DÀI HẠN"` trả `409 portfolio_name_taken`. Tên rỗng hoặc chỉ có khoảng trắng trả `422` với `field = name`, `code = required`.

### Bước 5. Tài khoản B không thấy danh mục của A

Đây là ca quan trọng nhất về phân tách dữ liệu. Kết quả đúng: lệnh đầu tiên (danh sách của B) trả `200` với `items: []`. Ba lệnh còn lại nhắm vào danh mục của A hoặc một ID không tồn tại, đều trả `404 not_found` cùng hình dạng.

```powershell
Invoke-Api GET /portfolios $null $sessB
Invoke-Api GET "/portfolios/$pidA" $null $sessB
Invoke-Api PATCH "/portfolios/$pidA" @{ name = "B đổi tên" } $sessB @{ "X-CSRF-Token" = $csrfB }
Invoke-Api GET "/portfolios/00000000-0000-4000-8000-000000000000" $null $sessB
```

- Danh sách của B là `items : []`.
- `GET` và `PATCH` bằng ID thật của A đều `404`.
- ID không tồn tại cũng `404`, cùng nội dung.

Kiểm tra A vẫn giữ nguyên:

```powershell
Invoke-Api GET "/portfolios/$pidA" $null $sessA
```

Tên vẫn là `Danh mục dài hạn`.

### Bước 6. Ghi thiếu hoặc sai CSRF

Kết quả đúng ở cả ba lệnh: `403 csrf_failed`.

```powershell
Invoke-Api POST /portfolios @{ name = "Thiếu CSRF" } $sessA
Invoke-Api POST /portfolios @{ name = "Sai CSRF" } $sessA @{ "X-CSRF-Token" = $csrfB }
Invoke-Api PUT /profile/risk $profile $sessA @{ "X-CSRF-Token" = "chuoi-sai" }
```

Dùng CSRF của B cho phiên của A cũng bị từ chối. Mỗi CSRF token chỉ gắn với một phiên.

### Bước 7. Đăng xuất rồi dùng lại cookie cũ

Lưu lại mã phiên trước khi đăng xuất:

```powershell
$oldToken = $sessA.Cookies.GetCookies($api)["ipr_session"].Value
Invoke-Api POST /auth/logout $null $sessA @{ "X-CSRF-Token" = $csrfA }
```

Kết quả đúng: `204`, không có nội dung. Cookie phía trình duyệt bị xóa.

Gửi lại đúng cookie cũ:

```powershell
Invoke-Api GET /auth/me $null $null @{ Cookie = "ipr_session=$oldToken" }
```

Kết quả đúng: `401 session_expired`. Đây là cách giao diện biết cần đưa người dùng về màn hình đăng nhập.

### Bước 8. Khóa tạm sau năm lần sai

Kết quả đúng: lần 1 đến 5 trả `401 invalid_credentials`. Lần 6, kể cả đúng mật khẩu, trả `429 too_many_attempts` với `retry_after_seconds` (900 giây mặc định) và header `Retry-After`.

```powershell
1..6 | ForEach-Object {
    Invoke-Api POST /auth/login @{ email = "binh.tran@example.com"; password = "sai-mat-khau" } (New-Object Microsoft.PowerShell.Commands.WebRequestSession) @{ Origin = $origin }
}
```

Sau khi đăng nhập bị khóa, B phải đợi hết thời gian khóa (mặc định 15 phút) mới đăng nhập được. Không có lệnh mở khóa thủ công trong bản này.

## 5. Thông điệp lỗi giao diện cần xử lý

Mọi lỗi có cùng hình dạng: `error.code`, `error.message`, `error.details`, `error.request_id`. Giao diện rẽ nhánh theo `code`, không theo `message`.

| `code` | HTTP | Khi nào | Gợi ý xử lý |
|---|---|---|---|
| `unauthenticated` | 401 | Không có cookie | Về màn hình đăng nhập |
| `session_expired` | 401 | Hết hạn, đã đăng xuất, hoặc cookie không hợp lệ | Thông báo phiên hết hạn, về đăng nhập |
| `invalid_credentials` | 401 | Sai email hoặc mật khẩu | Thông báo chung |
| `too_many_attempts` | 429 | Đăng nhập sai nhiều lần | Hiện thời gian chờ từ `retry_after_seconds` |
| `csrf_failed` | 403 | Thiếu hoặc sai `X-CSRF-Token` (ghi có phiên), hoặc `Origin` lạ khi đăng ký và đăng nhập | Tải lại `/auth/me` rồi thử lại |
| `not_found` | 404 | Danh mục không tồn tại hoặc không thuộc bạn | Hiện không tìm thấy |
| `risk_profile_not_set` | 404 | Chưa lưu hồ sơ rủi ro | Hiện form trống |
| `email_already_registered` | 409 | Email đã có tài khoản | Gợi ý đăng nhập |
| `portfolio_name_taken` | 409 | Trùng tên danh mục | Báo tại trường tên |
| `validation_error` | 422 | Dữ liệu sai | Báo tại từng `details[].field` |
| `internal_error` | 500 | Lỗi không lường trước | Hiện "thử lại sau", ghi `request_id` |

Mã chi tiết trong `details[].code`: `required`, `too_short`, `too_long`, `invalid_format`, `out_of_range`, `invalid_choice`, `unknown_field`, `same_as_email`.

`request_id` có dạng `req_` cộng 12 ký tự, cũng nằm trong header `X-Request-ID`. Khi báo lỗi, gửi kèm `request_id` để tìm trong log.

## 6. Ghi chú về phạm vi

- `transaction_count` luôn là `0` ở T05. Sẽ có số thật khi T08 có bảng giao dịch.
- Danh mục chưa có thao tác xóa, đúng ERD.
- Chưa có đổi mật khẩu, quên mật khẩu, xác minh email. Không thuộc phạm vi T05.
- Không có endpoint `/admin/*` ở T05.
