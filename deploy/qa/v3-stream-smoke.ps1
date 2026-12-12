# Kiểm nhanh luồng SSE của bản v3: GET /api/v1/stream (chỉ đọc, không ghi gì).
#
# Không có biến IPRM_SMOKE_COOKIE: kiểm endpoint trả 401 khi chưa đăng nhập.
# Có IPRM_SMOKE_COOKIE (giá trị cookie phiên do người dùng tự đặt trong phiên PowerShell):
#   mở luồng trong -Seconds giây, in mã HTTP, Content-Type và mỗi dòng "event:" kèm thời gian nhận
#   (ms tính từ lúc mở). Cookie chỉ đưa cho curl.exe qua stdin, không nằm trên dòng lệnh và không được in ra.
#
# Ví dụ:
#   $env:IPRM_SMOKE_COOKIE = '<giá trị cookie phiên>'
#   .\v3-stream-smoke.ps1 -Bar '1:5m' -Watch '1,2' -Seconds 20
#   Remove-Item Env:IPRM_SMOKE_COOKIE
#
# Chứng chỉ trên localhost là tự ký nên curl chạy với -k. Chỉ dùng cho bản demo cục bộ.
# Mã thoát: 0 khi PASS, 1 khi FAIL.

[CmdletBinding()]
param(
    # Địa chỉ gốc qua Nginx của bản v3 (cổng HTTPS publish mặc định 9443).
    [string]$BaseUrl = 'https://localhost:9443',
    # Dạng <instrumentId>:<interval>, interval là 1m, 5m, 15m, 1h, 4h hoặc 1d. Bỏ trống thì không có sự kiện bar.
    [string]$Bar = '',
    # Danh sách id mã cách nhau bằng dấu phẩy, tối đa 50. Bỏ trống thì không có sự kiện quote.
    [string]$Watch = '',
    # Thời gian lắng nghe luồng (giây) trước khi dừng.
    [ValidateRange(1, 600)]
    [int]$Seconds = 20
)

# Tìm curl.exe (có sẵn trên Windows 10/11). Dừng sớm nếu thiếu.
function Get-SmokeCurlPath {
    # Có thể có nhiều curl.exe (System32 và Git); lấy đúng một cái đứng đầu PATH.
    $cmd = Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) {
        throw 'Không tìm thấy curl.exe trong PATH.'
    }
    return [string]$cmd.Source
}

# Dựng URL. Chỉ đưa tham số có giá trị vào chuỗi truy vấn; cookie không bao giờ nằm trong URL.
function New-SmokeStreamUrl {
    param([string]$Base, [string]$BarValue, [string]$WatchValue)

    $pairs = @()
    if ($BarValue) {
        $pairs += 'bar=' + [uri]::EscapeDataString($BarValue)
    }
    if ($WatchValue) {
        $pairs += 'watch=' + [uri]::EscapeDataString($WatchValue)
    }
    $url = $Base.TrimEnd('/') + '/api/v1/stream'
    if ($pairs.Count -gt 0) {
        $url += '?' + ($pairs -join '&')
    }
    return $url
}

# Không có cookie: endpoint phải trả 401.
function Invoke-SmokeNoCookie {
    param([string]$CurlPath, [string]$Url)

    $code = & $CurlPath -k -s -o NUL -w '%{http_code}' --max-time 10 $Url
    Write-Host "HTTP $code (không có cookie)"
    if ($code -eq '401') {
        Write-Host 'KẾT QUẢ: PASS, endpoint trả 401 khi chưa đăng nhập.'
        return 0
    }
    Write-Host 'KẾT QUẢ: FAIL, kỳ vọng 401 khi chưa đăng nhập.'
    return 1
}

# Có cookie: mở luồng, in mã HTTP và các sự kiện theo thời gian nhận. Không in cookie.
function Invoke-SmokeStream {
    param([string]$CurlPath, [string]$Url, [string]$Cookie, [int]$MaxSeconds)

    # Cookie đi qua tệp config tạm (-K) trong thư mục temp của người dùng, không qua dòng lệnh. Escape \ và " trong giá trị.
    # Tệp ghi UTF-8 không BOM (PowerShell 5.1 ghi BOM khi pipe sang native, curl sẽ từ chối). Xóa trong finally.
    $escaped = $Cookie.Replace('\', '\\').Replace('"', '\"')
    $configLine = 'header = "Cookie: ' + $escaped + '"'
    $configPath = Join-Path ([System.IO.Path]::GetTempPath()) ('iprm-smoke-' + [guid]::NewGuid().ToString('N') + '.cfg')
    [System.IO.File]::WriteAllText($configPath, $configLine + "`n", (New-Object System.Text.UTF8Encoding($false)))

    $state = @{ Status = ''; ContentType = ''; FirstEvent = ''; Counts = @{} }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()

    try {
        & $CurlPath -K $configPath -k -N -s -i --max-time $MaxSeconds $Url | ForEach-Object {
            $line = ([string]$_).TrimEnd("`r")
            if ($line -match '^HTTP/\S+\s+(\d{3})') {
                $state.Status = $Matches[1]
                Write-Host "HTTP $($state.Status)"
            }
            elseif ($line -match '^Content-Type:\s*(.+)$' -and -not $state.ContentType) {
                $state.ContentType = $Matches[1].Trim()
                Write-Host "Content-Type: $($state.ContentType)"
            }
            elseif ($line -match '^event:\s*(\S+)') {
                $name = $Matches[1]
                if (-not $state.FirstEvent) {
                    $state.FirstEvent = $name
                }
                $state.Counts[$name] = 1 + [int]$state.Counts[$name]
                $ms = [int]$clock.ElapsedMilliseconds
                Write-Host ('{0,8} ms  event: {1}' -f $ms, $name)
            }
        }
    }
    finally {
        Remove-Item -LiteralPath $configPath -Force -ErrorAction SilentlyContinue
    }
    # Exit 28 của curl là hết thời gian -Seconds, đây là kết thúc bình thường.
    $curlExit = $LASTEXITCODE

    Write-Host ''
    Write-Host 'Tóm tắt số sự kiện theo loại:'
    foreach ($key in ($state.Counts.Keys | Sort-Object)) {
        Write-Host ('  {0}: {1}' -f $key, $state.Counts[$key])
    }
    if ($state.Counts.Count -eq 0) {
        Write-Host '  (không có sự kiện nào)'
    }
    Write-Host ("Thoát curl: $curlExit (28 là hết thời gian, bình thường)")

    $ok = $true
    if ($state.Status -ne '200') {
        Write-Host "Không đúng: mã HTTP là '$($state.Status)', kỳ vọng 200."
        $ok = $false
    }
    if ($state.ContentType -notlike 'text/event-stream*') {
        Write-Host "Không đúng: Content-Type là '$($state.ContentType)', kỳ vọng text/event-stream."
        $ok = $false
    }
    if ($state.FirstEvent -ne 'status') {
        Write-Host "Không đúng: sự kiện đầu là '$($state.FirstEvent)', kỳ vọng status ngay khi mở."
        $ok = $false
    }
    if ($ok) {
        Write-Host 'KẾT QUẢ: PASS, luồng mở đúng và phát status ngay khi mở.'
        return 0
    }
    Write-Host 'KẾT QUẢ: FAIL.'
    return 1
}

$url = New-SmokeStreamUrl -Base $BaseUrl -BarValue $Bar -WatchValue $Watch
Write-Host "GET $url"
$curlPath = Get-SmokeCurlPath

$cookie = $env:IPRM_SMOKE_COOKIE
if ([string]::IsNullOrWhiteSpace($cookie)) {
    Write-Host 'Chưa đặt IPRM_SMOKE_COOKIE: chỉ kiểm trường hợp chưa đăng nhập.'
    $result = Invoke-SmokeNoCookie -CurlPath $curlPath -Url $url
}
else {
    $result = Invoke-SmokeStream -CurlPath $curlPath -Url $url -Cookie $cookie -MaxSeconds $Seconds
}
exit $result
