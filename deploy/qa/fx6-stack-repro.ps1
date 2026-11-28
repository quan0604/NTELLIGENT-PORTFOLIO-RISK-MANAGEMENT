# FX-6 on a running stack (V2B4-IMP-2 / B4-Q07). Repro for QA: seeds the simulated fixture prices, places pending
# paper orders through the HTTPS API, runs the real worker twice for the same as_of, and writes one JSON report.
# No real provider is called. Passwords are generated and never printed. ASCII-only so PowerShell 5.1 reads it safely.
#
# Usage (from the repo root, on a stack started with your own project name and override file):
#   powershell -ExecutionPolicy Bypass -File deploy\qa\fx6-stack-repro.ps1 -Override <override.yaml> -Project <project>

param(
    [string]$BaseUrl = "https://localhost:28444",
    [Parameter(Mandatory = $true)][string]$Override,
    [string]$Project = "iprm-v2b4-impl",
    [string]$DeployDir = (Join-Path $PSScriptRoot "..\..\deploy"),
    [string]$FixtureSql = (Join-Path $PSScriptRoot "fx6-prices.sql"),
    [string]$OutJson = (Join-Path (Get-Location) "fx6-stack-result.json"),
    [string]$AsOf = "2026-12-02",
    [string]$SmokeAsOf = "2026-11-25"
)

$ErrorActionPreference = "Stop"
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
$prevCb = [System.Net.ServicePointManager]::ServerCertificateValidationCallback
[System.Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$report = [ordered]@{ base_url = $BaseUrl; project = $Project; as_of = $AsOf; smoke_as_of = $SmokeAsOf }
$password = [guid]::NewGuid().ToString("N") + "Aa1!"

function Invoke-Api([string]$Method, [string]$Path, $Session, [hashtable]$Headers, $Body = $null) {
    $reqArgs = @{ Uri = "$BaseUrl$Path"; Method = $Method; WebSession = $Session; Headers = $Headers; ErrorAction = "Stop" }
    if ($null -ne $Body) { $reqArgs.ContentType = "application/json"; $reqArgs.Body = ($Body | ConvertTo-Json -Depth 6) }
    return Invoke-RestMethod @reqArgs
}

function Invoke-Compose([string[]]$CmdArgs) {
    Push-Location $DeployDir
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $out = & docker.exe compose -p $Project -f compose.yaml -f $Override @CmdArgs 2>&1 | ForEach-Object { "$_" }
        $rc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        return [pscustomobject]@{ rc = $rc; out = ($out -join "`n").Trim() }
    }
    finally { Pop-Location }
}

# SQL goes through stdin as UTF-8 (not the command line), so Vietnamese text survives.
function Invoke-SqlText([string]$Sql) {
    $tmp = [System.IO.Path]::GetTempFileName()
    [System.IO.File]::WriteAllText($tmp, $Sql, (New-Object System.Text.UTF8Encoding($false)))
    Push-Location $DeployDir
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $out = Get-Content -Raw -Encoding UTF8 -LiteralPath $tmp | & docker.exe compose -p $Project -f compose.yaml -f $Override exec -T postgres psql -U iprm -d iprm -At -F "|" -v ON_ERROR_STOP=1 -f - 2>&1 | ForEach-Object { "$_" }
        $rc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        return [pscustomobject]@{ rc = $rc; out = ($out -join "`n").Trim() }
    }
    finally { Pop-Location; Remove-Item -LiteralPath $tmp -Force }
}

function Invoke-Sql([string]$Sql) { return (Invoke-SqlText $Sql).out }

try {
    # 0. Fixture prices (simulated, idempotent).
    $fixtureSqlText = Get-Content -Raw -Encoding UTF8 -LiteralPath $FixtureSql
    $seed = Invoke-SqlText $fixtureSqlText
    $report["fixture_prices_rc"] = $seed.rc

    # 1. Smoke with no pending orders on a valid session (recorded separately from the matching run).
    $smoke = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $SmokeAsOf)
    $report["smoke_no_pending"] = [ordered]@{ as_of = $SmokeAsOf; rc = $smoke.rc; output = $smoke.out }

    # 2. Owner creates a paper group; member joins. Both get a portfolio.
    $suffix = [guid]::NewGuid().ToString("N").Substring(0, 8)
    $origin = @{ Origin = $BaseUrl }
    $ownerSess = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $ownerMail = "fx6.owner.$suffix@example.com"
    Invoke-Api "POST" "/api/v1/auth/register" $ownerSess $origin @{ email = $ownerMail; password = $password } | Out-Null
    $ownerLogin = Invoke-Api "POST" "/api/v1/auth/login" $ownerSess $origin @{ email = $ownerMail; password = $password }
    $ownerCsrf = @{ Origin = $BaseUrl; "X-CSRF-Token" = [string]$ownerLogin.csrf_token }
    $group = Invoke-Api "POST" "/api/v1/paper-groups" $ownerSess $ownerCsrf @{
        name = "FX6 repro $suffix"; start_cash = "100000000"; currency = "VND"; start_date = "2026-10-01"; end_date = "2026-12-31" }

    $memberSess = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $memberMail = "fx6.member.$suffix@example.com"
    Invoke-Api "POST" "/api/v1/auth/register" $memberSess $origin @{ email = $memberMail; password = $password } | Out-Null
    $memberLogin = Invoke-Api "POST" "/api/v1/auth/login" $memberSess $origin @{ email = $memberMail; password = $password }
    $memberCsrf = @{ Origin = $BaseUrl; "X-CSRF-Token" = [string]$memberLogin.csrf_token }
    $joined = Invoke-Api "POST" "/api/v1/paper-groups/join" $memberSess $memberCsrf @{ join_code = [string]$group.join_code }

    # 3. Asset id comes from the database: GET /assets does not return ids (contract gap reported to DO).
    $assetId = (Invoke-Sql "SELECT id FROM assets WHERE symbol = 'MSA' AND exchange = 'XSTC' AND is_active").Trim()

    # 4. Pending orders BEFORE matching (ids recorded).
    $ownerOrder = Invoke-Api "POST" "/api/v1/portfolios/$($group.portfolio_id)/paper-orders" $ownerSess $ownerCsrf @{ asset_id = $assetId; side = "buy"; quantity = "100" }
    $memberOrder = Invoke-Api "POST" "/api/v1/portfolios/$($joined.portfolio_id)/paper-orders" $memberSess $memberCsrf @{ asset_id = $assetId; side = "buy"; quantity = "200" }
    $report["orders_before"] = @(
        [ordered]@{ order_id = [string]$ownerOrder.id; owner = "owner"; status = [string]$ownerOrder.status; quantity = [string]$ownerOrder.quantity },
        [ordered]@{ order_id = [string]$memberOrder.id; owner = "member"; status = [string]$memberOrder.status; quantity = [string]$memberOrder.quantity }
    )
    $tx = @{
        owner_before = (Invoke-Api "GET" "/api/v1/portfolios/$($group.portfolio_id)/transactions" $ownerSess $origin).total
        member_before = (Invoke-Api "GET" "/api/v1/portfolios/$($joined.portfolio_id)/transactions" $memberSess $origin).total
    }
    $report["transactions_before"] = $tx

    # 5. First matching run (the real worker, as_of = AsOf).
    $run1 = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $AsOf)
    $report["worker_run1"] = [ordered]@{ as_of = $AsOf; rc = $run1.rc; output = $run1.out }

    # 6. Orders AFTER matching, compared with the fixture close of the fill session.
    $after = @()
    foreach ($pair in @(@($group.portfolio_id, $ownerSess, $origin), @($joined.portfolio_id, $memberSess, $origin))) {
        foreach ($o in (Invoke-Api "GET" "/api/v1/portfolios/$($pair[0])/paper-orders" $pair[1] $pair[2]).items) {
            $close = $null; $match = $null
            if ($o.status -eq "filled" -and $o.fill_session) {
                $close = (Invoke-Sql "SELECT close FROM price_history WHERE asset_id = $assetId AND session_date = '$($o.fill_session)' LIMIT 1").Trim()
                $match = ([decimal]$close -eq [decimal]$o.fill_price)
            }
            $after += [ordered]@{ order_id = [string]$o.id; status = [string]$o.status; quantity = [string]$o.quantity;
                fill_session = [string]$o.fill_session; fill_price = [string]$o.fill_price; fixture_close = $close;
                price_matches_fixture = $match; transaction_id = [string]$o.transaction_id; reject_reason = [string]$o.reject_reason }
        }
    }
    $report["orders_after_run1"] = $after
    $tx["owner_after_run1"] = (Invoke-Api "GET" "/api/v1/portfolios/$($group.portfolio_id)/transactions" $ownerSess $origin).total
    $tx["member_after_run1"] = (Invoke-Api "GET" "/api/v1/portfolios/$($joined.portfolio_id)/transactions" $memberSess $origin).total

    # 7. Second run, same as_of: must add zero transactions.
    $run2 = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $AsOf)
    $report["worker_run2_same_as_of"] = [ordered]@{ as_of = $AsOf; rc = $run2.rc; output = $run2.out }
    $tx["owner_after_run2"] = (Invoke-Api "GET" "/api/v1/portfolios/$($group.portfolio_id)/transactions" $ownerSess $origin).total
    $tx["member_after_run2"] = (Invoke-Api "GET" "/api/v1/portfolios/$($joined.portfolio_id)/transactions" $memberSess $origin).total
    $report["rerun_adds_zero_transactions"] = ($tx["owner_after_run2"] -eq $tx["owner_after_run1"]) -and ($tx["member_after_run2"] -eq $tx["member_after_run1"])

    # 8. job_runs rows written by the worker.
    $report["job_runs"] = Invoke-Sql "SELECT id || '|' || job || '|' || coalesce(as_of::text,'') || '|' || status FROM job_runs WHERE job = 'match-paper-orders' ORDER BY id"
}
finally {
    [System.Net.ServicePointManager]::ServerCertificateValidationCallback = $prevCb
    $report["password_printed"] = $false
    $report | ConvertTo-Json -Depth 8 | Out-File -FilePath $OutJson -Encoding utf8
}
"written: $OutJson"
