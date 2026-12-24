# Kiểm API cho E1–E9 qua biên HTTPS (V2B5), tách khỏi demo-flow để giữ FX-0 67/67.
#
#   .\e1-e9-api.ps1                                   # https://localhost:8443
#   .\e1-e9-api.ps1 -BaseUrl https://localhost:18443  # stack cô lập v2b5
#
# Mỗi epic một phép đọc (và vài phép ghi tối thiểu) trên dữ liệu seed demo. In PASS/FAIL, thoát khác 0 nếu FAIL.
#   E1 markets /exchanges            E2 markets /fee-schedules (đa tiền tệ: biểu phí theo tiền)
#   E3 imports /import-templates     E4 benchmarks /benchmarks
#   E5 alerts /alert-rules           E6 reports (list + tạo 202)
#   E7 watchlists /watchlists        E8 paper-groups (tạo 201 + leaderboard)
#   E9 assistant (bật trợ lý + /assistant/news)
param(
    [string]$BaseUrl = "https://localhost:8443",
    [string]$Email = "",
    [string]$Password = $env:QA_PASSWORD
)
$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($Password)) {
    throw "QA_PASSWORD is required. Set the QA_PASSWORD environment variable or pass -Password with a non-empty value. No HTTP request was sent."
}
$origin = $BaseUrl.TrimEnd('/')
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$script:Pass = 0; $script:Fail = 0

function Write-Result([string]$Name, [bool]$Ok, [string]$Detail = "") {
    if ($Ok) { $script:Pass++; Write-Output ("PASS  {0}" -f $Name) }
    else { $script:Fail++; Write-Output ("FAIL  {0}  ({1})" -f $Name, $Detail) }
}
function Invoke-Api([string]$Method, [string]$Path, [object]$Body, [hashtable]$Headers) {
    $p = @{ Method = $Method; Uri = "$origin$Path"; WebSession = $session; UseBasicParsing = $true; ErrorAction = "Stop" }
    if ($null -ne $Body) { $p.ContentType = "application/json"; $p.Body = $Body }
    if ($Headers) { $p.Headers = $Headers }
    try { return Invoke-WebRequest @p }
    catch {
        $r = $_.Exception.Response; if ($null -eq $r) { throw }
        $reader = New-Object System.IO.StreamReader($r.GetResponseStream(), [System.Text.Encoding]::UTF8)
        $content = $reader.ReadToEnd(); $reader.Close()
        return [pscustomobject]@{ StatusCode = [int]$r.StatusCode; Content = $content }
    }
}
function ApiJson([string]$Method, [string]$Path, [object]$Body, [hashtable]$Headers) {
    $resp = Invoke-Api -Method $Method -Path $Path -Body $Body -Headers $Headers
    return @{ Status = $resp.StatusCode; Json = ($resp.Content | ConvertFrom-Json) }
}

if (-not $Email) { $Email = "e1e9.{0}@example.com" -f [DateTime]::UtcNow.ToString("yyyyMMddHHmmss") }
Write-Output "Kiểm API E1–E9 qua $origin (người dùng $Email)"

$cred = @{ email = $Email; password = $Password } | ConvertTo-Json
Invoke-Api -Method Post -Path "/api/v1/auth/register" -Body $cred -Headers @{ Origin = $origin } | Out-Null
$login = ApiJson -Method Post -Path "/api/v1/auth/login" -Body $cred -Headers @{ Origin = $origin }
$csrf = $login.Json.csrf_token
$csrfHeaders = @{ "X-CSRF-Token" = $csrf }

$pf = ApiJson -Method Post -Path "/api/v1/portfolios" -Body '{"name":"E1-E9","base_currency":"USD"}' -Headers $csrfHeaders
$pfid = $pf.Json.id
$tx = "/api/v1/portfolios/$pfid/transactions"
Invoke-Api -Method Post -Path $tx -Body '{"type":"deposit","trade_date":"2026-10-13","amount":"1000.00"}' -Headers $csrfHeaders | Out-Null
Invoke-Api -Method Post -Path $tx -Body '{"type":"buy","trade_date":"2026-10-14","symbol":"AAPL","quantity":"5","price":"100.00","fee":"2.00"}' -Headers $csrfHeaders | Out-Null

# E1
$r = ApiJson "GET" "/api/v1/exchanges" $null $null
Write-Result "E1 markets /exchanges (200, có sàn)" ($r.Status -eq 200 -and $r.Json.items.Count -ge 1) "HTTP $($r.Status)"
# E2 (đa tiền tệ: biểu phí theo sàn/tiền)
$r = ApiJson "GET" "/api/v1/fee-schedules" $null $null
Write-Result "E2 markets /fee-schedules (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
# E3
$r = ApiJson "GET" "/api/v1/import-templates" $null $null
Write-Result "E3 imports /import-templates (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
# E4
$r = ApiJson "GET" "/api/v1/benchmarks" $null $null
Write-Result "E4 benchmarks /benchmarks (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
# E5
$r = ApiJson "GET" "/api/v1/alert-rules" $null $null
Write-Result "E5 alerts /alert-rules (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
# E6
$r = ApiJson "GET" "/api/v1/portfolios/$pfid/reports" $null $null
Write-Result "E6 reports list (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
$reportBody = '{"period_kind":"custom","period_start":"2026-10-01","period_end":"2026-10-15","format":"xlsx"}'
$r = ApiJson "POST" "/api/v1/portfolios/$pfid/reports" $reportBody $csrfHeaders
Write-Result "E6 reports tạo báo cáo (202)" ($r.Status -eq 202) "HTTP $($r.Status)"
# E7
$r = ApiJson "GET" "/api/v1/watchlists" $null $null
Write-Result "E7 watchlists (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
# E8
$groupBody = '{"name":"Lớp thử E8","start_cash":"100000.00","currency":"USD","start_date":"2026-10-01","end_date":"2026-11-30"}'
$r = ApiJson "POST" "/api/v1/paper-groups" $groupBody $csrfHeaders
Write-Result "E8 paper-groups tạo nhóm (201)" ($r.Status -eq 201) "HTTP $($r.Status)"
if ($r.Status -eq 201) {
    $gid = $r.Json.id
    $lb = ApiJson "GET" "/api/v1/paper-groups/$gid/leaderboard?as_of=2026-10-15" $null $null
    Write-Result "E8 paper-groups leaderboard (200)" ($lb.Status -eq 200) "HTTP $($lb.Status)"
}
# E9
$r = ApiJson "PATCH" "/api/v1/profile" '{"assistant_enabled":true}' $csrfHeaders
Write-Result "E9 profile bật trợ lý (200)" ($r.Status -eq 200) "HTTP $($r.Status)"
$r = ApiJson "GET" "/api/v1/portfolios/$pfid/assistant/news?as_of=2026-10-15" $null $null
Write-Result "E9 assistant /news (200)" ($r.Status -eq 200) "HTTP $($r.Status)"

Write-Output ""
Write-Output "Tổng hợp E1–E9: $($script:Pass) PASS, $($script:Fail) FAIL."
if ($script:Fail -gt 0) { exit 1 }
exit 0