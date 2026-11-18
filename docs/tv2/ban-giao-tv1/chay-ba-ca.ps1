# Chay ba kich ban thu T11 tren may chu dang chay (xem README.md trong thu muc nay).
# Tep chi dung ASCII de Windows PowerShell 5.1 doc dung. Du lieu tieng Viet nam trong tep JSON, doc bang UTF-8.
#
# Cach dung (sau khi uvicorn chay o http://127.0.0.1:8000):
#   powershell -ExecutionPolicy Bypass -File .\docs\tv2\ban-giao-tv1\chay-ba-ca.ps1
# Ma thoat: 0 neu moi kiem tra PASS, 1 neu co FAIL hoac loi.

param(
    [string]$BaseUrl = "http://127.0.0.1:8000",
    [string]$BackendDir = (Join-Path $PSScriptRoot "..\..\..\backend"),
    [string]$Email = "ban-giao-tv1@example.com",
    [string]$Password = "mat-khau-thu-nghiem-10"
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$Origin = "http://127.0.0.1:5173"
$DataDir = Join-Path $PSScriptRoot "du-lieu"
$ExpDir = Join-Path $PSScriptRoot "ky-vong"
$RunTag = (Get-Date).ToString("yyyyMMddHHmmss")
$script:Session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$script:Csrf = ""
$script:Checks = 0
$script:Failures = 0

function Write-Result {
    param([bool]$Ok, [string]$Label, [string]$Detail)
    $script:Checks++
    if ($Ok) {
        Write-Output ("PASS  " + $Label)
    } else {
        $script:Failures++
        Write-Output ("FAIL  " + $Label + "  -> " + $Detail)
    }
}

function Read-JsonFile {
    param([string]$Path)
    return (Get-Content -LiteralPath $Path -Encoding UTF8 -Raw | ConvertFrom-Json)
}

# So sanh tap con: moi truong trong ky vong phai khop; truong la khong bi bo qua.
# Mang phai co cung so phan tu. null khop null.
function Compare-Subset {
    param($Expected, $Actual, [string]$Path, [System.Collections.ArrayList]$Diffs)

    if ($null -eq $Expected) {
        if ($null -ne $Actual) { [void]$Diffs.Add($Path + ": expected null, got '" + $Actual + "'") }
        return
    }
    if ($Expected -is [System.Management.Automation.PSCustomObject]) {
        if ($null -eq $Actual) { [void]$Diffs.Add($Path + ": missing object"); return }
        foreach ($prop in $Expected.PSObject.Properties) {
            $member = $Actual.PSObject.Properties[$prop.Name]
            if ($null -eq $member) { [void]$Diffs.Add($Path + "." + $prop.Name + ": missing field"); continue }
            Compare-Subset $prop.Value $member.Value ($Path + "." + $prop.Name) $Diffs
        }
        return
    }
    if ($Expected -is [System.Array]) {
        $items = @()
        if ($null -ne $Actual) { $items = @($Actual) }
        if ($items.Count -ne $Expected.Count) {
            [void]$Diffs.Add($Path + ": count " + $items.Count + ", expected " + $Expected.Count)
            return
        }
        for ($i = 0; $i -lt $Expected.Count; $i++) {
            Compare-Subset $Expected[$i] $items[$i] ($Path + "[" + $i + "]") $Diffs
        }
        return
    }
    if (("" + $Expected) -cne ("" + $Actual)) {
        [void]$Diffs.Add($Path + ": got '" + $Actual + "', expected '" + $Expected + "'")
    }
}

function Invoke-Api {
    param([string]$Method, [string]$Path, $Body = $null, [string]$IdemKey = "")
    $headers = @{ Origin = $Origin }
    if ($Method -ne "GET" -and $script:Csrf -ne "") { $headers["X-CSRF-Token"] = $script:Csrf }
    if ($IdemKey -ne "") { $headers["Idempotency-Key"] = $IdemKey }
    # Khóa gửi lại không được ở lại trong phiên cho yêu cầu sau.
    $script:Session.Headers.Remove("Idempotency-Key") | Out-Null
    $params = @{ Method = $Method; Uri = ($BaseUrl + $Path); Headers = $headers; WebSession = $script:Session }
    if ($null -ne $Body) {
        $params["ContentType"] = "application/json; charset=utf-8"
        $params["Body"] = [System.Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 10))
    }
    $response = Invoke-RestMethod @params
    $script:Session.Headers.Remove("Idempotency-Key") | Out-Null
    return $response
}

function Invoke-Cli {
    param([string[]]$CliArgs)
    $env:PYTHONUTF8 = "1"
    Push-Location $BackendDir
    try {
        $output = & uv run --locked python -m app.cli @CliArgs
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    return @{ Code = $code; Output = @($output) }
}

# 1. Mã dùng chung và giá mẫu
Write-Output "== Nap danh muc ma va gia mau =="
$seed = Invoke-Cli @("seed-assets", "--file", "tests/data/asset_catalog_t08.json")
Write-Result ($seed.Code -eq 0) "seed-assets exit 0" ("exit " + $seed.Code)

# Có chủ đích một khoảng trống: SPY ngày 14/10 không có trong CSV, nên lệnh thoát 1 (partial).
$imp = Invoke-Cli @("import-prices", "--file", (Join-Path $DataDir "gia-ban-giao.csv"), "--simulated")
$impText = ($imp.Output -join "`n")
Write-Result ($imp.Code -eq 1) "import-prices exit 1 (partial, co chu y)" ("exit " + $imp.Code)
Write-Result ($impText -match "SPY 2026-10-14") "import-prices bao thieu SPY 2026-10-14" $impText

# 2. Đăng nhập (tạo tài khoản nếu chưa có)
Write-Output "== Dang nhap =="
try {
    Invoke-Api -Method POST -Path "/api/v1/auth/register" -Body @{ email = $Email; password = $Password; display_name = "Ban giao TV1" } | Out-Null
    Write-Output "register: created"
} catch {
    Write-Output "register: not created (account may already exist), continue to login"
}
$login = Invoke-Api -Method POST -Path "/api/v1/auth/login" -Body @{ email = $Email; password = $Password }
$script:Csrf = [string]$login.csrf_token
Write-Result ($script:Csrf -ne "") "login returns csrf_token" "empty"

# 3. Ba kịch bản
foreach ($n in @("1", "2", "3")) {
    Write-Output ("== Kich ban " + $n + " ==")
    $exp = Read-JsonFile (Join-Path $ExpDir ("kich-ban-" + $n + ".json"))
    $events = Read-JsonFile (Join-Path $DataDir ("kich-ban-" + $n + "-giao-dich.json"))

    try {
        $portfolio = Invoke-Api -Method POST -Path "/api/v1/portfolios" -Body @{ name = ($exp.ten_danh_muc + " " + $RunTag) }
        $portfolioId = [string]$portfolio.id
        Write-Result ($portfolioId -ne "") ("kb" + $n + " tao danh muc") "no id"
    } catch {
        Write-Result $false ("kb" + $n + " tao danh muc") $_.Exception.Message
        continue
    }

    $seq = 0
    foreach ($ev in @($events)) {
        $seq++
        $body = @{}
        foreach ($prop in $ev.PSObject.Properties) { $body[$prop.Name] = $prop.Value }
        $key = "ban-giao-" + $RunTag + "-kb" + $n + "-" + $seq
        try {
            Invoke-Api -Method POST -Path ("/api/v1/portfolios/" + $portfolioId + "/transactions") -Body $body -IdemKey $key | Out-Null
            Write-Result $true ("kb" + $n + " giao dich " + $seq + " (" + $ev.type + ")") ""
        } catch {
            Write-Result $false ("kb" + $n + " giao dich " + $seq) $_.Exception.Message
        }
    }

    foreach ($check in @($exp.kiem_tra)) {
        $diffs = New-Object System.Collections.ArrayList
        try {
            $actual = Invoke-Api -Method GET -Path ("/api/v1/portfolios/" + $portfolioId + $check.duong_dan)
            Compare-Subset $check.ky_vong $actual ("kb" + $n) $diffs
        } catch {
            [void]$diffs.Add("request failed: " + $_.Exception.Message)
        }
        if ($diffs.Count -eq 0) {
            Write-Result $true ("kb" + $n + " " + $check.ten) ""
        } else {
            Write-Result $false ("kb" + $n + " " + $check.ten) ($diffs -join " | ")
        }
    }
}

Write-Output ""
Write-Output ("Tong: " + $script:Checks + " kiem tra, " + $script:Failures + " FAIL")
if ($script:Failures -gt 0) { exit 1 } else { exit 0 }
