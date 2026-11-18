# Tạo deploy/.env với SECRET_KEY và POSTGRES_PASSWORD ngẫu nhiên (T17, mục 2). Bản PowerShell của gen-secrets.sh.
# Không ghi đè file .env có sẵn trừ khi có -Force. Không in giá trị bí mật ra màn hình.
# Dùng: .\gen-secrets.ps1 [-Force]

param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$target = Join-Path $PSScriptRoot ".env"
if ((Test-Path $target) -and -not $Force) {
    Write-Error "Đã có $target. Không ghi đè. Dùng -Force nếu chắc chắn muốn tạo lại (sẽ mất mật khẩu cơ sở dữ liệu cũ)."
}

function New-HexSecret([int]$bytes) {
    $buffer = New-Object byte[] $bytes
    # RandomNumberGenerator.Create().GetBytes tương thích cả Windows PowerShell 5.1 (.NET Framework)
    # lẫn PowerShell 7; RandomNumberGenerator.Fill chỉ có trên .NET Core.
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($buffer)
    } finally {
        $rng.Dispose()
    }
    return -join ($buffer | ForEach-Object { $_.ToString("x2") })
}

$secretKey = New-HexSecret 32
$pgPassword = New-HexSecret 24
$lines = @(
    "# Tạo bởi gen-secrets.ps1. Không commit file này.",
    "SECRET_KEY=$secretKey",
    "POSTGRES_PASSWORD=$pgPassword"
)
[System.IO.File]::WriteAllLines($target, $lines, (New-Object System.Text.UTF8Encoding($false)))
if ($Force) {
    Write-Output "Đã tạo lại $target bằng -Force. Giá trị bí mật không được hiển thị."
} else {
    Write-Output "Đã tạo $target. Giá trị bí mật không được hiển thị."
}
