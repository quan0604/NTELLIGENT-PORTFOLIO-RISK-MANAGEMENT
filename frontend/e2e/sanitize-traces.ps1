# Khử thông tin nhạy cảm trong trace và báo cáo Playwright (T16-IMP-2, sửa ở T16-IMP-4).
#
# Playwright ghi cookie phiên, header CSRF và giá trị ô mật khẩu vào trace. Trước khi lưu
# bằng chứng phải chạy script này trên thư mục kết quả/báo cáo.
#
#   pwsh -File sanitize-traces.ps1 -Root C:\iprm-t16-impl-evidence
#
# Khử hai dạng xuất hiện trong thực tế:
#   1. Trường JSON: "x-csrf-token":"...", "cookie":"...", "password":"...", "csrf_token":"..."
#   2. Dòng header trong log/trace: "X-CSRF-Token: ...", "Cookie: ...", "Set-Cookie: ...",
#      "Authorization: Bearer ...", "X-Idempotency-Key: ...", kèm "ipr_session=..." và mật khẩu thử.
# Giá trị bị thay bằng [REDACTED] trong tệp rời và trong từng mục văn bản của tệp ZIP. ZIP được
# sửa tại chỗ nên giữ nguyên tên, thứ tự và mục thư mục; cuối mỗi ZIP, script kiểm lại danh sách
# mục và đọc toàn bộ mục để xác nhận CRC còn hợp lệ.
param(
    [Parameter(Mandatory = $true)][string]$Root
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null

$script:redactions = 0
$script:zipErrors = New-Object System.Collections.Generic.List[string]

$secrets = @()
if ($env:IPRM_E2E_ADMIN_PASSWORD) { $secrets += [regex]::Escape($env:IPRM_E2E_ADMIN_PASSWORD) }
if ($env:IPRM_E2E_SECRET_KEY) { $secrets += [regex]::Escape($env:IPRM_E2E_SECRET_KEY) }

# Dạng dòng header trong log. Chỉ khử giá trị nằm CÙNG DÒNG với header: phần khoảng trắng sau dấu
# hai chấm chỉ nhận dấu cách và tab ([ \t]) — không nhận \n/\r — nên header rỗng hoặc chỉ có khoảng
# trắng sẽ không khớp và dòng kế tiếp được giữ nguyên. Giá trị dừng ở khoảng trắng, dấu nháy, dấu
# phẩy hoặc ngoặc đóng để không nuốt phần JSON bao quanh chuỗi log của trace; Authorization khử cả
# tên scheme (Bearer/Basic/Token). Lookahead giữ cho lần chạy thứ hai không đổi nội dung.
$headerPatterns = @(
    @{ Pattern = '(?i)(X-CSRF-Token[ \t]*:[ \t]*)(?!\[REDACTED\])([^\s"\\,}\]]+)'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?im)(^[ \t]*X-Api-Key[ \t]*:[ \t]*)(?=[^ \t"\r\n])[^\r\n]+'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?i)(\bX-Api-Key[ \t]*:[ \t]*)(?=[^ \t"\\\r\n])[^"\\\r\n]+'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?i)(\bX-Api-Key[ \t]*:[ \t]*")(?:[^"\\\r\n]|\\.)*(")'; Replacement = '$1[REDACTED]$2' },
    @{ Pattern = '(?i)(X-Idempotency-Key[ \t]*:[ \t]*)(?!\[REDACTED\])([^\s"\\,}\]]+)'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?i)(\bAuthorization[ \t]*:[ \t]*)(?!\[REDACTED\])(?:(?:Bearer|Basic|Token)[ \t]+)?([^\s"\\,}\]]+)'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?i)(\bSet-Cookie[ \t]*:[ \t]*)(?!\[REDACTED\])(\S[^\\"\r\n]*)'; Replacement = '$1[REDACTED]' },
    @{ Pattern = '(?i)(\bCookie[ \t]*:[ \t]*)(?!\[REDACTED\])(\S[^\\"\r\n]*)'; Replacement = '$1[REDACTED]' }
)

function Invoke-Redact([string]$text) {
    # Thay giá trị đã biết trước để dòng "Cookie: ipr_session=..." về cùng một dạng ổn định,
    # nhờ vậy chạy lại script không đổi thêm nội dung.
    $text = [regex]::Replace($text, 'ipr_session=[A-Za-z0-9_\-%]+', 'ipr_session=[REDACTED]')
    $text = [regex]::Replace($text, 'Aa7![A-Za-z0-9!]{8,64}', '[REDACTED]')
    # Khóa API dạng Anthropic (sk-ant-...) ở bất kỳ trường JSON, dòng header hay URL nào.
    $beforeApiKey = $text
    $text = [regex]::Replace($text, 'sk-ant-[A-Za-z0-9_\-]{8,}', '[REDACTED]')
    if ($text -ne $beforeApiKey) { $script:redactions++ }
    foreach ($secret in $secrets) { $text = [regex]::Replace($text, $secret, '[REDACTED]') }
    # Dạng 1: trường JSON.
    $text = [regex]::Replace($text, '(?i)("(?:cookie|set-cookie|authorization|x-csrf-token|x-api-key|idempotency-key)"\s*:\s*")(?:[^"\\]|\\.)*(")', '$1[REDACTED]$2')
    $text = [regex]::Replace($text, '(?i)("(?:csrf_token|password|confirmation|new_password)"\s*:\s*")[^"]*(")', '$1[REDACTED]$2')
    # Dạng 1b: cặp name/value của header. Chỉ thay value của cùng đối tượng JSON.
    $headerNames = 'ipr_session|cookie|set-cookie|authorization|x-csrf-token|x-api-key|(?:x-)?idempotency-key'
    $objectToken = '"(?:[^"\\]|\\.)*"|[^{}"]'
    $headerObject = '(?i)\{(?=(?:' + $objectToken + ')*?"name"\s*:\s*"(?:' + $headerNames + ')")(?:' + $objectToken + ')*\}'
    $text = [regex]::Replace($text, $headerObject, {
        param($headerMatch)
        return [regex]::Replace($headerMatch.Value, '(?i)("value"\s*:\s*")(?:[^"\\]|\\.)*(")', '$1[REDACTED]$2')
    })
    # Một trường log có thể chứa JSON đã tuần tự hóa. Giải mã đúng chuỗi đó trước khi che.
    $escapedHeader = '\\+"(?:x-api-key|x-csrf-token)\\+"'
    if ($text -match $escapedHeader) {
        $text = [regex]::Replace($text, '"(?:[^"\\\r\n]|\\.)*"', {
            param($stringMatch)
            if ($stringMatch.Value -notmatch $escapedHeader) { return $stringMatch.Value }
            try {
                $decoded = ConvertFrom-Json -InputObject $stringMatch.Value -ErrorAction Stop
            } catch { return $stringMatch.Value }
            $redacted = Invoke-Redact $decoded
            if ($redacted -ceq $decoded) { return $stringMatch.Value }
            return (ConvertTo-Json -InputObject $redacted -Compress)
        })
    }
    # Dạng 1c (QAC2-F1): mảng "cookies" trong tệp .network. Hai hình dạng thực tế:
    #   - mảng chuỗi:    "cookies":["ipr_session=...; theme=dark"]  → che toàn bộ chuỗi;
    #   - mảng đối tượng: "cookies":[{"name":"ipr_session","value":"..."}] → che "value" của cookie
    #     nhạy cảm bất kể thứ tự khóa; cookie có tên khác (vd. "display") hoặc không có "value" giữ nguyên.
    # Mẫu chỉ dừng ở "]" NGOÀI chuỗi: giá trị đã che chứa "[REDACTED]" (có "]") nên không thể dùng (.*?).
    $beforeCookieArrays = $text
    $text = [regex]::Replace($text, '(?is)("cookies"\s*:\s*\[)((?:"(?:[^"\\]|\\.)*"|[^\]"])*)(\])', {
        param($cookiesMatch)
        $body = $cookiesMatch.Groups[2].Value
        if ($body -match '\{') {
            # Đối tượng cookie không lồng ngoặc; chỉ dừng ở "}" ngoài chuỗi để giữ nguyên [REDACTED].
            $body = [regex]::Replace($body, '\{(?:"(?:[^"\\]|\\.)*"|[^{}])*\}', {
                param($objectMatch)
                $object = $objectMatch.Value
                $nameMatch = [regex]::Match($object, '(?i)"name"\s*:\s*"([^"]*)"')
                $sensitive = $true
                if ($nameMatch.Success) {
                    $sensitive = @(
                        'ipr_session', 'csrf', 'csrf_token', 'x-csrf-token', 'session', 'sessionid', 'sid',
                        'token', 'auth', 'authorization', 'api_key', 'x-api-key', 'apikey',
                        'idempotency-key', 'x-idempotency-key', 'set-cookie', 'cookie'
                    ) -contains $nameMatch.Groups[1].Value.ToLowerInvariant()
                }
                if (-not $sensitive) { return $object }
                return [regex]::Replace($object, '(?i)("value"\s*:\s*")[^"]*(")', '$1[REDACTED]$2')
            })
        } else {
            $body = [regex]::Replace($body, '"[^"]*"', '"[REDACTED]"')
        }
        return $cookiesMatch.Groups[1].Value + $body + $cookiesMatch.Groups[3].Value
    })
    if ($text -ne $beforeCookieArrays) { $script:redactions++ }
    # Dạng 2: dòng header trong log/trace.
    foreach ($entry in $headerPatterns) {
        $before = $text
        $text = [regex]::Replace($text, $entry.Pattern, $entry.Replacement)
        if ($text -ne $before) { $script:redactions++ }
    }
    return $text
}

function Test-TextEntry([System.IO.Compression.ZipArchiveEntry]$entry) {
    if ($entry.FullName.EndsWith("/")) { return $false }
    return ($entry.FullName -notmatch '\.(png|jpg|jpeg|webp|gif|ttf|woff2?|ico|pdf|gz|zip)$')
}

function Invoke-RedactZip([string]$path) {
    $changed = 0
    $expectedNames = @()
    $zip = [System.IO.Compression.ZipFile]::Open($path, [System.IO.Compression.ZipArchiveMode]::Update)
    try {
        $expectedNames = @($zip.Entries | ForEach-Object { $_.FullName })
        foreach ($entry in @($zip.Entries)) {
            if (-not (Test-TextEntry $entry)) { continue }
            if ($entry.Length -eq 0) { continue }
            if ($entry.Length -gt 40MB) { continue }
            $reader = New-Object System.IO.StreamReader($entry.Open())
            $text = $reader.ReadToEnd()
            $reader.Dispose()
            $clean = Invoke-Redact $text
            if ($clean -eq $text) { continue }
            # Ghi lại tại chỗ để giữ nguyên tên, thứ tự và mục thư mục của ZIP.
            $stream = $entry.Open()
            try {
                $stream.SetLength(0)
                $writer = New-Object System.IO.StreamWriter($stream)
                $writer.Write($clean)
                $writer.Flush()
                $writer.Dispose()
            } finally {
                try { $stream.Dispose() } catch { }
            }
            $changed++
        }
    } finally {
        $zip.Dispose()
    }

    # Kiểm toàn vẹn: danh sách mục không đổi và mọi mục đọc được (CRC hợp lệ).
    $check = [System.IO.Compression.ZipFile]::OpenRead($path)
    try {
        $names = @($check.Entries | ForEach-Object { $_.FullName })
        if ($names.Count -ne $expectedNames.Count) { throw "ZIP đổi số mục: $($names.Count) so với $($expectedNames.Count)" }
        for ($i = 0; $i -lt $names.Count; $i++) {
            if ($names[$i] -ne $expectedNames[$i]) { throw "ZIP đổi tên mục tại vị trí $i`: '$($names[$i])' so với '$($expectedNames[$i])'" }
        }
        foreach ($entry in $check.Entries) {
            if ($entry.Length -eq 0) { continue }
            $stream = $entry.Open()
            try {
                $buffer = New-Object byte[] 81920
                while ($stream.Read($buffer, 0, $buffer.Length) -gt 0) { }
            } finally { $stream.Dispose() }
        }
    } finally { $check.Dispose() }
    return $changed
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

# Tệp rời trước, rồi tới ZIP: lỗi ở một ZIP không chặn phần còn lại.
$looseTouched = Invoke-RedactTree $Root

$archives = Get-ChildItem -Path $Root -Recurse -File -Filter "*.zip" -ErrorAction SilentlyContinue
$touched = 0
$verified = 0
foreach ($archive in $archives) {
    try {
        $touched += Invoke-RedactZip $archive.FullName
        $verified++
    } catch {
        $script:zipErrors.Add("$($archive.Name): $($_.Exception.Message)")
    }
}

$errorNote = ""
if ($script:zipErrors.Count -gt 0) { $errorNote = " · LỖI ZIP: $($script:zipErrors -join '; ')" }
Write-Output "Đã khử: $($script:redactions) lượt thay trong $touched mục thuộc $($archives.Count) tệp nén (đã kiểm toàn vẹn $verified), $looseTouched tệp rời.$errorNote"
if ($script:zipErrors.Count -gt 0) { exit 1 }
