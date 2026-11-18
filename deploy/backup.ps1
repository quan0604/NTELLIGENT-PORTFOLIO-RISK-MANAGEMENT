# Sao lưu volume PostgreSQL của bản demo (T17-IMP-2, mục 5e). Bản PowerShell gọi backup.sh trong WSL.
#
#   .\backup.ps1
#
# Dùng pg_dump -Fc trong container postgres, ghi ra deploy/backups/iprm_<UTC>.dump.
# Thư mục backups/ nằm trong .gitignore và không được đưa vào image.
# Khôi phục: xem README.md (mục "Sao lưu và khôi phục").

$ErrorActionPreference = "Stop"

function ConvertTo-WslPath([string]$WindowsPath) {
    $full = (Resolve-Path $WindowsPath).Path
    $drive = $full.Substring(0, 1).ToLowerInvariant()
    $rest = $full.Substring(2).Replace('\', '/')
    return "/mnt/$drive$rest"
}

$deployWsl = ConvertTo-WslPath $PSScriptRoot
$command = "cd '$deployWsl' && sh backup.sh"
& wsl -d Ubuntu -e sh -c $command
if ($LASTEXITCODE -ne 0) {
    throw "Sao lưu thất bại (mã $LASTEXITCODE)."
}
Write-Output "Tệp sao lưu nằm trong deploy/backups/ (đã .gitignore)."
