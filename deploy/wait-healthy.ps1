# Chờ mọi dịch vụ của một project Compose đạt trạng thái sẵn sàng và in thời gian đã chờ.
#
#   .\wait-healthy.ps1                    # project lấy từ COMPOSE_PROJECT_NAME, mặc định iprm-demo
#   .\wait-healthy.ps1 -ProjectName iprm-demo-b
#   .\wait-healthy.ps1 -TimeoutSeconds 120
#
# Bản PowerShell gọi deploy/wait-healthy.sh trong WSL (Docker chỉ có trong WSL trên máy này).
# In số giây đã chờ; thoát khác 0 khi quá thời hạn (mặc định 300 giây) hoặc khi chưa có dịch vụ nào.

param(
    [string]$ProjectName = $(if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { "iprm-demo" }),
    [int]$TimeoutSeconds = 300
)

$ErrorActionPreference = "Stop"

if ($ProjectName -notmatch '^[a-z0-9][a-z0-9_-]*$') {
    Write-Error "Tên project không hợp lệ: '$ProjectName' (chỉ chữ thường, số, dấu - và _)."
}
if ($TimeoutSeconds -lt 1) {
    Write-Error "TimeoutSeconds phải lớn hơn 0."
}

function ConvertTo-WslPath([string]$WindowsPath) {
    $full = (Resolve-Path $WindowsPath).Path
    $drive = $full.Substring(0, 1).ToLowerInvariant()
    $rest = $full.Substring(2).Replace('\', '/')
    return "/mnt/$drive$rest"
}

$deployWsl = ConvertTo-WslPath $PSScriptRoot
$command = "cd '$deployWsl' && WAIT_HEALTHY_TIMEOUT_SECONDS=$TimeoutSeconds sh wait-healthy.sh '$ProjectName'"
& wsl -d Ubuntu -e sh -c $command
$status = $LASTEXITCODE
if ($status -ne 0) {
    Write-Error "Chờ healthy thất bại cho project $ProjectName (mã $status)."
}
exit 0
