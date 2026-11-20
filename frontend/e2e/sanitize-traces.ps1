# Khử thông tin nhạy cảm trong trace và báo cáo Playwright (T16-IMP-2).
#
# Playwright ghi cookie phiên, header CSRF và giá trị ô mật khẩu vào trace. Trước khi lưu
# bằng chứng phải chạy script này trên thư mục kết quả/báo cáo.
#
#   pwsh -File sanitize-traces.ps1 -Root C:\iprm-t16-impl-evidence
#
# Script thay giá trị cookie, set-cookie, authorization, x-csrf-token, csrf_token, password,
# idempotency-key, chuỗi mật khẩu thử nghiệm (Aa7!...) và mật khẩu quản trị truyền qua biến
# môi trường IPRM_E2E_ADMIN_PASSWORD bằng nhãn [REDACTED], trong cả tệp nén lẫn tệp rời.
param(
    [Parameter(Mandatory = $true)][string]$Root
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null

$secrets = @()
if ($env:IPRM_E2E_ADMIN_PASSWORD) { $secrets += [regex]::Escape($env:IPRM_E2E_ADMIN_PASSWORD) }
if ($env:IPRM_E2E_SECRET_KEY) { $secrets += [regex]::Escape($env:IPRM_E2E_SECRET_KEY) }

function Invoke-Redact([string]$text) {
    $text = [regex]::Replace($text, '(?i)("(?:cookie|set-cookie|authorization|x-csrf-token|idempotency-key)"\s*:\s*")[^"]*(")', '$1[REDACTED]$2')
    $text = [regex]::Replace($text, '(?i)("(?:csrf_token|password|confirmation|new_password)"\s*:\s*")[^"]*(")', '$1[REDACTED]$2')
    $text = [regex]::Replace($text, 'ipr_session=[A-Za-z0-9_\-%]+', 'ipr_session=[REDACTED]')
    $text = [regex]::Replace($text, 'Aa7![A-Za-z0-9!]{8,64}', '[REDACTED]')
    foreach ($secret in $secrets) { $text = [regex]::Replace($text, $secret, '[REDACTED]') }
    return $text
}

function Invoke-RedactTree([string]$path) {
    $count = 0
    Get-ChildItem -Path $path -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Length -gt 40MB) { return }
        if ($_.Extension -match '^\.(png|jpg|jpeg|webp|zip|gz|woff2?|ttf|ico|pdf)$') { return }
        $text = Get-Content -Path $_.FullName -Raw -ErrorAction SilentlyContinue
        if ($null -eq $text -or $text.Length -eq 0) { return }
        $clean = Invoke-Redact $text
        if ($clean -ne $text) {
            [System.IO.File]::WriteAllText($_.FullName, $clean, (New-Object System.Text.UTF8Encoding($false)))
            $count++
        }
    }
    return $count
}

$archives = Get-ChildItem -Path $Root -Recurse -File -Filter "*.zip" -ErrorAction SilentlyContinue
$touched = 0
foreach ($archive in $archives) {
    $temp = Join-Path ([System.IO.Path]::GetTempPath()) ("trace-sanitize-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $temp | Out-Null
    try {
        [System.IO.Compression.ZipFile]::ExtractToDirectory($archive.FullName, $temp)
        $touched += Invoke-RedactTree $temp
        Remove-Item -Path $archive.FullName -Force
        [System.IO.Compression.ZipFile]::CreateFromDirectory($temp, $archive.FullName)
    } finally {
        Remove-Item -Path $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$looseTouched = Invoke-RedactTree $Root
Write-Output "Đã khử: $touched mục trong $($archives.Count) tệp nén, $looseTouched tệp rời."
