# Tạo deploy/.env với SECRET_KEY và POSTGRES_PASSWORD ngẫu nhiên (T17, mục 2). Bản PowerShell của gen-secrets.sh.
# Không ghi đè file .env có sẵn. Không in giá trị bí mật ra màn hình.

$ErrorActionPreference = "Stop"
$target = Join-Path $PSScriptRoot ".env"
if (Test-Path $target) {
    Write-Error "Đã có $target. Không ghi đè. Xóa file đó nếu muốn tạo lại (sẽ mất mật khẩu cơ sở dữ liệu cũ)."
}

function New-HexSecret([int]$bytes) {
    $buffer = New-Object byte[] $bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buffer)
    return -join ($buffer | ForEach-Object { $_.ToString("x2") })
}

$secretKey = New-HexSecret 32
$pgPassword = New-HexSecret 24
$lines = @(
    "# Tạo bởi gen-secrets.ps1. Không commit file này.",
    "SECRET_KEY=$secretKey",
    "POSTGRES_PASSWORD=$pgPassword",
    "ALLOWED_ORIGINS=https://localhost:8443"
)
[System.IO.File]::WriteAllLines($target, $lines, (New-Object System.Text.UTF8Encoding($false)))
Write-Output "Đã tạo $target. Giá trị bí mật không được hiển thị."
