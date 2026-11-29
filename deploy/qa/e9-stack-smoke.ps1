# E9 tren stack dang chay (V2B4-IMP-3): tin mo phong -> worker summarize-news -> DB -> HTTPS GET /assistant/news.
# Tin duoc duyet phai hien tom tat da luu; tin bi tu choi phai khong xuat hien. Khong goi nha cung cap that.
# Cung chia hai nua nhu fx6-stack-repro.ps1: HTTP trong WSL (qa_http.py, TLS day du), Compose tu Windows.
#
# Dung: powershell -ExecutionPolicy Bypass -File deploy\qa\e9-stack-smoke.ps1 -Override <override.yaml> -Project <project> -Port <cong HTTPS>

param(
    [Parameter(Mandatory = $true)][string]$Override,
    [string]$Project = "iprm-v2b4-impl",
    [int]$Port = 28444,
    [string]$WorkDir = (Join-Path (Get-Location) "e9-work"),
    [string]$OutJson = (Join-Path (Get-Location) "e9-stack-result.json"),
    [string]$AsOf = "2026-12-02"
)

$ErrorActionPreference = "Stop"
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
$base = "https://localhost:$Port"
$deploy = Join-Path $PSScriptRoot "..\..\deploy"
$qaPy = Join-Path $PSScriptRoot "qa_http.py"
$newsSql = Join-Path $PSScriptRoot "e9-news-fixture.sql"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$state = Join-Path $WorkDir "state.json"
$certFile = Join-Path $WorkDir "edge-cert.pem"
if (Test-Path $state) { Remove-Item -LiteralPath $state -Force }
$report = [ordered]@{ base_url = $base; project = $Project; as_of = $AsOf }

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
    $cp = Invoke-Compose @("cp", "edge:/etc/nginx/tls/cert.pem", $certFile)
    $report["edge_cert_copy_rc"] = $cp.rc
    $assetId = (Invoke-SqlText "SELECT id FROM assets WHERE symbol = 'MSA' AND exchange = 'XSTC' AND is_active").out.Trim()
    $report["asset_id"] = $assetId

    # 1. Tin mo phong (mot tin dat tieu chi, mot tin khuyen nghi) vao DB.
    $seed = Invoke-SqlText (Get-Content -Raw -Encoding UTF8 -LiteralPath $newsSql)
    $report["news_fixture_rc"] = $seed.rc

    # 2. Worker tom tat tin cho as_of.
    $run = Invoke-Compose @("exec", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", "summarize-news", "--as-of", $AsOf)
    $report["worker_summarize"] = [ordered]@{ rc = $run.rc; output = $run.out }

    # 3. DB: trang thai da luu cua tung tin.
    $report["db_after_worker"] = (Invoke-SqlText "SELECT id, summary_status, coalesce(summary_text,'') FROM news_items ORDER BY id").out

    # 4. HTTP (WSL): bat tro ly, tao danh muc co MSA, doc GET /assistant/news.
    $null = Invoke-Qa @("setup-e9", "--base-url", $base, "--state", $state, "--asset-id", $assetId)
    $null = Invoke-Qa @("e9-api", "--base-url", $base, "--state", $state, "--as-of", $AsOf)
    $e9 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $state | ConvertFrom-Json).e9
    $items = @($e9.api.$AsOf.items)
    $report["https_news"] = [ordered]@{ count = $items.Count; items = $items }

    # 5. Doi chieu: tin duoc duyet co mat dung tom tat da luu; tin bi tu choi khong co mat.
    $dbRows = (Invoke-SqlText "SELECT summary_status || '|' || coalesce(summary_text,'') FROM news_items WHERE summary_status IS NOT NULL ORDER BY id").out -split "`n"
    $okSummaries = @($dbRows | Where-Object { $_ -like "ok|*" } | ForEach-Object { $_.Substring(3) })
    $rejectedCount = @($dbRows | Where-Object { $_ -like "rejected|*" }).Count
    $apiSummaries = @($items | ForEach-Object { [string]$_.summary })
    $approvedMatch = ($okSummaries.Count -ge 1) -and (@($okSummaries | Where-Object { $apiSummaries -contains $_ }).Count -eq $okSummaries.Count)
    $report["check"] = [ordered]@{
        db_ok_count = $okSummaries.Count; db_rejected_count = $rejectedCount; api_count = $items.Count;
        approved_summary_matches_db = $approvedMatch
        rejected_text_in_api = (@($items | Where-Object { $_.summary -match "mua MSA ngay" -or $_.title -match "mua MSA ngay" })).Count
    }
    $report["verdict"] = if ($run.rc -eq 0 -and $approvedMatch -and $rejectedCount -ge 1 -and $items.Count -eq $okSummaries.Count -and $report["check"]["rejected_text_in_api"] -eq 0) { "PASS" } else { "FAIL" }
}
finally {
    $report["password_printed"] = $false
    $report | ConvertTo-Json -Depth 10 | Out-File -FilePath $OutJson -Encoding utf8
    $env:QA_PASSWORD = $null
}
"verdict=$($report['verdict']) written: $OutJson"
