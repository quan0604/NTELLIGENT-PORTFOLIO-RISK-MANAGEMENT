# Luồng demo qua biên HTTPS (T17-IMP-2, mục 1). Chạy sau deploy/demo-seed.ps1 và khi stack đã healthy.
#
#   .\demo-flow.ps1                       # https://localhost:8443, người dùng mới mỗi lần chạy
#   .\demo-flow.ps1 -BaseUrl https://localhost:9443
#
# Các bước: đăng ký, đăng nhập MỘT lần, tạo danh mục, gửi giao dịch mẫu có Idempotency-Key, đọc
# /holdings, /valuation, /performance, /allocation, /risk, gửi lại giao dịch để thấy replay, đăng xuất.
# In PASS/FAIL từng bước và thoát khác 0 nếu có bước FAIL. Chạy được với Windows PowerShell 5.1.
#
# Số kỳ vọng lấy từ docs/tv2/thu-api-t11.md (giá mẫu 13-19/10/2026, nạp bằng --simulated):
#   holdings: cash 498.00, AAPL số lượng 5, average_cost 100.40, cost_basis 502.00
#   valuation 15/10: nav 1003.00, cash 498.00, positions_value 505.00, unrealized_pnl 3.00, AAPL 101.00
#   performance ALL: twr 0.30%, observations 2, net_cash_flow_total 1000.00, series 3 điểm
#   allocation symbol: AAPL 505.00 (50.35%), cash 498.00 (49.65%)

param(
    [string]$BaseUrl = "https://localhost:8443",
    [string]$Email = "",
    [string]$Password = "mat-khau-demo-2026"
)

$ErrorActionPreference = "Stop"
# Bản demo dùng chứng chỉ tự ký; bỏ kiểm tra chứng chỉ trong phạm vi script này.
[System.Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
$origin = $BaseUrl.TrimEnd('/')
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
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

function Invoke-Api([string]$Method, [string]$Path, [object]$Body, [hashtable]$Headers) {
    $parameters = @{
        Method         = $Method
        Uri            = "$origin$Path"
        WebSession     = $session
        UseBasicParsing = $true
        ErrorAction    = "Stop"
    }
    if ($PSVersionTable.PSVersion.Major -ge 7) {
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
        $reader = New-Object System.IO.StreamReader($response.GetResponseStream(), [System.Text.Encoding]::UTF8)
        $content = $reader.ReadToEnd()
        $reader.Close()
        $headers = @{}
        foreach ($key in $response.Headers.AllKeys) { $headers[$key] = $response.Headers[$key] }
        return [pscustomobject]@{
            StatusCode = [int]$response.StatusCode
            Content    = $content
            Headers    = $headers
        }
    }
}

function Invoke-ApiJson([string]$Method, [string]$Path, [object]$Body, [hashtable]$Headers) {
    $response = Invoke-Api -Method $Method -Path $Path -Body $Body -Headers $Headers
    return $response.Content | ConvertFrom-Json
}

if (-not $Email) {
    $Email = "demo.{0}@example.com" -f [DateTime]::UtcNow.ToString("yyyyMMddHHmmss")
}

Write-Output "Luồng demo qua $origin (người dùng $Email)"

# ------------------------------------------------------------------ 1. Đăng ký
$registerBody = @{ email = $Email; password = $Password } | ConvertTo-Json
$register = Invoke-Api -Method Post -Path "/api/v1/auth/register" -Body $registerBody -Headers @{ Origin = $origin }
Write-Result "Đăng ký tài khoản (201)" ($register.StatusCode -eq 201) "HTTP $($register.StatusCode)"

# ------------------------------------------------------------------ 2. Đăng nhập MỘT lần
$loginBody = @{ email = $Email; password = $Password } | ConvertTo-Json
$login = Invoke-ApiJson -Method Post -Path "/api/v1/auth/login" -Body $loginBody -Headers @{ Origin = $origin }
$csrf = $login.csrf_token
Write-Result "Đăng nhập một lần, nhận csrf_token" ([bool]$csrf) "không có csrf_token"

$csrfHeaders = @{ "X-CSRF-Token" = $csrf }

# ------------------------------------------------------------------ 3. Tạo danh mục
$portfolio = Invoke-ApiJson -Method Post -Path "/api/v1/portfolios" -Body '{"name":"Danh mục demo T17"}' -Headers $csrfHeaders
$portfolioId = $portfolio.id
Write-Result "Tạo danh mục" ([bool]$portfolioId) "không có id"

# ------------------------------------------------------------------ 4. Giao dịch mẫu
$transactions = "/api/v1/portfolios/$portfolioId/transactions"
$depositBody = '{"type":"deposit","trade_date":"2026-10-13","amount":"1000.00"}'
$deposit = Invoke-ApiJson -Method Post -Path $transactions -Body $depositBody -Headers @{
    "X-CSRF-Token"    = $csrf
    "Idempotency-Key" = "demo-nap-tien-01"
}
$session.Headers.Remove("Idempotency-Key") | Out-Null
Write-Result "Nạp 1000.00 (201)" ([bool]$deposit.id) "không có id giao dịch"

$buyBody = '{"type":"buy","trade_date":"2026-10-14","symbol":"AAPL","quantity":"5","price":"100.00","fee":"2.00"}'
$buy = Invoke-ApiJson -Method Post -Path $transactions -Body $buyBody -Headers @{
    "X-CSRF-Token"    = $csrf
    "Idempotency-Key" = "demo-mua-aapl-01"
}
$session.Headers.Remove("Idempotency-Key") | Out-Null
Write-Result "Mua 5 AAPL giá 100.00, phí 2.00 (201)" ([bool]$buy.id) "không có id giao dịch"

# ------------------------------------------------------------------ 5. Nắm giữ
$holdings = Invoke-ApiJson -Method Get -Path "/api/v1/portfolios/$portfolioId/holdings?as_of=2026-10-15"
Test-Value "holdings.cash" $holdings.cash "498.00"
Test-Value "holdings.as_of" $holdings.as_of "2026-10-15"
Test-Value "holdings.positions[0].symbol" $holdings.positions[0].symbol "AAPL"
Test-Value "holdings.positions[0].quantity" $holdings.positions[0].quantity "5"
Test-Value "holdings.positions[0].average_cost" $holdings.positions[0].average_cost "100.40"
Test-Value "holdings.positions[0].cost_basis" $holdings.positions[0].cost_basis "502.00"
Test-Value "holdings.realized_pnl" $holdings.realized_pnl "0.00"

# ------------------------------------------------------------------ 6. Định giá
$valuation = Invoke-ApiJson -Method Get -Path "/api/v1/portfolios/$portfolioId/valuation?as_of=2026-10-15"
Test-Value "valuation.nav" $valuation.nav "1003.00"
Test-Value "valuation.cash" $valuation.cash "498.00"
Test-Value "valuation.positions_value" $valuation.positions_value "505.00"
Test-Value "valuation.unrealized_pnl" $valuation.unrealized_pnl "3.00"
Test-Value "valuation.price_source" $valuation.price_source "fixture"
Test-Value "valuation.is_simulated" $valuation.is_simulated $true
Test-Value "valuation.positions[0].price" $valuation.positions[0].price "101.00"
Test-Value "valuation.positions[0].price_date" $valuation.positions[0].price_date "2026-10-15"
Test-Value "valuation.positions[0].market_value" $valuation.positions[0].market_value "505.00"
Test-Value "valuation.positions[0].cost_basis" $valuation.positions[0].cost_basis "502.00"

# ------------------------------------------------------------------ 7. Hiệu suất
$performance = Invoke-ApiJson -Method Get -Path "/api/v1/portfolios/$portfolioId/performance?period=ALL&as_of=2026-10-15"
Test-Value "performance.period.start" $performance.period.start "2026-10-13"
Test-Value "performance.period.end" $performance.period.end "2026-10-15"
Test-Value "performance.twr.value" $performance.twr.value "0.30"
Test-Value "performance.twr.unit" $performance.twr.unit "percent"
Test-Value "performance.twr.observations" $performance.twr.observations 2
Test-Value "performance.net_cash_flow_total" $performance.net_cash_flow_total "1000.00"
Test-Value "performance.series.Count" $performance.series.Count 3
Test-Value "series[0].date" $performance.series[0].date "2026-10-13"
Test-Value "series[0].nav" $performance.series[0].nav "1000.00"
Test-Value "series[0].net_cash_flow" $performance.series[0].net_cash_flow "1000.00"
Test-Value "series[0].daily_return" $performance.series[0].daily_return $null
Test-Value "series[1].date" $performance.series[1].date "2026-10-14"
Test-Value "series[1].nav" $performance.series[1].nav "1008.00"
Test-Value "series[1].daily_return" $performance.series[1].daily_return "0.80"
Test-Value "series[2].date" $performance.series[2].date "2026-10-15"
Test-Value "series[2].nav" $performance.series[2].nav "1003.00"
Test-Value "series[2].daily_return" $performance.series[2].daily_return "-0.50"

# ------------------------------------------------------------------ 8. Phân bổ
$allocation = Invoke-ApiJson -Method Get -Path "/api/v1/portfolios/$portfolioId/allocation?dimension=symbol&as_of=2026-10-15"
Test-Value "allocation.items.Count" $allocation.items.Count 1
Test-Value "allocation.items[0].key" $allocation.items[0].key "AAPL"
Test-Value "allocation.items[0].value" $allocation.items[0].value "505.00"
Test-Value "allocation.items[0].weight.value" $allocation.items[0].weight.value "50.35"
Test-Value "allocation.cash.value" $allocation.cash.value "498.00"
Test-Value "allocation.cash.weight.value" $allocation.cash.weight.value "49.65"
Test-Value "allocation.nav" $allocation.nav "1003.00"

# ------------------------------------------------------------------ 9. Rủi ro (T14)
# Cùng ngày chốt với bước phân bổ để so chéo tỷ trọng tiền mặt và vị thế lớn nhất.
$risk = Invoke-ApiJson -Method Get -Path "/api/v1/portfolios/$portfolioId/risk?period=ALL&as_of=2026-10-15"
Test-Value "risk.period.start" $risk.period.start "2026-10-13"
Test-Value "risk.period.end" $risk.period.end "2026-10-15"
Test-Value "risk.data_status" $risk.data_status "ok"
Test-Value "risk.price_source" $risk.price_source "fixture"
Test-Value "risk.is_simulated" $risk.is_simulated $true
Test-Value "risk.metrics.volatility.status" $risk.metrics.volatility.status "insufficient_data"
Test-Value "risk.metrics.volatility.reason" $risk.metrics.volatility.reason "insufficient_observations"
Test-Value "risk.metrics.volatility.observations" $risk.metrics.volatility.observations 2
Test-Value "risk.metrics.sharpe.status" $risk.metrics.sharpe.status "insufficient_data"
Test-Value "risk.metrics.sharpe.reason" $risk.metrics.sharpe.reason "insufficient_observations"
Test-Value "risk.metrics.sharpe.observations" $risk.metrics.sharpe.observations 2
Test-Value "risk.metrics.max_drawdown.status" $risk.metrics.max_drawdown.status "ok"
Test-Value "risk.metrics.max_drawdown.value" $risk.metrics.max_drawdown.value "0.50"
Test-Value "risk.metrics.max_drawdown.observations" $risk.metrics.max_drawdown.observations 3
Test-Value "risk.concentration.largest_position_symbol" $risk.concentration.largest_position_symbol "AAPL"
Test-Value "risk.concentration.cash_weight.value" $risk.concentration.cash_weight.value $allocation.cash.weight.value
Test-Value "risk.concentration.largest_position.value" $risk.concentration.largest_position.value $allocation.items[0].weight.value

# ------------------------------------------------------------------ 10. Gửi lại giao dịch (replay)
$replayHeaders = @{
    "X-CSRF-Token"    = $csrf
    "Idempotency-Key" = "demo-nap-tien-01"
}
$replay = Invoke-Api -Method Post -Path $transactions -Body $depositBody -Headers $replayHeaders
$session.Headers.Remove("Idempotency-Key") | Out-Null
$replayJson = $replay.Content | ConvertFrom-Json
Write-Result "Gửi lại giao dịch trả 201" ($replay.StatusCode -eq 201) "HTTP $($replay.StatusCode)"
Test-Value "replay Idempotent-Replayed=true" $replay.Headers["Idempotent-Replayed"] "true"
Test-Value "replay cùng id giao dịch" $replayJson.id $deposit.id

# ------------------------------------------------------------------ 11. Đăng xuất
$logout = Invoke-Api -Method Post -Path "/api/v1/auth/logout" -Body $null -Headers $csrfHeaders
Write-Result "Đăng xuất (204)" ($logout.StatusCode -eq 204) "HTTP $($logout.StatusCode)"

Write-Output ""
Write-Output "Tổng hợp: $($script:Steps - $script:Failures)/$($script:Steps) bước PASS."
if ($script:Failures -gt 0) {
    Write-Output "Có $($script:Failures) bước FAIL."
    exit 1
}
Write-Output "Luồng demo hoàn tất."
exit 0
