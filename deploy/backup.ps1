# Sao lưu volume PostgreSQL của bản demo (T17-IMP-2, mục 5e). Bản PowerShell gọi backup.sh trong WSL.
#
#   .\backup.ps1
#   .\backup.ps1 -ProjectName iprm-demo-b
#
# -ProjectName mặc định là iprm-demo, hoặc lấy từ biến môi trường COMPOSE_PROJECT_NAME. Tên này được truyền
# bằng -p cho mọi lệnh compose trong backup.sh.
#
# Dùng pg_dump -Fc trong container postgres, ghi ra deploy/backups/iprm_<UTC>.dump.
# Kèm tar volume báo cáo (V2B4 · E6) ra deploy/backups/reports_<UTC>.tar.
# Thư mục backups/ nằm trong .gitignore và không được đưa vào image.
# Khôi phục: xem README.md (mục "Sao lưu và khôi phục").

param(
    [string]$ProjectName = $(if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { "iprm-demo" })
)

$ErrorActionPreference = "Stop"

if ($ProjectName -notmatch '^[a-z0-9][a-z0-9_-]*$') {
    Write-Error "Tên project không hợp lệ: '$ProjectName' (chỉ chữ thường, số, dấu - và _)."
}

function ConvertTo-WslPath([string]$WindowsPath) {
    $full = (Resolve-Path $WindowsPath).Path
    $drive = $full.Substring(0, 1).ToLowerInvariant()
    $rest = $full.Substring(2).Replace('\', '/')
    return "/mnt/$drive$rest"
}

# pwsh trên Linux (CI): không có WSL và đường dẫn Linux không có ổ đĩa, nên chạy backup.sh trực tiếp trong thư mục này.
# Windows PowerShell 5.1 và pwsh trên Windows vẫn đi qua WSL như cũ.
if (($PSVersionTable.PSEdition -eq 'Core') -and -not $IsWindows) {
    Push-Location $PSScriptRoot
    try {
        & sh backup.sh -p $ProjectName
        $exitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    if ($exitCode -ne 0) {
        throw "Sao lưu thất bại (mã $exitCode)."
    }
} else {
    $deployWsl = ConvertTo-WslPath $PSScriptRoot
    $command = "cd '$deployWsl' && sh backup.sh -p '$ProjectName'"
    & wsl -d Ubuntu -e sh -c $command
    if ($LASTEXITCODE -ne 0) {
        throw "Sao lưu thất bại (mã $LASTEXITCODE)."
    }
}
Write-Output "Tệp sao lưu nằm trong deploy/backups/ (đã .gitignore)."
