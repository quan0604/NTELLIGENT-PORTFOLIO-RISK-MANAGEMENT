# Tạo gói bản nộp ZIP từ một commit của repo bằng git archive (T20-IMP-2). Bản PowerShell 5.1 của make-package.sh.
#
#   .\make-package.ps1 -OutDir C:\ban-nop
#   .\make-package.ps1 -OutDir C:\ban-nop -Name ban-nop-demo 3f2a9c1
#
# Tham số:
#   -OutDir DIR     thư mục đầu ra (bắt buộc); không được nằm trong repo
#   -Name NAME      tên gói, không cần đuôi .zip (mặc định iprm-submission-<7 ký tự SHA>)
#   Ref (vị trí 0 hoặc -Ref) là tên nhánh, tag hoặc SHA; mặc định origin/main
#
# Ghi ra OutDir: <tên>.zip, MANIFEST.txt và SHA256SUMS. Trong gói, mọi tệp nằm dưới iprm-submission-<7 ký tự SHA>/.
# Loại khỏi gói: Ke_hoach_phan_cong/ và .github/. Mọi tệp khác đã theo dõi trong commit đều có mặt.
# Cùng một commit cho cùng SHA-256 khi tạo lại; mã VERSION đọc từ commit (xem docs/tv2/goi-nop.md).
# Không ghi vào repo, không tạo tag, không push, không đọc mật khẩu, không chạm Docker.
# Mỗi gói nên dùng một thư mục đầu ra: MANIFEST.txt và SHA256SUMS được ghi đè theo mỗi lần chạy.

param(
    [Parameter(Mandatory = $true)]
    [string]$OutDir,

    [string]$Name = "",

    [Parameter(Position = 0)]
    [string]$Ref = "origin/main"
)

$ErrorActionPreference = "Stop"
$utf8 = New-Object System.Text.UTF8Encoding($false)

$repo = (& git -C $PSScriptRoot rev-parse --show-toplevel)
if ($LASTEXITCODE -ne 0 -or -not $repo) {
    throw "Không tìm thấy repo git từ $PSScriptRoot."
}
$repo = [System.IO.Path]::GetFullPath($repo.Trim())

$sha = (& git -C $repo rev-parse --verify --quiet "$Ref^{commit}")
if ($LASTEXITCODE -ne 0 -or -not $sha) {
    throw "Ref '$Ref' không phân giải được thành commit."
}
$sha = $sha.Trim()

$prefix = "iprm-submission-" + $sha.Substring(0, 7)
if (-not $Name) {
    $Name = $prefix
}
if ($Name.EndsWith(".zip", [StringComparison]::Ordinal)) {
    $Name = $Name.Substring(0, $Name.Length - 4)
}
if ($Name -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$') {
    throw "Tên gói không hợp lệ: '$Name' (chỉ chữ, số, dấu . _ -; không bắt đầu bằng dấu chấm)."
}

$outFull = [System.IO.Path]::GetFullPath(([System.IO.Path]::Combine((Get-Location).ProviderPath, $OutDir))).TrimEnd('\')
$repoPrefix = $repo.TrimEnd('\') + '\'
if ($outFull.StartsWith($repoPrefix, [StringComparison]::OrdinalIgnoreCase) -or
    $outFull -ieq $repo.TrimEnd('\')) {
    throw "Thư mục đầu ra nằm trong repo ($outFull). Chọn thư mục ngoài repo."
}
if (Test-Path -LiteralPath $outFull -PathType Leaf) {
    throw "Đường dẫn đầu ra là một tệp: $outFull"
}
New-Item -ItemType Directory -Force -Path $outFull | Out-Null

$work = Join-Path $outFull (".make-package." + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $work | Out-Null

try {
    $zipName = "$Name.zip"
    $zipPath = Join-Path $work $zipName
    & git -C $repo -c core.autocrlf=false -c core.quotepath=off archive --format=zip "--prefix=$prefix/" "--output=$zipPath" $sha -- . ':(exclude)Ke_hoach_phan_cong' ':(exclude).github'
    if ($LASTEXITCODE -ne 0) {
        throw "git archive thất bại (mã $LASTEXITCODE)."
    }

    $listed = @(& git -C $repo -c core.quotepath=off ls-tree -r --name-only $sha)
    if ($LASTEXITCODE -ne 0) {
        throw "git ls-tree thất bại (mã $LASTEXITCODE)."
    }
    $files = @($listed | Where-Object {
        -not ($_.StartsWith('Ke_hoach_phan_cong/', [StringComparison]::Ordinal) -or
              $_.StartsWith('.github/', [StringComparison]::Ordinal))
    })
    [string[]]$sorted = $files
    [Array]::Sort($sorted, [StringComparer]::Ordinal)
    $manifestPath = Join-Path $work "MANIFEST.txt"
    [System.IO.File]::WriteAllText($manifestPath, (($sorted -join "`n") + "`n"), $utf8)

    $zipHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zipPath).Hash.ToLowerInvariant()
    $manifestHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $manifestPath).Hash.ToLowerInvariant()
    $sumsPath = Join-Path $work "SHA256SUMS"
    [System.IO.File]::WriteAllText($sumsPath, "$zipHash  $zipName`n$manifestHash  MANIFEST.txt`n", $utf8)

    $size = (Get-Item -LiteralPath $zipPath).Length
    $count = $sorted.Count
    $commit = $sha

    Move-Item -Force -LiteralPath $zipPath -Destination (Join-Path $outFull $zipName)
    Move-Item -Force -LiteralPath $manifestPath -Destination (Join-Path $outFull "MANIFEST.txt")
    Move-Item -Force -LiteralPath $sumsPath -Destination (Join-Path $outFull "SHA256SUMS")
}
finally {
    if (Test-Path -LiteralPath $work) {
        Remove-Item -LiteralPath $work -Recurse -Force
    }
}

Write-Output "Commit: $commit"
Write-Output "Gói: $(Join-Path $outFull $zipName)"
Write-Output "Kích thước: $size byte"
Write-Output "SHA-256 gói: $zipHash"
Write-Output "Số tệp: $count (xem $(Join-Path $outFull 'MANIFEST.txt'))"
Write-Output "SHA256SUMS: $(Join-Path $outFull 'SHA256SUMS')"
