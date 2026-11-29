# FX-6 tren stack dang chay, tach thanh hai nua (V2B4-IMP-3 / B4-Q07).
#  - Buoc HTTP chay trong WSL: deploy\qa\qa_http.py, kiem TLS day du voi SSL_CERT_FILE = chung chi edge cua stack.
#  - Buoc Compose chay tu Windows bang docker.exe: nap gia mo phong, chay worker, doc DB va job_runs.
# Khong tat xac thuc TLS. Khong in mat khau. ASCII-only de PowerShell 5.1 doc an toan.
#
# Dung (tu thu muc goc repo, tren stack da dung voi project va tep override cua ban):
#   powershell -ExecutionPolicy Bypass -File deploy\qa\fx6-stack-repro.ps1 -Override <override.yaml> -Project <project> -Port <cong HTTPS>

param(
    [Parameter(Mandatory = $true)][string]$Override,
    [string]$Project = "iprm-v2b4-impl",
    [int]$Port = 28444,
    [string]$WorkDir = (Join-Path (Get-Location) "fx6-work"),
    [string]$OutJson = (Join-Path (Get-Location) "fx6-stack-result.json"),
    [string]$AsOf = "2026-12-02",
    [string]$SmokeAsOf = "2026-11-25",
    [string]$FillSession = "2026-11-30"
)

$ErrorActionPreference = "Stop"
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
$base = "https://localhost:$Port"
$deploy = Join-Path $PSScriptRoot "..\..\deploy"
$qaPy = Join-Path $PSScriptRoot "qa_http.py"
$fixtureSql = Join-Path $PSScriptRoot "fx6-prices.sql"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$state = Join-Path $WorkDir "state.json"
$certFile = Join-Path $WorkDir "edge-cert.pem"
if (Test-Path $state) { Remove-Item -LiteralPath $state -Force }
$report = [ordered]@{ base_url = $base; project = $Project; as_of = $AsOf; smoke_as_of = $SmokeAsOf; fill_session = $FillSession }

# Mat khau chi ton tai trong bien moi truong cua tien trinh, truyen vao WSL qua WSLENV.
$env:QA_PASSWORD = [guid]::NewGuid().ToString("N") + "Aa1!"
$env:WSLENV = "QA_PASSWORD"

function Invoke-Compose([string[]]$CmdArgs) {
    Push-Location $deploy
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $out = & docker.exe compose -p $Project -f compose.yaml -f $Override @CmdArgs 2>&1 | ForEach-Object { "$_" }
        $rc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        return [pscustomobject]@{ rc = $rc; out = (($out -join "`n").Trim()) }
    }
    finally { Pop-Location }
}

# SQL di qua stdin dang UTF-8, khong qua dong lenh (tranh loi ma hoa).
function Invoke-SqlText([string]$Sql) {
    $tmp = [System.IO.Path]::GetTempFileName()
    [System.IO.File]::WriteAllText($tmp, $Sql, (New-Object System.Text.UTF8Encoding($false)))
    Push-Location $deploy
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $out = Get-Content -Raw -Encoding UTF8 -LiteralPath $tmp | & docker.exe compose -p $Project -f compose.yaml -f $Override exec -T postgres psql -U iprm -d iprm -At -F "|" -v ON_ERROR_STOP=1 -f - 2>&1 | ForEach-Object { "$_" }
        $rc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        return [pscustomobject]@{ rc = $rc; out = (($out -join "`n").Trim()) }
    }
    finally { Pop-Location; Remove-Item -LiteralPath $tmp -Force }
}

function ConvertTo-WslMount([string]$WindowsPath) {
    # Doi C:\a\b thanh /mnt/c/a/b truc tiep (wsl.exe lam mat dau gach nguoc khi goi wslpath). Khong yeu cau file ton tai.
    $full = [System.IO.Path]::GetFullPath($WindowsPath)
    return "/mnt/" + $full.Substring(0, 1).ToLower() + $full.Substring(2).Replace('\', '/')
}

function Invoke-Qa([string[]]$QaArgs) {
    $wslPy = ConvertTo-WslMount $qaPy
    $wslCert = ConvertTo-WslMount $certFile
    # Doi duong dan --state cua Windows sang duong dan WSL truoc khi goi Python.
    $converted = @()
    for ($i = 0; $i -lt $QaArgs.Count; $i++) {
        if ($QaArgs[$i] -eq "--state") { $converted += "--state"; $i++; $converted += (ConvertTo-WslMount $QaArgs[$i]) }
        else { $converted += $QaArgs[$i] }
    }
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $out = & wsl.exe -d Ubuntu env "SSL_CERT_FILE=$wslCert" python3 $wslPy @converted 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($rc -ne 0) { throw "Buoc HTTP (WSL) loi rc=${rc}: $($out -join ' ')" }
    return (($out -join "`n").Trim())
}

try {
    # 0. Chung chi edge cua stack de WSL tin cay (chuoi va ten may van duoc kiem).
    $cp = Invoke-Compose @("cp", "edge:/etc/nginx/tls/cert.pem", $certFile)
    $report["edge_cert_copy_rc"] = $cp.rc

    # 1. Gia mo phong (idempotent) va asset_id tu DB (GET /assets khong tra id: khoang trong hop dong da bao DO).
    $seed = Invoke-SqlText (Get-Content -Raw -Encoding UTF8 -LiteralPath $fixtureSql)
    $report["fixture_prices_rc"] = $seed.rc
    $assetId = (Invoke-SqlText "SELECT id FROM assets WHERE symbol = 'MSA' AND exchange = 'XSTC' AND is_active").out.Trim()
    $report["asset_id"] = $assetId

    # 2. Smoke khi chua co lenh cho, tren phien hop le (ghi rieng).
    $smoke = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $SmokeAsOf)
    $report["smoke_no_pending"] = [ordered]@{ as_of = $SmokeAsOf; rc = $smoke.rc; output = $smoke.out }

    # 3. HTTP (WSL): tao nguoi dung, nhom, nguoi tham gia, dat lenh cho. ID lenh duoc ghi TRUOC khi khop.
    $null = Invoke-Qa @("setup-fx6", "--base-url", $base, "--state", $state, "--asset-id", $assetId)
    $fx6 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $state | ConvertFrom-Json).fx6
    $report["orders_before"] = $fx6.orders_before
    $report["tx_before"] = $fx6.tx_before

    # 4. Compose: worker lan 1 voi as_of.
    $run1 = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $AsOf)
    $report["worker_run1"] = [ordered]@{ as_of = $AsOf; rc = $run1.rc; output = $run1.out }

    # 5. HTTP (WSL): doc lenh va so giao dich sau lan 1.
    $null = Invoke-Qa @("collect", "--base-url", $base, "--state", $state, "--label", "after_run1")

    # 6. Compose: gia dong cua phien khop trong DB va doi chieu tung lenh voi fixture.
    $fx6 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $state | ConvertFrom-Json).fx6
    $fixtureClose = (Invoke-SqlText "SELECT close FROM price_history WHERE asset_id = $assetId AND session_date = '$FillSession' LIMIT 1").out.Trim()
    $checks = @()
    foreach ($side in @("owner", "member")) {
        foreach ($o in @($fx6.after.after_run1.orders.$side)) {
            $ok = $false
            if ($o.status -eq "filled") {
                $ok = ($o.fill_session -eq $FillSession) -and (([decimal]$o.fill_price) -eq ([decimal]$fixtureClose))
            }
            $checks += [ordered]@{ side = $side; order_id = $o.order_id; status = $o.status; quantity = $o.quantity;
                fill_session = $o.fill_session; fill_price = $o.fill_price; expected_session = $FillSession;
                expected_price = $fixtureClose; match_fixture = $ok; transaction_id = $o.transaction_id; reject_reason = $o.reject_reason }
        }
    }
    $report["orders_after_run1"] = $checks

    # 7. Compose: worker lan 2 voi cung as_of.
    $run2 = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "match-paper-orders", "--as-of", $AsOf)
    $report["worker_run2_same_as_of"] = [ordered]@{ as_of = $AsOf; rc = $run2.rc; output = $run2.out }

    # 8. HTTP (WSL): so giao dich sau lan 2 va so sanh voi sau lan 1.
    $null = Invoke-Qa @("collect", "--base-url", $base, "--state", $state, "--label", "after_run2")
    $fx6 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $state | ConvertFrom-Json).fx6
    $a1 = $fx6.after.after_run1.tx
    $a2 = $fx6.after.after_run2.tx
    $report["transactions_after_run1"] = $a1
    $report["transactions_after_run2"] = $a2
    $report["rerun_adds_zero_transactions"] = ([int]$a2.owner -eq [int]$a1.owner) -and ([int]$a2.member -eq [int]$a1.member)

    # 9. Compose: cac dong job_runs cua match-paper-orders.
    $report["job_runs"] = (Invoke-SqlText "SELECT id || '|' || job || '|' || coalesce(as_of::text,'') || '|' || status FROM job_runs WHERE job = 'match-paper-orders' ORDER BY id").out

    $allMatch = -not ($checks | Where-Object { -not $_.match_fixture })
    $report["verdict"] = if ($allMatch -and $report["rerun_adds_zero_transactions"] -and $run1.rc -eq 0 -and $run2.rc -eq 0) { "PASS" } else { "FAIL" }
}
finally {
    $report["password_printed"] = $false
    $report | ConvertTo-Json -Depth 10 | Out-File -FilePath $OutJson -Encoding utf8
    $env:QA_PASSWORD = $null
}
"verdict=$($report['verdict']) written: $OutJson"
