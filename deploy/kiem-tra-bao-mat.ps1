# Kịch bản kiểm bảo mật chạy lại được qua biên HTTPS (T17-IMP-2, mục 7) gồm hai phần:
#   v1: bảy ca cố định dưới đây;
#   v2: deploy\qa\security-v2.py (cần Python 3 trên máy chạy), 20 ca, mỗi ca có kiểm âm.
#
#   .\kiem-tra-bao-mat.ps1
#   .\kiem-tra-bao-mat.ps1 -BaseUrl https://localhost:9443 -CaPem C:\duong-dan\edge-cert.pem
#
# Bảy ca v1, mỗi ca có kiểm âm (phải phân biệt được với trường hợp bị chặn):
#   (a) Dùng lại cookie sau khi đăng xuất phải nhận 401. Kiểm âm: cùng cookie trước khi đăng xuất nhận 200.
#   (b) Người dùng B đọc danh mục của A phải nhận 404. Kiểm âm: A đọc danh mục của mình nhận 200.
#   (c) POST thiếu X-CSRF-Token phải nhận 403. Kiểm âm: cùng yêu cầu có CSRF nhận 201.
#   (d) Nhiều lần đăng nhập sai liên tiếp: tài khoản có thật và email không tồn tại đều nhận 5 lần 401 rồi
#       429 của ỨNG DỤNG với cùng retry_after_seconds (dung sai 1 giây). Kiểm âm: lần sai đầu tiên là 401.
#   (e) Thân yêu cầu 65 KB nhận 413 JSON. Kiểm âm: thân 60 KB không bị 413.
#   (f) Người dùng khác gọi GET /risk của danh mục không phải của mình nhận 404. Kiểm âm: chủ danh mục nhận 200.
#   (g) Người dùng thường gọi GET /admin/users nhận 403. Kiểm âm: quản trị viên nhận 200.
#
# In PASS/FAIL từng bước. Thoát khác 0 nếu có bước FAIL ở v1 HOẶC ở v2 (security-v2.py).
# Không in cookie, mật khẩu hay token.
# Chạy được với Windows PowerShell 5.1 và pwsh (pwsh bỏ qua kiểm chứng chỉ bằng -SkipCertificateCheck).
#
# Ghi chú: giới hạn đăng nhập của Nginx tính theo IP mà Nginx thấy. Dưới Docker Desktop/WSL, địa chỉ này là cổng
# bridge, nên mọi lần chạy từ máy host dùng chung một "bucket"; kịch bản chờ bucket nạp lại trước ca (d) và trước
# lần đăng nhập quản trị để chạy lại được.
#
# Đầu vào:
#   -AdminPassword / ADMIN_PASSWORD: ca (g) cần tài khoản quản trị do demo-seed tạo.
#   -QaPassword / QA_PASSWORD: mật khẩu cho phần v2 (không có thì phần v2 báo FAIL).
#   -CaPem / SSL_CERT_FILE: chứng chỉ edge (tự ký) để Python tin cậy; TLS của phần v2 vẫn được kiểm.
#   -Python: đường dẫn python.exe (mặc định tự tìm python, rồi py -3).
#   -ProjectName: tên compose project của stack cần kiểm (mặc định iprm-demo). Phần v2 truyền xuống --project,
#    nên chạy trên project khác (ví dụ iprm-v2ci) thì phải truyền đúng tên đó.

param(
    [string]$BaseUrl = "https://localhost:8443",
    [string]$AdminEmail = "admin@example.com",
    [string]$AdminPassword = $env:ADMIN_PASSWORD,
    [string]$QaPassword = $env:QA_PASSWORD,
    [string]$CaPem = "",
    [string]$Python = "",
    [string]$ProjectName = "iprm-demo"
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
    if ($PSVersionTable.PSEdition -eq "Core") {
        # pwsh không dùng ServicePointManager; bỏ kiểm chứng chỉ cho chứng chỉ tự ký của edge.
        $parameters.SkipCertificateCheck = $true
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
            try {
                $stream = $response.GetResponseStream()
                if ($null -ne $stream) {
                    $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)
                    $content = $reader.ReadToEnd()
                    $reader.Close()
                }
            } catch {
                $content = ""
            }
        }
        $headers = @{}
        try {
            foreach ($key in $response.Headers.AllKeys) { $headers[$key] = $response.Headers[$key] }
        } catch {
            # pwsh dùng HttpResponseHeaders (không có AllKeys); phần v1 không đọc header nên bỏ qua.
        }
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

function Login-WithRetry([string]$Email, [string]$Pass) {
    $body = @{ email = $Email; password = $Pass } | ConvertTo-Json
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $session = New-Session
        $response = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $body -Headers @{ Origin = $origin } -Session $session
        if ($response.StatusCode -eq 200) {
            $json = Get-Json $response
            return @{ Session = $session; Csrf = $json.csrf_token }
        }
        if ($response.StatusCode -eq 429 -and [int](Get-Json $response).error.retry_after_seconds -le 12) {
            Write-Output "Chờ 65 giây để giới hạn đăng nhập của Nginx nạp lại..."
            Start-Sleep -Seconds 65
            continue
        }
        throw "Không đăng nhập được $Email (HTTP $($response.StatusCode))."
    }
    throw "Không đăng nhập được $Email sau khi chờ giới hạn Nginx."
}

function Find-AppLock([string]$Email) {
    # 429 của ứng dụng có retry_after_seconds bằng thời gian khóa (900 giây mặc định); 429 của Nginx là 12.
    # Nếu Nginx chặn trước, chờ bucket nạp lại rồi tiếp tục; các lần 401 đã đếm được giữ nguyên.
    $body = @{ email = $Email; password = "sai-mat-khau-2026" } | ConvertTo-Json
    $statuses = @()
    for ($round = 1; $round -le 5; $round++) {
        Write-Output "Chờ 75 giây để giới hạn đăng nhập của Nginx nạp lại..."
        Start-Sleep -Seconds 75
        for ($i = 1; $i -le 8; $i++) {
            $response = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $body -Headers @{ Origin = $origin } -Session (New-Session)
            if ($response.StatusCode -eq 429) {
                $json = Get-Json $response
                $retry = [int]$json.error.retry_after_seconds
                if ($retry -ge 60) {
                    $statuses += $response.StatusCode
                    return @{ Statuses = $statuses; Retry = $retry; Code = $json.error.code; Message = $json.error.message }
                }
                Write-Output ("d. Nginx chặn sau {0} lần 401; chờ tiếp." -f $statuses.Count)
                break
            }
            $statuses += $response.StatusCode
        }
    }
    return @{ Statuses = $statuses; Retry = 0; Code = ""; Message = "" }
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
$lockedEmail = "bao-mat.d2.$runId@example.com"
$registerBody = @{ email = $lockedEmail; password = $password } | ConvertTo-Json
$registerLocked = Invoke-Http -Method Post -Path "/api/v1/auth/register" -Body $registerBody -Headers @{ Origin = $origin } -Session (New-Session)
Test-Value "d. tạo tài khoản có thật cho ca khóa" $registerLocked.StatusCode 201
$unknownEmail = "khong-ton-tai.$runId@example.com"

$existing = Find-AppLock $lockedEmail
Write-Output ("d. chuỗi mã cho tài khoản tồn tại: {0}" -f ($existing.Statuses -join ", "))
Test-Value "d. kiểm âm: tài khoản tồn tại, lần sai đầu tiên nhận 401" $existing.Statuses[0] 401
Test-Value "d. tài khoản tồn tại có đúng 5 lần 401" (($existing.Statuses | Where-Object { $_ -eq 401 }).Count) 5
Test-Value "d. tài khoản tồn tại: lần thứ sáu nhận 429" $existing.Statuses[5] 429
Test-Value "d. 429 của ứng dụng có mã too_many_attempts" $existing.Code "too_many_attempts"
Write-Result "d. retry_after_seconds của ứng dụng trong [899, 900]" ($existing.Retry -ge 899 -and $existing.Retry -le 900) "retry=$($existing.Retry)"

$unknown = Find-AppLock $unknownEmail
Write-Output ("d. chuỗi mã cho email không tồn tại: {0}" -f ($unknown.Statuses -join ", "))
Test-Value "d. kiểm âm: email không tồn tại, lần sai đầu tiên nhận 401" $unknown.Statuses[0] 401
Test-Value "d. email không tồn tại có đúng 5 lần 401" (($unknown.Statuses | Where-Object { $_ -eq 401 }).Count) 5
Test-Value "d. email không tồn tại: lần thứ sáu nhận 429" $unknown.Statuses[5] 429
Test-Value "d. 429 của ứng dụng cho email không tồn tại có mã too_many_attempts" $unknown.Code "too_many_attempts"

Test-Value "d. hai loại có cùng thông điệp 429" $unknown.Message $existing.Message
Test-Value "d. hai retry_after_seconds giống nhau (dung sai 1 giây)" ([Math]::Abs($existing.Retry - $unknown.Retry) -le 1) $true

# ================================================================ (e) thân yêu cầu quá lớn
$bigBody = '{"email":"' + ("a" * 66000) + '","password":"x"}'
$big = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $bigBody -Headers @{ Origin = $origin } -Session (New-Session)
Test-Value "e. thân 65 KB nhận 413" $big.StatusCode 413
Test-Value "e. mã lỗi payload_too_large" (Get-ErrorCode $big) "payload_too_large"

$smallBody = '{"email":"' + ("a" * 60000) + '","password":"x"}'
$small = Invoke-Http -Method Post -Path "/api/v1/auth/login" -Body $smallBody -Headers @{ Origin = $origin } -Session (New-Session)
Write-Result "e. kiểm âm: thân 60 KB không bị 413" ($small.StatusCode -ne 413) "HTTP $($small.StatusCode)"

# ================================================================ (f) người khác đọc rủi ro danh mục
$riskOwn = Invoke-Http -Method Get -Path "/api/v1/portfolios/$portfolioId/risk" -Body $null -Headers $null -Session $userC.Session
Test-Value "f. kiểm âm: chủ danh mục đọc /risk nhận 200" $riskOwn.StatusCode 200
$riskOther = Invoke-Http -Method Get -Path "/api/v1/portfolios/$portfolioId/risk" -Body $null -Headers $null -Session $userD.Session
Test-Value "f. người dùng khác đọc /risk của danh mục nhận 404" $riskOther.StatusCode 404
Test-Value "f. mã lỗi not_found" (Get-ErrorCode $riskOther) "not_found"

# ================================================================ (g) quyền quản trị
$adminDenied = Invoke-Http -Method Get -Path "/api/v1/admin/users?limit=1" -Body $null -Headers $null -Session $userD.Session
Test-Value "g. người dùng thường gọi /admin/users nhận 403" $adminDenied.StatusCode 403
Test-Value "g. mã lỗi forbidden" (Get-ErrorCode $adminDenied) "forbidden"

if (-not $AdminPassword) {
    Write-Result "g. quản trị viên gọi /admin/users nhận 200" $false "thiếu ADMIN_PASSWORD (chạy demo-seed trước hoặc đặt biến môi trường)"
} else {
    $admin = Login-WithRetry -Email $AdminEmail -Pass $AdminPassword
    $adminUsers = Invoke-Http -Method Get -Path "/api/v1/admin/users?limit=1" -Body $null -Headers $null -Session $admin.Session
    Test-Value "g. kiểm âm: quản trị viên gọi /admin/users nhận 200" $adminUsers.StatusCode 200
    $adminJson = Get-Json $adminUsers
    Write-Result "g. danh sách tài khoản có items" ($null -ne $adminJson.items) "không có items"
}

# ================================================================ tổng hợp phần v1
Write-Output ""
Write-Output "Tổng hợp v1: $($script:Steps - $script:Failures)/$($script:Steps) bước PASS."
$v1Failed = $script:Failures -gt 0

# ================================================================ phần v2 (security-v2.py)
function Find-Python {
    # Trả về đối tượng có Exe và Pre (đối số đứng trước), hoặc $null nếu không có Python 3 chạy được.
    $candidates = @(
        @{ Exe = "python"; Pre = @() },
        @{ Exe = "py"; Pre = @("-3") },
        @{ Exe = "python3"; Pre = @() }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) { continue }
        $previous = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $version = ""
        $probeExit = 1
        try {
            $version = & $candidate.Exe @($candidate.Pre) -c "import sys; print(sys.version_info[0])" 2>$null
            $probeExit = $LASTEXITCODE
        } catch {
            $probeExit = 1
        } finally {
            $ErrorActionPreference = $previous
        }
        if ($probeExit -eq 0 -and "$version".Trim() -eq "3") { return $candidate }
    }
    return $null
}

function Invoke-SecurityV2 {
    # Kết quả đặt vào $script:V2Exit, không trả qua pipeline: output của Python không lẫn vào giá trị trả về.
    $script:V2Exit = 1
    $pyScript = Join-Path (Join-Path $PSScriptRoot "qa") "security-v2.py"
    if (-not (Test-Path -LiteralPath $pyScript)) {
        Write-Output "FAIL  v2. thiếu tệp $pyScript"
        return
    }
    if ($Python) {
        $python = @{ Exe = $Python; Pre = @() }
    } else {
        $python = Find-Python
    }
    if ($null -eq $python) {
        Write-Output "FAIL  v2. không tìm thấy Python 3 (cài Python 3 hoặc truyền -Python)"
        return
    }
    if (-not $QaPassword) {
        Write-Output "FAIL  v2. thiếu QA_PASSWORD (đặt biến môi trường hoặc truyền -QaPassword)"
        return
    }
    if (-not $CaPem -and -not $env:SSL_CERT_FILE -and -not $env:O1_CA_PEM) {
        Write-Output "FAIL  v2. thiếu chứng chỉ CA của edge (truyền -CaPem hoặc đặt SSL_CERT_FILE)"
        return
    }

    $savedPassword = $env:QA_PASSWORD
    $savedCa = $env:SSL_CERT_FILE
    $env:QA_PASSWORD = $QaPassword
    if ($CaPem) { $env:SSL_CERT_FILE = $CaPem }
    $env:PYTHONIOENCODING = "utf-8"
    try {
        Write-Output "v2. chạy security-v2.py qua $origin (project $ProjectName)"
        & $python.Exe @($python.Pre) $pyScript "--base-url" $origin "--project" $ProjectName
        $exitCode = $LASTEXITCODE
    } finally {
        # Trả biến môi trường về như cũ; không ghi mật khẩu ra đâu.
        $env:QA_PASSWORD = $savedPassword
        $env:SSL_CERT_FILE = $savedCa
        Remove-Item Env:PYTHONIOENCODING -ErrorAction SilentlyContinue
    }
    $script:V2Exit = $exitCode
}

Invoke-SecurityV2
$v2Exit = $script:V2Exit
Write-Output ""
if ($v1Failed -or $v2Exit -ne 0) {
    Write-Output ("Kết quả: có lỗi (v1 FAIL {0} bước; v2 mã thoát {1})." -f $script:Failures, $v2Exit)
    exit 1
}
Write-Output "Kịch bản bảo mật hoàn tất (v1 và v2)."
exit 0
