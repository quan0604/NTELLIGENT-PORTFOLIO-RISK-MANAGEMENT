# Kịch bản kiểm bảo mật chạy lại được qua biên HTTPS (T17-IMP-2, mục 7).
#
#   .\kiem-tra-bao-mat.ps1
#   .\kiem-tra-bao-mat.ps1 -BaseUrl https://localhost:9443
#
# Năm ca, mỗi ca có kiểm âm (phải phân biệt được với trường hợp bị chặn):
#   (a) Dùng lại cookie sau khi đăng xuất phải nhận 401. Kiểm âm: cùng cookie trước khi đăng xuất nhận 200.
#   (b) Người dùng B đọc danh mục của A phải nhận 404. Kiểm âm: A đọc danh mục của mình nhận 200.
#   (c) POST thiếu X-CSRF-Token phải nhận 403. Kiểm âm: cùng yêu cầu có CSRF nhận 201.
#   (d) Nhiều lần đăng nhập sai liên tiếp nhận 429 JSON có retry_after_seconds (tài khoản tồn tại và
#       email không tồn tại). Kiểm âm: lần đầu vẫn nhận 401 của ứng dụng. Kịch bản chỉ khẳng định 429 do
#       Nginx; khác biệt 429 của ứng dụng giữa hai loại tài khoản chưa sửa ở lượt này (thuộc T17-IMP-3).
#   (e) Thân yêu cầu 65 KB nhận 413 JSON. Kiểm âm: thân 60 KB không bị 413.
#
# In PASS/FAIL từng bước, thoát khác 0 nếu có bước FAIL. Không in cookie hay mật khẩu.
# Chạy được với Windows PowerShell 5.1. Ghi chú: giới hạn đăng nhập của Nginx tính theo IP mà Nginx thấy.
# Dưới Docker Desktop/WSL, địa chỉ này là cổng bridge, nên mọi lần chạy từ máy host dùng chung một "bucket";
# kịch bản chờ bucket nạp lại trước ca (d) để chạy lại được.

param(
    [string]$BaseUrl = "https://localhost:8443"
)

$ErrorActionPreference = "Stop"
[System.Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
$origin = $BaseUrl.TrimEnd('/')
$uri = [Uri]$origin
$runId = [DateTime]::UtcNow.ToString("yyyyMMddHHmmss")
$password = "mat-khau-bao-mat-2026"
$script:Failures = 0
$script:Steps = 0

function Write-Result([string]$Name, [bool]$Ok, [string]$Detail = "") {
    $script:Steps++
    if ($Ok) {
        Write-Output ("PASS  {0}" -f $Name)
    } else {
        Write-Output ("FAIL  {0}  ({1})" -f $Name, $Detail)
        $script:Failures++
    }
}

function Test-Value([string]$Name, $Actual, $Expected) {
    $actualText = if ($null -eq $Actual) { "<null>" } else { "$Actual" }
    $expectedText = if ($null -eq $Expected) { "<null>" } else { "$Expected" }
    Write-Result $Name ($actualText -ceq $expectedText) "mong đợi=$expectedText, thực tế=$actualText"
}

function New-Session {
    return New-Object Microsoft.PowerShell.Commands.WebRequestSession
}

function Invoke-Http([string]$Method, [string]$Path, [object]$Body, [hashtable]$Headers, $Session) {
    $parameters = @{
        Method          = $Method
        Uri             = "$origin$Path"
        WebSession      = $Session
        UseBasicParsing = $true
        ErrorAction     = "Stop"
    }
    if ($null -ne $Body) {
        $parameters.ContentType = "application/json"
        $parameters.Body = $Body
    }
    if ($Headers) {
        $parameters.Headers = $Headers
    }
    try {
        return Invoke-WebRequest @parameters
    } catch {
        $response = $_.Exception.Response
        if ($null -eq $response) { throw }
        # PowerShell 5.1 đặt thân phản hồi lỗi trong ErrorDetails; stream có thể đã bị đọc hết.
        $content = $_.ErrorDetails.Message
        if (-not $content) {
            $stream = $response.GetResponseStream()
            if ($null -ne $stream) {
                $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)
                $content = $reader.ReadToEnd()
                $reader.Close()
            }
        }
        $headers = @{}
        foreach ($key in $response.Headers.AllKeys) { $headers[$key] = $response.Headers[$key] }
        return [pscustomobject]@{
            StatusCode = [int]$response.StatusCode
            Content    = $content
            Headers    = $headers
        }
    }
}

function Get-Json($Response) {
    return $Response.Content | ConvertFrom-Json
}

function Get-ErrorCode($Response) {
    try {
        return (Get-Json $Response).error.code
    } catch {
        return ""
    }
}

function Register-And-Login([string]$Email, $Session) {
    $body = @{ email = $Email; password = $password } | ConvertTo-Json
    $register = Invoke-Http -Method Post -Path "/api/v1/auth/register" -Body $body -Headers @{ Origin = $origin } -Session $Session
    if ($register.StatusCode -ne 201) {
        throw "Không đăng ký được $Email (HTTP $($register.StatusCode))."
    }
    $login = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $body -Headers @{ Origin = $origin } -Session $Session
    if ($login.StatusCode -ne 200) {
        throw "Không đăng nhập được $Email (HTTP $($login.StatusCode))."
    }
    $json = Get-Json $login
    return @{ Session = $Session; Csrf = $json.csrf_token }
}

Write-Output "Kiểm bảo mật qua $origin"

# ================================================================ (a) cookie sau đăng xuất
$userA = Register-And-Login -Email "bao-mat.a.$runId@example.com" -Session (New-Session)
$meBefore = Invoke-Http -Method Get -Path "/api/v1/auth/me" -Body $null -Headers $null -Session $userA.Session
Test-Value "a. kiểm âm: cookie còn hiệu lực trước đăng xuất" $meBefore.StatusCode 200

$cookie = $userA.Session.Cookies.GetCookies($uri)["ipr_session"].Value
Write-Result "a. lấy được cookie phiên" ([bool]$cookie) "không có cookie ipr_session"

$logout = Invoke-Http -Method Post -Path "/api/v1/auth/logout" -Body $null -Headers @{ "X-CSRF-Token" = $userA.Csrf } -Session $userA.Session
Test-Value "a. đăng xuất" $logout.StatusCode 204

$staleSession = New-Session
$staleCookie = New-Object System.Net.Cookie("ipr_session", $cookie, "/", $uri.Host)
$staleCookie.Secure = $true
$staleSession.Cookies.Add($staleCookie)
$meAfter = Invoke-Http -Method Get -Path "/api/v1/auth/me" -Body $null -Headers $null -Session $staleSession
Test-Value "a. dùng lại cookie sau đăng xuất nhận 401" $meAfter.StatusCode 401
$codeAfter = Get-ErrorCode $meAfter
Write-Result "a. mã lỗi 401 là unauthenticated hoặc session_expired" ($codeAfter -in @("unauthenticated", "session_expired")) "mã=$codeAfter"

# ================================================================ (b) người dùng B đọc danh mục của A
$userC = Register-And-Login -Email "bao-mat.c.$runId@example.com" -Session (New-Session)
$userD = Register-And-Login -Email "bao-mat.d.$runId@example.com" -Session (New-Session)

$created = Invoke-Http -Method Post -Path "/api/v1/portfolios" -Body '{"name":"Danh mục của C"}' -Headers @{ "X-CSRF-Token" = $userC.Csrf } -Session $userC.Session
$createdJson = Get-Json $created
$portfolioId = $createdJson.id
Test-Value "b. C tạo danh mục nhận 201" $created.StatusCode 201

$readOwn = Invoke-Http -Method Get -Path "/api/v1/portfolios/$portfolioId" -Body $null -Headers $null -Session $userC.Session
Test-Value "b. kiểm âm: C đọc danh mục của mình nhận 200" $readOwn.StatusCode 200

$readOther = Invoke-Http -Method Get -Path "/api/v1/portfolios/$portfolioId" -Body $null -Headers $null -Session $userD.Session
Test-Value "b. D đọc danh mục của C nhận 404" $readOther.StatusCode 404
Test-Value "b. mã lỗi not_found" (Get-ErrorCode $readOther) "not_found"

# ================================================================ (c) thiếu CSRF
# PowerShell giữ header của -Headers trong WebSession; xóa để yêu cầu sau thật sự THIẾU X-CSRF-Token.
$userC.Session.Headers.Clear()
$noCsrf = Invoke-Http -Method Post -Path "/api/v1/portfolios" -Body '{"name":"Thieu CSRF"}' -Headers $null -Session $userC.Session
Test-Value "c. POST thiếu X-CSRF-Token nhận 403" $noCsrf.StatusCode 403
Test-Value "c. mã lỗi csrf_failed" (Get-ErrorCode $noCsrf) "csrf_failed"

$withCsrf = Invoke-Http -Method Post -Path "/api/v1/portfolios" -Body '{"name":"Co CSRF"}' -Headers @{ "X-CSRF-Token" = $userC.Csrf } -Session $userC.Session
Test-Value "c. kiểm âm: cùng yêu cầu có CSRF nhận 201" $withCsrf.StatusCode 201

# ================================================================ (d) đăng nhập sai liên tiếp
Write-Output "Ghi chú: 429 của ứng dụng cho tài khoản tồn tại vẫn khác email không tồn tại (Retry-After 900"
Write-Output "so với không có). Khác biệt này chưa sửa ở T17-IMP-2, thuộc T17-IMP-3; kịch bản chỉ khẳng định 429 do Nginx."

$lockedEmail = "bao-mat.d.$runId@example.com"  # đã đăng ký ở ca (b)
$wrongBody = @{ email = $lockedEmail; password = "sai-mat-khau-2026" } | ConvertTo-Json
$attemptSession = New-Session
$saw429 = $null
$statuses = @()
for ($i = 1; $i -le 8; $i++) {
    $attempt = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $wrongBody -Headers @{ Origin = $origin } -Session $attemptSession
    $statuses += $attempt.StatusCode
    if ($attempt.StatusCode -eq 429) {
        $saw429 = $attempt
        break
    }
}
Write-Output ("d. chuỗi mã cho tài khoản tồn tại: {0}" -f ($statuses -join ", "))
Test-Value "d. kiểm âm: lần sai đầu tiên nhận 401" $statuses[0] 401
Write-Result "d. tài khoản tồn tại nhận 429" ($null -ne $saw429) "không gặp 429"
if ($null -ne $saw429) {
    $json429 = Get-Json $saw429
    Test-Value "d. 429 có retry_after_seconds" ([bool]$json429.error.retry_after_seconds) $true
    Test-Value "d. 429 JSON có mã too_many_attempts" $json429.error.code "too_many_attempts"
    if ([int]$json429.error.retry_after_seconds -eq 900) {
        Write-Output "Ghi chú: lần 429 này do ứng dụng (retry_after_seconds=900), đúng khác biệt đã biết."
    }
}

# Chờ bucket limit_req nạp lại để ca email không tồn tại thấy được các lần 401 thật của ứng dụng.
Write-Output "Chờ 65 giây để giới hạn đăng nhập của Nginx nạp lại..."
Start-Sleep -Seconds 65

$unknownEmail = "khong-ton-tai.$runId@example.com"
$unknownBody = @{ email = $unknownEmail; password = "sai-mat-khau-2026" } | ConvertTo-Json
$unknownSession = New-Session
$unknownStatuses = @()
$unknown429 = $null
for ($i = 1; $i -le 12; $i++) {
    $attempt = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $unknownBody -Headers @{ Origin = $origin } -Session $unknownSession
    $unknownStatuses += $attempt.StatusCode
    if ($attempt.StatusCode -eq 429) {
        $unknown429 = $attempt
        break
    }
}
Write-Output ("d. chuỗi mã cho email không tồn tại: {0}" -f ($unknownStatuses -join ", "))
Test-Value "d. kiểm âm: email không tồn tại vẫn nhận 401 trước khi bị chặn" $unknownStatuses[0] 401
Write-Result "d. email không tồn tại nhận 429" ($null -ne $unknown429) "không gặp 429"
if ($null -ne $unknown429) {
    $unknownJson = Get-Json $unknown429
    Test-Value "d. 429 của Nginx có retry_after_seconds=12" $unknownJson.error.retry_after_seconds 12
    Test-Value "d. 429 của Nginx có mã too_many_attempts" $unknownJson.error.code "too_many_attempts"
    Write-Output "Ghi chú: lần 429 của email không tồn tại là do Nginx (retry_after_seconds=12)."
}

# ================================================================ (e) thân yêu cầu quá lớn
$bigBody = '{"email":"' + ("a" * 66000) + '","password":"x"}'
$big = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $bigBody -Headers @{ Origin = $origin } -Session (New-Session)
Test-Value "e. thân 65 KB nhận 413" $big.StatusCode 413
Test-Value "e. mã lỗi payload_too_large" (Get-ErrorCode $big) "payload_too_large"

$smallBody = '{"email":"' + ("a" * 60000) + '","password":"x"}'
$small = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $smallBody -Headers @{ Origin = $origin } -Session (New-Session)
Write-Result "e. kiểm âm: thân 60 KB không bị 413" ($small.StatusCode -ne 413) "HTTP $($small.StatusCode)"

# ================================================================ tổng hợp
Write-Output ""
Write-Output "Tổng hợp: $($script:Steps - $script:Failures)/$($script:Steps) bước PASS."
if ($script:Failures -gt 0) {
    Write-Output "Có $($script:Failures) bước FAIL."
    exit 1
}
Write-Output "Kịch bản bảo mật hoàn tất."
exit 0
