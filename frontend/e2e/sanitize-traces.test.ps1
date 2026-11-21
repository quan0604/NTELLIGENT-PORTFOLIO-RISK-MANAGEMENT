# Mẫu kiểm hồi quy cho sanitize-traces.ps1 (T16-IMP-4).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File sanitize-traces.test.ps1
#
# Mục tiêu: bắt lỗi "header rỗng che nhầm dòng kế tiếp" và giữ các cam kết khác của script.
# Chỉ dùng dữ liệu giả; tự tạo fixture trong thư mục tạm rồi xóa sau khi chạy.
#
# Mỗi tổ hợp (LF, CRLF) × (log rời, trace ZIP) kiểm:
#   - header có giá trị bị thay bằng [REDACTED];
#   - header rỗng hoặc chỉ khoảng trắng giữ nguyên, dòng kế tiếp không bị đổi;
#   - dạng JSON vẫn được che;
#   - ZIP giữ nguyên danh sách mục và đọc được sau khi sửa;
#   - chạy lần hai không làm thay đổi tệp nào.
param(
    [string]$Sanitizer = (Join-Path $PSScriptRoot "sanitize-traces.ps1")
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null

if (-not (Test-Path -LiteralPath $Sanitizer)) { throw "Không thấy script sanitize: $Sanitizer" }

$failures = New-Object System.Collections.Generic.List[string]
function Check([bool]$condition, [string]$message) {
    if ($condition) { Write-Output "PASS  $message" }
    else { $failures.Add($message); Write-Output "FAIL  $message" }
}

$root = Join-Path ([System.IO.Path]::GetTempPath()) ("sanitize-regression-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root | Out-Null

$secretLines = @(
    "X-CSRF-Token: SECRET-CSRF-0001",
    "Cookie: ipr_session=SECRET-SESSION-0002",
    "Authorization: Bearer SECRET-BEARER-0003",
    "Set-Cookie: ipr_session=SECRET-SETCOOKIE-0004",
    "X-Idempotency-Key: SECRET-IDEM-0005",
    '{"x-csrf-token":"SECRET-JSON-0006"}',
    '{"cookies":[{"name":"ipr_session","value":"SECRET-TRACE-SESSION-0007"},{"name":"display","value":"visible"}],"headers":[{"name":"x-csrf-token","value":"SECRET-TRACE-CSRF-0008"}]}'
)
$networkLine = '{"headers":[{"name":"idempotency-key","value":"SECRET-NETWORK-IDEM-0009"},{"name":"x-idempotency-key","value":"SECRET-NETWORK-IDEM-0010"}]}'
$emptyHeaderLines = @(
    "X-CSRF-Token:",
    "status=200",
    "Cookie:",
    "next=line",
    "Authorization:",
    "after-auth=ok",
    "Set-Cookie:",
    "after-setcookie=ok",
    "X-Idempotency-Key:",
    "after-idem=ok",
    "X-CSRF-Token:   ",
    "after-spaces=ok"
)

function New-LogText([string]$newline) {
    return (($emptyHeaderLines + $secretLines) -join $newline) + $newline
}

function Get-Lines([string]$path) {
    $text = Get-Content -LiteralPath $path -Raw
    return @($text -split "\r?\n")
}

function Test-Content([string]$label, [string[]]$lines) {
    foreach ($secret in @("SECRET-CSRF-0001", "SECRET-SESSION-0002", "SECRET-BEARER-0003", "SECRET-SETCOOKIE-0004", "SECRET-IDEM-0005", "SECRET-JSON-0006", "SECRET-TRACE-SESSION-0007", "SECRET-TRACE-CSRF-0008")) {
        Check (-not ($lines -join "`n").Contains($secret)) "$label · đã che $secret"
    }
    Check (($lines -join [char]10).Contains('"name":"display","value":"visible"')) "$label · giữ cookie không nhạy cảm"
    foreach ($expected in @("status=200", "next=line", "after-auth=ok", "after-setcookie=ok", "after-idem=ok", "after-spaces=ok")) {
        Check (@($lines | Where-Object { $_ -eq $expected }).Count -ge 1) "$label · giữ dòng kế tiếp '$expected'"
    }
    foreach ($header in @("X-CSRF-Token:", "Cookie:", "Authorization:", "Set-Cookie:", "X-Idempotency-Key:", "X-CSRF-Token:   ")) {
        Check (@($lines | Where-Object { $_ -eq $header }).Count -ge 1) "$label · giữ header rỗng '$header'"
    }
}

function Get-TreeHash([string]$path) {
    Get-ChildItem -Path $path -Recurse -File | Sort-Object FullName | ForEach-Object {
        $relative = $_.FullName.Replace($path, '')
        $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        $relative + '=' + $hash
    }
}

try {
    foreach ($variant in @(@{ Name = "LF"; Newline = "`n" }, @{ Name = "CRLF"; Newline = "`r`n" })) {
        foreach ($location in @("loose", "zip")) {
            $caseRoot = Join-Path $root ("{0}-{1}" -f $variant.Name, $location)
            New-Item -ItemType Directory -Path $caseRoot | Out-Null
            $label = "{0}/{1}" -f $variant.Name, $location
            $text = New-LogText $variant.Newline
            $traceBytes = [System.Text.Encoding]::UTF8.GetBytes($text)

            if ($location -eq "loose") {
                $logPath = Join-Path $caseRoot "run.log"
                [System.IO.File]::WriteAllText($logPath, $text, (New-Object System.Text.UTF8Encoding($false)))
            } else {
                $zipPath = Join-Path $caseRoot "trace.zip"
                $stream = [System.IO.File]::Open($zipPath, [System.IO.FileMode]::CreateNew)
                $archive = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create)
                try {
                    $entry = $archive.CreateEntry("0-trace.trace", [System.IO.Compression.CompressionLevel]::Optimal)
                    $writer = New-Object System.IO.StreamWriter($entry.Open())
                    try { $writer.Write($text) } finally { $writer.Dispose() }
                    $second = $archive.CreateEntry("src/payload.json", [System.IO.Compression.CompressionLevel]::Optimal)
                    $writer2 = New-Object System.IO.StreamWriter($second.Open())
                    try { $writer2.Write('{"password":"SECRET-JSON-0006"}') } finally { $writer2.Dispose() }
                    $networkEntry = $archive.CreateEntry("1-trace.network", [System.IO.Compression.CompressionLevel]::Optimal)
                    $networkWriter = New-Object System.IO.StreamWriter($networkEntry.Open())
                    try { $networkWriter.Write($networkLine) } finally { $networkWriter.Dispose() }
                } finally { $archive.Dispose(); $stream.Dispose() }
            }

            & $Sanitizer -Root $caseRoot | Out-Null
            Check ($LASTEXITCODE -eq 0 -or $null -eq $LASTEXITCODE) "$label · lần chạy đầu thoát mã 0"

            if ($location -eq "loose") {
                Test-Content $label (Get-Lines $logPath)
            } else {
                $namesBefore = @("0-trace.trace", "src/payload.json", "1-trace.network")
                $archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
                try {
                    $names = @($archive.Entries | ForEach-Object { $_.FullName })
                    Check (($names -join "|") -eq ($namesBefore -join "|")) "$label · ZIP giữ nguyên danh sách mục"
                    $traceEntry = $archive.GetEntry("0-trace.trace")
                    $reader = New-Object System.IO.StreamReader($traceEntry.Open())
                    try { $traceText = $reader.ReadToEnd() } finally { $reader.Dispose() }
                    $payloadEntry = $archive.GetEntry("src/payload.json")
                    $reader2 = New-Object System.IO.StreamReader($payloadEntry.Open())
                    try { $payloadText = $reader2.ReadToEnd() } finally { $reader2.Dispose() }
                    $networkReader = New-Object System.IO.StreamReader($archive.GetEntry("1-trace.network").Open())
                    try { $network = $networkReader.ReadToEnd() | ConvertFrom-Json } finally { $networkReader.Dispose() }
                    $headers = $network.headers
                    Check ($headers[0].name -ceq "idempotency-key" -and $headers[0].value -ceq "[REDACTED]") "$label · che idempotency-key trong .network"
                    Check ($headers[1].name -ceq "x-idempotency-key" -and $headers[1].value -ceq "[REDACTED]") "$label · che x-idempotency-key trong .network"
                    Test-Content $label @($traceText -split "\r?\n")
                    Check (-not $payloadText.Contains("SECRET-JSON-0006")) "$label · đã che JSON trong ZIP"
                } finally { $archive.Dispose() }
            }

            # Kiểm kiểu xuống dòng được giữ nguyên sau khi sửa.
            if ($location -eq "loose") {
                $raw = [System.IO.File]::ReadAllText($logPath)
                $crlfCount = ([regex]::Matches($raw, "`r`n")).Count
                $lfCount = ([regex]::Matches($raw, "`n")).Count
                if ($variant.Name -eq "CRLF") {
                    Check ($crlfCount -eq $lfCount -and $crlfCount -gt 0) "$label · giữ kiểu xuống dòng CRLF"
                } else {
                    Check ($crlfCount -eq 0 -and $lfCount -gt 0) "$label · giữ kiểu xuống dòng LF"
                }
            }
            $before = Get-TreeHash $caseRoot
            & $Sanitizer -Root $caseRoot | Out-Null
            $after = Get-TreeHash $caseRoot
            Check (($before -join "|") -eq ($after -join "|")) "$label · chạy lần hai không đổi nội dung"
        }
    }
} finally {
    Remove-Item -Path $root -Recurse -Force -ErrorAction SilentlyContinue
}

if ($failures.Count -gt 0) {
    Write-Output ""
    Write-Output ("KẾT LUẬN: FAIL ({0} lỗi)" -f $failures.Count)
    foreach ($failure in $failures) { Write-Output "  - $failure" }
    exit 1
}
Write-Output ""
Write-Output "KẾT LUẬN: PASS"
exit 0
