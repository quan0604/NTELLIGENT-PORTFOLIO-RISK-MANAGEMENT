# Nạp dữ liệu mẫu cho bản demo (T17-IMP-2, mục 1). Chạy sau khi stack đã lên và migrate đã xong.
#
#   .\demo-seed.ps1 -Email admin@example.com
#   .\demo-seed.ps1 -ProjectName iprm-demo-b -Email admin@example.com
#   .\demo-seed.ps1 -Email admin@example.com -Engine windows   (gọi docker.exe của Windows, không qua WSL)
#   pwsh -File ./demo-seed.ps1 -Email admin@example.com -Engine docker   (gọi docker trực tiếp, dùng cho pwsh trên Linux)
#
# IPRM_COMPOSE_EXTRA (tùy chọn): tệp compose chồng thêm vào sau compose.yaml, đường dẫn tương đối với deploy/
# (ví dụ compose.mail.yaml) hoặc đường dẫn Windows tuyệt đối. Không đặt thì chỉ dùng compose.yaml, như trước.
#
# -ProjectName mặc định là iprm-demo, hoặc lấy từ biến môi trường COMPOSE_PROJECT_NAME. Tên này được truyền
# bằng -p cho mọi lệnh compose, nên khi chạy hai project song song script chỉ tác động lên đúng project.
#
# - Nạp danh mục tài sản từ app/market_data/data/asset_catalog.json (idempotent).
# - Nạp giá mẫu từ app/market_data/data/price_history_demo.csv với cờ --simulated (idempotent).
# - Nạp lịch và biểu phí demo bằng `python -m app.cli seed-markets` (idempotent): gồm lịch XNAS mô phỏng,
#   phạm vi 2026-01-02 đến 2027-12-31, và lịch VN. Cùng bước này nạp mẫu nhập (IPRM, hai CTCK mô phỏng)
#   và chỉ số mô phỏng VNINDEX, VN30, SPX.
# - Tạo tài khoản quản trị viên. Mật khẩu đọc từ biến môi trường ADMIN_PASSWORD (nếu chưa có thì hỏi,
#   không hiển thị). Không in, không ghi log mật khẩu.
#
# Cả bốn lệnh chạy trong container một lần của image backend, dùng DATABASE_URL của compose.
# Chạy lần hai không lỗi và không nhân đôi dữ liệu.

param(
    [Parameter(Mandatory = $true)]
    [string]$Email,

    [string]$ProjectName = $(if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { "iprm-demo" }),

    # wsl (mặc định): chạy docker compose trong distro Ubuntu của WSL. windows: chạy docker.exe của Windows
    # (Docker Desktop) trực tiếp, không qua WSL. docker: chạy lệnh docker trên PATH (pwsh trên Linux).
    # Các engine là các daemon khác nhau tùy máy; chọn engine đang chạy stack.
    [ValidateSet("wsl", "windows", "docker")]
    [string]$Engine = "wsl"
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

function Invoke-ComposeRun([string]$Arguments) {
    if ($script:Engine -ne "wsl") {
        Push-Location $PSScriptRoot
        try {
            # Cảnh báo của compose đi vào stderr; với EAP=Stop, PowerShell 5.1 coi đó là lỗi. Chỉ nới khi gọi docker.
            $previousEap = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                & $script:DockerExe compose -p $script:ProjectName $script:ComposeFileArgs run --rm --no-deps -T @($Arguments.Split(" ", [System.StringSplitOptions]::RemoveEmptyEntries)) 2>&1 | ForEach-Object { "$_" }
            } finally {
                $ErrorActionPreference = $previousEap
            }
        } finally {
            Pop-Location
        }
    } else {
        $command = "cd '$script:DeployWsl' && docker compose -p '$script:ProjectName' $script:ComposeWslFiles run --rm --no-deps -T $Arguments"
        & wsl -d Ubuntu -e sh -c $command
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Lệnh compose run thất bại (mã $LASTEXITCODE)."
    }
}

if (-not $env:ADMIN_PASSWORD) {
    $secure = Read-Host "Mật khẩu quản trị viên (không hiển thị)" -AsSecureString
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $env:ADMIN_PASSWORD = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

if (-not $env:ADMIN_PASSWORD) {
    Write-Error "Mật khẩu rỗng. Đặt ADMIN_PASSWORD hoặc nhập khi được hỏi."
}

$script:ProjectName = $ProjectName
$script:Engine = $Engine
$script:DockerExe = if ($Engine -eq "windows") { "docker.exe" } else { "docker" }
# Tệp compose phụ (tùy chọn, ví dụ compose.mail.yaml). Không đặt thì chỉ dùng compose.yaml như cũ.
$script:ComposeFileArgs = @("-f", "compose.yaml")
if ($env:IPRM_COMPOSE_EXTRA) { $script:ComposeFileArgs += @("-f", $env:IPRM_COMPOSE_EXTRA) }
# Engine wsl: cùng danh sách tệp, dạng chuỗi cho sh trong WSL. Đường dẫn Windows tuyệt đối được đổi sang /mnt/...
$script:ComposeWslFiles = "-f 'compose.yaml'"
if ($env:IPRM_COMPOSE_EXTRA) {
    $wslExtra = $env:IPRM_COMPOSE_EXTRA
    if ($wslExtra -match '^[A-Za-z]:[\\/]') { $wslExtra = ConvertTo-WslPath $wslExtra }
    $script:ComposeWslFiles += " -f '$wslExtra'"
}
if ($Engine -eq "wsl") { $script:DeployWsl = ConvertTo-WslPath $PSScriptRoot }

# Chỉ máy Windows (PowerShell 5.1 hoặc pwsh trên Windows) mới đổi bảng mã console; pwsh trên Linux bỏ qua.
$onWindowsHost = ($PSVersionTable.PSEdition -ne "Core") -or $IsWindows

# WSLENV để ADMIN_PASSWORD đi vào môi trường của sh trong WSL (không đưa giá trị vào dòng lệnh).
$previousWslEnv = $env:WSLENV
$env:WSLENV = if ($previousWslEnv) { "$previousWslEnv`:ADMIN_PASSWORD" } else { "ADMIN_PASSWORD" }

# Đầu ra của wsl là UTF-8. Nếu console dùng bảng mã khác (OEM/ANSI), chuỗi tiếng Việt bị giải mã sai và
# không khớp được với thông điệp "đã có tài khoản". Đặt UTF-8 chỉ trong bước 3 và khôi phục sau đó.
$previousOutputEncoding = [Console]::OutputEncoding

try {
    Write-Output "== Bước 1/5: nạp danh mục tài sản (project $ProjectName) =="
    Invoke-ComposeRun "backend python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json"

    Write-Output "== Bước 2/5: nạp giá mẫu (--simulated) =="
    Invoke-ComposeRun "backend python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated"

    Write-Output "== Bước 3/5: nạp lịch và biểu phí demo (seed-markets; lịch XNAS mô phỏng 2026-01-02..2027-12-31) =="
    Invoke-ComposeRun "backend python -m app.cli seed-markets"

    Write-Output "== Bước 4/5: tạo tài khoản quản trị viên =="
    if ($onWindowsHost) { [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false) }
    if ($script:Engine -ne "wsl") {
        # -e ADMIN_PASSWORD (chỉ tên biến) lấy giá trị từ môi trường của tiến trình này, không lộ trên dòng lệnh.
        Push-Location $PSScriptRoot
        try {
            $previousEap = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                $output = & $script:DockerExe compose -p $script:ProjectName $script:ComposeFileArgs run --rm --no-deps -T -e ADMIN_PASSWORD backend python -m app.cli create-admin --email $Email 2>&1 | ForEach-Object { "$_" }
            } finally {
                $ErrorActionPreference = $previousEap
            }
        } finally {
            Pop-Location
        }
    } else {
        $create = "cd '$script:DeployWsl' && docker compose -p '$script:ProjectName' $script:ComposeWslFiles run --rm --no-deps -T -e ADMIN_PASSWORD backend python -m app.cli create-admin --email '$Email' 2>&1"
        $output = & wsl -d Ubuntu -e sh -c $create
    }
    $status = $LASTEXITCODE
    $output | ForEach-Object { Write-Output $_ }
    if ($status -ne 0) {
        if (($output | Out-String) -match 'đã có tài khoản') {
            Write-Output "Tài khoản quản trị đã tồn tại; giữ nguyên (idempotent)."
        } else {
            throw "Tạo tài khoản quản trị thất bại (mã $status)."
        }
    }

    Write-Output "== Bước 5/5: seed bộ v2 (tỷ giá USD/VND, danh mục VN, danh mục đa tiền, nhóm lớp, quy tắc cảnh báo; idempotent) =="
    Invoke-ComposeRun "backend python -m app.cli seed-demo-v2 --email $Email"

    Write-Output "Đã nạp dữ liệu demo."
} finally {
    $env:WSLENV = $previousWslEnv
    if ($onWindowsHost) { [Console]::OutputEncoding = $previousOutputEncoding }
}

exit 0
