# Luồng demo v2 qua biên HTTPS, kiểm E1–E9 (V2 · gói C5). Chạy sau khi stack đã healthy và demo-seed.sh đã chạy.
#
#   .\demo-flow-v2.ps1                                          # https://localhost:8443, project iprm-demo
#   .\demo-flow-v2.ps1 -BaseUrl https://localhost:8443 -ProjectName iprm-v2ci
#   .\demo-flow-v2.ps1 -FailOnPurpose                           # cố ý kiểm sai một giá trị: phải thoát khác 0
#
# Biến môi trường: ADMIN_PASSWORD (mật khẩu quản trị đã seed); DEMO_ADMIN_EMAIL (mặc định admin@example.com).
# Không in mật khẩu, cookie hay token. Đáp án và cách tính: docs/tv2/demo-flow-v2-ky-vong.md.
# Chạy được với pwsh 7 (CI, Linux) và Windows PowerShell 5.1.

param(
    [string]$BaseUrl = "https://localhost:8443",
    [string]$ProjectName = "iprm-demo",
    [switch]$FailOnPurpose
)

$ErrorActionPreference = "Stop"
$origin = $BaseUrl.TrimEnd('/')
$deployDir = $PSScriptRoot
$fixtureCsv = Join-Path $PSScriptRoot "../docs/tv3/v2/fixtures/fx4_import.csv"
$newsSql = Join-Path $PSScriptRoot "qa/e9-news-fixture.sql"
$mailpitMessages = "http://127.0.0.1:8025/api/v1/messages?limit=200"
$password = "mat-khau-demo-v2-2026"
$ts = [DateTime]::UtcNow.ToString("yyyyMMddHHmmss")
$ownerEmail = "demo.v2.owner.$ts@example.com"
$memberEmail = "demo.v2.member.$ts@example.com"
$outsiderEmail = "demo.v2.outsider.$ts@example.com"
$adminEmail = if ($env:DEMO_ADMIN_EMAIL) { $env:DEMO_ADMIN_EMAIL } else { "admin@example.com" }
$adminPassword = $env:ADMIN_PASSWORD
# Với -FailOnPurpose, một kỳ vọng (NAV) được cố ý đặt sai để chứng minh script thoát khác 0.
$navExpected = if ($FailOnPurpose) { "99989978" } else { "99989977" }
$disclaimerExpected = "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, " +
    "không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. " +
    "Hãy kiểm tra lại trước khi ra quyết định."
$script:Pass = 0
$script:Total = 0

function Write-Result([string]$Name, [bool]$Ok, [string]$Detail = "") {
    $script:Total++
    if ($Ok) {
        $script:Pass++
        Write-Host ("PASS  {0}" -f $Name)
    } else {
        Write-Host ("FAIL  {0}  ({1})" -f $Name, $Detail)
    }
}

function Test-Value([string]$Name, $Actual, $Expected) {
    $actualText = if ($null -eq $Actual) { "<null>" } else { [string]$Actual }
    $expectedText = if ($null -eq $Expected) { "<null>" } else { [string]$Expected }
    Write-Result $Name ($actualText -ceq $expectedText) ("mong đợi={0}, thực tế={1}" -f $expectedText, $actualText)
}

function Test-Num([string]$Name, $Actual, $Expected) {
    $ok = $false
    try { $ok = ([decimal]$Actual -eq [decimal]$Expected) } catch { $ok = $false }
    Write-Result $Name $ok ("mong đợi={0}, thực tế={1}" -f $Expected, $Actual)
}

# Gọi HTTP và trả về mã trạng thái + nội dung. Hoạt động với pwsh 7 (HttpResponseMessage) và 5.1 (HttpWebResponse).
function Invoke-Api {
    param(
        [Parameter(Mandatory = $true)][string]$Method,
        [Parameter(Mandatory = $true)][string]$Path,
        $Sess = $null,
        [string]$Csrf = "",
        $Body = $null,
        [string]$ContentType = "",
        [string]$OutFile = ""
    )
    $headers = @{ "Origin" = $origin }
    if ($Csrf) { $headers["X-CSRF-Token"] = $Csrf }
    $p = @{ Method = $Method; Uri = ($origin + $Path); Headers = $headers; UseBasicParsing = $true; ErrorAction = "Stop" }
    if ($null -ne $Sess) { $p["WebSession"] = $Sess }
    if ($null -ne $Body) {
        if ($Body -is [byte[]]) {
            $p["Body"] = $Body
            $p["ContentType"] = $ContentType
        } else {
            $p["Body"] = [System.Text.Encoding]::UTF8.GetBytes([string]$Body)
            $p["ContentType"] = "application/json; charset=utf-8"
        }
    }
    if ($OutFile) { $p["OutFile"] = $OutFile; $p["PassThru"] = $true }
    try {
        $r = Invoke-WebRequest @p
        return [pscustomobject]@{ Status = [int]$r.StatusCode; Content = [string]$r.Content }
    }
    catch {
        $resp = $_.Exception.Response
        if ($null -eq $resp) { throw }
        $content = ""
        try {
            if ($resp -is [System.Net.HttpWebResponse]) {
                $reader = New-Object System.IO.StreamReader($resp.GetResponseStream(), [System.Text.Encoding]::UTF8)
                $content = $reader.ReadToEnd()
                $reader.Close()
            } else {
                $content = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
            }
        } catch { $content = "" }
        return [pscustomobject]@{ Status = [int]$resp.StatusCode; Content = $content }
    }
}

function Read-Json($Resp) {
    if ($null -eq $Resp -or [string]::IsNullOrWhiteSpace($Resp.Content)) { return $null }
    try { return ($Resp.Content | ConvertFrom-Json) } catch { return $null }
}

# Một bước: gọi API, kiểm mã trạng thái, ghi PASS/FAIL và trả về JSON.
function Invoke-Check([string]$Name, [string]$Method, [string]$Path, $Who, $Body = $null, [int]$Expect = 200) {
    $csrf = ""
    $sess = $null
    if ($null -ne $Who) { $sess = $Who.Sess; if ($Method -ne "GET") { $csrf = $Who.Csrf } }
    $r = Invoke-Api -Method $Method -Path $Path -Sess $sess -Csrf $csrf -Body $Body
    $ok = ($r.Status -eq $Expect)
    Write-Result $Name $ok ("HTTP {0}, mong đợi {1}" -f $r.Status, $Expect)
    return [pscustomobject]@{ Ok = $ok; Status = $r.Status; Json = (Read-Json $r) }
}

# Tải tệp multipart (template_id + file) và kiểm 202.
function Invoke-Upload([string]$Name, $Who, [string]$Path, [string]$FilePath, [string]$TemplateId) {
    $boundary = "----iprmv2" + [guid]::NewGuid().ToString("N")
    $enc = [System.Text.Encoding]::UTF8
    $ms = New-Object System.IO.MemoryStream
    $pre = $enc.GetBytes("--$boundary`r`nContent-Disposition: form-data; name=`"template_id`"`r`n`r`n$TemplateId`r`n--$boundary`r`nContent-Disposition: form-data; name=`"file`"; filename=`"fx4_import.csv`"`r`nContent-Type: text/csv`r`n`r`n")
    $ms.Write($pre, 0, $pre.Length)
    $fileBytes = [System.IO.File]::ReadAllBytes($FilePath)
    $ms.Write($fileBytes, 0, $fileBytes.Length)
    $post = $enc.GetBytes("`r`n--$boundary--`r`n")
    $ms.Write($post, 0, $post.Length)
    $bytes = $ms.ToArray()
    $r = Invoke-Api -Method "POST" -Path $Path -Sess $Who.Sess -Csrf $Who.Csrf -Body $bytes -ContentType ("multipart/form-data; boundary=" + $boundary)
    Write-Result $Name ($r.Status -eq 202) ("HTTP {0}, mong đợi 202" -f $r.Status)
    return [pscustomobject]@{ Status = $r.Status; Json = (Read-Json $r) }
}

# Đăng ký (409 là bình thường) rồi đăng nhập MỘT lần. Nginx giới hạn đăng nhập: 429 thì chờ theo retry_after_seconds.
function New-Session([string]$Email, [string]$Pass) {
    $sess = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $cred = '{"email":"' + $Email + '","password":"' + $Pass + '"}'
    Invoke-Api -Method "POST" -Path "/api/v1/auth/register" -Sess $sess -Body $cred | Out-Null
    $login = $null
    for ($attempt = 1; $attempt -le 6; $attempt++) {
        $login = Invoke-Api -Method "POST" -Path "/api/v1/auth/login" -Sess $sess -Body $cred
        if ($login.Status -ne 429) { break }
        $wait = 15
        $err = (Read-Json $login)
        if ($null -ne $err -and $null -ne $err.error -and $err.error.retry_after_seconds) {
            $wait = [int]$err.error.retry_after_seconds + 1
        }
        Start-Sleep -Seconds $wait
    }
    if ($login.Status -ne 200) { throw ("đăng nhập thất bại, HTTP {0}" -f $login.Status) }
    $csrf = [string]((Read-Json $login).csrf_token)
    return [pscustomobject]@{ Sess = $sess; Csrf = $csrf }
}

# Lệnh compose của project; stderr của docker không được biến thành lỗi PowerShell.
function Invoke-Dc([string[]]$DcArgs, [string]$Stdin = $null) {
    $full = @("compose", "-p", $ProjectName, "-f", "compose.yaml", "-f", "compose.mail.yaml") + $DcArgs
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    Push-Location $deployDir
    try {
        if ($null -ne $Stdin) { $out = $Stdin | & docker @full } else { $out = & docker @full }
        $rc = $LASTEXITCODE
    }
    finally {
        Pop-Location
        $ErrorActionPreference = $prev
    }
    return [pscustomobject]@{ Rc = $rc; Out = ((@($out) | ForEach-Object { "$_" }) -join "`n").Trim() }
}

function Invoke-Sql([string]$Sql) {
    $r = Invoke-Dc @("exec", "-T", "postgres", "psql", "-U", "iprm", "-d", "iprm", "-At", "-v", "ON_ERROR_STOP=1", "-f", "-") $Sql
    if ($r.Rc -ne 0) { throw ("SQL lỗi, rc={0}" -f $r.Rc) }
    return $r.Out
}

function Invoke-Worker([string[]]$WorkerArgs) {
    return Invoke-Dc (@("exec", "-T", "worker", "python", "-m", "app.worker", "--once") + $WorkerArgs)
}

function Get-MailCount([string]$Recipient) {
    $list = Invoke-RestMethod -Uri $mailpitMessages -Method Get
    $hits = @($list.messages | Where-Object {
        (@($_.To | ForEach-Object { $_.Address }) -contains $Recipient) -and ($_.Subject -like "*Cảnh báo*")
    })
    return $hits.Count
}

Write-Output ("Luồng demo v2 qua {0} (project {1}, người dùng {2})" -f $origin, $ProjectName, $ownerEmail)
if ([string]::IsNullOrEmpty($adminPassword)) {
    Write-Output "Thiếu biến môi trường ADMIN_PASSWORD (mật khẩu quản trị đã seed)."
    exit 2
}

$owner = $null
$vn = ""
$msa = ""
$abc = ""
$aapl = ""
$today = ""
try {
    $today = (Invoke-Sql "SELECT (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;").Trim()
    $owner = New-Session $ownerEmail $password
    Write-Result "Đăng ký và đăng nhập một lần (chủ tài khoản demo)" ($owner.Csrf -ne "") "không có csrf_token"
    $msa = (Invoke-Sql "SELECT id FROM assets WHERE symbol = 'MSA' AND exchange = 'XSTC' AND is_active ORDER BY id LIMIT 1;").Trim()
    $abc = (Invoke-Sql "SELECT id FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC' AND is_active ORDER BY id LIMIT 1;").Trim()
    $aapl = (Invoke-Sql "SELECT id FROM assets WHERE symbol = 'AAPL' AND is_active ORDER BY id LIMIT 1;").Trim()
    Write-Result "Lấy id mã MSA, ABC, AAPL từ DB (psql)" ([bool]($msa -and $abc -and $aapl)) ("msa=$msa abc=$abc aapl=$aapl")
} catch {
    Write-Result "Khởi tạo (đăng nhập, id mã, ngày hôm nay)" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E1 · Danh mục VND: tiền và NAV
Write-Output ""
Write-Output "== E1 · Danh mục VND: nạp tiền, mua mã VN, đổi tiền, mua mã Mỹ, tiền mặt và NAV =="
$buy = $null
$val = $null
try {
    $created = Invoke-Check "E1 tạo danh mục VND (201)" "POST" "/api/v1/portfolios" $owner ('{"name":"Danh mục VND demo v2 ' + $ts + '","base_currency":"VND"}') 201
    $vn = [string]$created.Json.id
    $txPath = "/api/v1/portfolios/$vn/transactions"
    $null = Invoke-Check "E1 nạp 100000000 VND (201)" "POST" $txPath $owner '{"type":"deposit","trade_date":"2026-10-13","currency":"VND","amount":"100000000"}' 201
    $buy = Invoke-Check "E1 mua 100 MSA giá 66820, không nhập phí (201)" "POST" $txPath $owner ('{"type":"buy","trade_date":"2026-10-13","asset_id":"' + $msa + '","quantity":"100","price":"66820"}') 201
    $fx = Invoke-Check "E1 đổi 25400000 VND sang USD, tỷ giá 25400 (201)" "POST" $txPath $owner '{"type":"fx_exchange","trade_date":"2026-10-13","fx_from":"VND","fx_to":"USD","amount":"25400000","fx_rate":"25400"}' 201
    Test-Num "E1 số USD nhận được = 1000.00" $fx.Json.fx_to_amount "1000.00"
    $null = Invoke-Check "E1 mua 5 AAPL giá 100.00 (201)" "POST" $txPath $owner ('{"type":"buy","trade_date":"2026-10-13","asset_id":"' + $aapl + '","quantity":"5","price":"100.00"}') 201
    $val = Invoke-Check "E1 định giá danh mục ngày 2026-10-13 (200)" "GET" "/api/v1/portfolios/$vn/valuation?as_of=2026-10-13" $owner
    Test-Value "E1 tiền mặt VND = 67907977" $val.Json.cash "67907977"
    Test-Value "E1 giá trị vị thế = 19382000" $val.Json.positions_value "19382000"
    Test-Value "E1 NAV = 99989977 (tính tay)" $val.Json.nav $navExpected
} catch {
    Write-Result "E1 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E2 · Phí và tiền theo đồng tiền
Write-Output ""
Write-Output "== E2 · Phí, tiền theo đồng tiền, biểu phí =="
try {
    Test-Num "E2 phí mua MSA = 0.15% x 6682000 = 10023" $buy.Json.fee "10023"
    $rows = @($val.Json.cash_by_currency)
    $usdRow = $rows | Where-Object { $_.currency -eq "USD" } | Select-Object -First 1
    $vndRow = $rows | Where-Object { $_.currency -eq "VND" } | Select-Object -First 1
    Test-Num "E2 tiền USD sau mua AAPL = 500.00" $usdRow.amount "500.00"
    Test-Num "E2 tiền VND theo bảng tiền = 67907977" $vndRow.amount "67907977"
    Test-Num "E2 lãi/lỗ chưa thực hiện = -10023 (chỉ do phí)" $val.Json.unrealized_pnl "-10023"
    $fees = Invoke-Check "E2 biểu phí (200)" "GET" "/api/v1/fee-schedules" $owner
    $xstc = @($fees.Json.items) | Where-Object { $_.exchange_mic -eq "XSTC" } | Select-Object -First 1
    Test-Num "E2 biểu phí XSTC mua = 0.0015" $xstc.buy_fee_rate "0.0015"
} catch {
    Write-Result "E2 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E3 · Nhập sao kê
Write-Output ""
Write-Output "== E3 · Nhập sao kê: 25 hợp lệ, 5 lỗi, nhập lại 0 dòng mới =="
try {
    $imp = Invoke-Check "E3 tạo danh mục nhập sao kê VND (201)" "POST" "/api/v1/portfolios" $owner ('{"name":"Sao kê E3 ' + $ts + '","base_currency":"VND"}') 201
    $impId = [string]$imp.Json.id
    $tpl = Invoke-Check "E3 danh sách mẫu nhập (200)" "GET" "/api/v1/import-templates" $owner
    $tplId = [string](@($tpl.Json.items) | Where-Object { $_.code -eq "IPRM_STANDARD" } | Select-Object -First 1).id
    $up1 = Invoke-Upload "E3 tải tệp fx4 và xem trước (202)" $owner "/api/v1/portfolios/$impId/imports" $fixtureCsv $tplId
    Test-Num "E3 xem trước: 30 dòng" $up1.Json.rows_total "30"
    Test-Num "E3 xem trước: 25 dòng hợp lệ" $up1.Json.rows_ok "25"
    Test-Num "E3 xem trước: 5 dòng lỗi" $up1.Json.rows_error "5"
    $c1 = Invoke-Check "E3 ghi các dòng hợp lệ (200)" "POST" ("/api/v1/portfolios/$impId/imports/" + $up1.Json.id + "/commit") $owner '{"mode":"valid_only"}' 200
    Test-Num "E3 ghi: 25 dòng mới" $c1.Json.created "25"
    $up2 = Invoke-Upload "E3 tải lại cùng tệp và xem trước (202)" $owner "/api/v1/portfolios/$impId/imports" $fixtureCsv $tplId
    $c2 = Invoke-Check "E3 ghi lại (200)" "POST" ("/api/v1/portfolios/$impId/imports/" + $up2.Json.id + "/commit") $owner '{"mode":"valid_only"}' 200
    Test-Num "E3 nhập lại: 0 dòng mới" $c2.Json.created "0"
} catch {
    Write-Result "E3 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E4 · So sánh chỉ số (tài khoản quản trị)
Write-Output ""
Write-Output "== E4 · Danh mục so sánh chỉ số mẫu 2026 =="
try {
    $adm = New-Session $adminEmail $adminPassword
    $list = Invoke-Check "E4 danh sách danh mục quản trị (200)" "GET" "/api/v1/portfolios" $adm
    $bench = @($list.Json.items) | Where-Object { $_.name -eq "Danh mục so sánh chỉ số mẫu 2026" } | Select-Object -First 1
    $bid = [string]$bench.id
    Write-Result "E4 tìm thấy danh mục so sánh mẫu" ($bid -ne "") "không tìm thấy theo tên"
    foreach ($code in @("VNINDEX", "VN30", "SPX")) {
        $b = Invoke-Check ("E4 $code, kỳ 1M, as_of 2026-10-23 (200)") "GET" ("/api/v1/portfolios/$bid/benchmark?code=$code&period=1M&as_of=2026-10-23") $adm
        Test-Value "E4 $code status = ok" $b.Json.status "ok"
        Write-Result "E4 $code có ≥ 20 quan sát" ([int]$b.Json.observations -ge 20) ("quan sát=" + $b.Json.observations)
    }
} catch {
    Write-Result "E4 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E5 · Cảnh báo kênh email, Mailpit
Write-Output ""
Write-Output "== E5 · Cảnh báo kênh email: đánh giá, thư trong Mailpit, chạy lại không gửi thêm =="
try {
    $rule = Invoke-Check "E5 tạo quy tắc giá MSA, ngưỡng 5%, kênh email (201)" "POST" "/api/v1/alert-rules" $owner ('{"kind":"price_change","threshold":"5","channels":["email"],"asset_id":"' + $msa + '","window_days":1,"cooldown_hours":24,"enabled":true}') 201
    $rid = [string]$rule.Json.id
    $dates = @((Invoke-Sql "SELECT session_date FROM trading_calendars WHERE calendar_id = 'XSTC' AND session_date <= (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date ORDER BY session_date DESC LIMIT 2;") -split "`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $sNow = $dates[0]
    $sPrev = $dates[1]
    # Giá mô phỏng: phiên trước 66000 (nếu chưa có), phiên hiện tại = phiên trước x 1.06 (biến động +6%).
    $null = Invoke-Sql ("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) VALUES (" + $msa + ", '" + $sPrev + "', 66000.00000000, 'fixture', true, 'VND') ON CONFLICT DO NOTHING;")
    $null = Invoke-Sql ("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) SELECT asset_id, '" + $sNow + "', ROUND(close * 1.06, 8), 'fixture', true, 'VND' FROM price_history WHERE asset_id = " + $msa + " AND session_date = '" + $sPrev + "' ON CONFLICT DO NOTHING;")
    $chg = Invoke-Sql ("SELECT round((s.close / p.close - 1) * 100, 2) FROM price_history s JOIN price_history p ON p.asset_id = s.asset_id WHERE s.asset_id = " + $msa + " AND s.session_date = '" + $sNow + "' AND p.session_date = '" + $sPrev + "';")
    Write-Result "E5 MSA biến động giữa hai phiên ≥ 5%" ([decimal]$chg -ge 5) ("biến động=" + $chg)
    $w1 = Invoke-Worker @("--job", "evaluate-alerts", "--as-of", $sNow)
    Write-Result "E5 evaluate-alerts lần 1 thoát 0" ($w1.Rc -eq 0) ("rc=" + $w1.Rc)
    $ev1 = Invoke-Check "E5 sự kiện của quy tắc (200)" "GET" "/api/v1/alert-rules/$rid/events" $owner
    $evCount1 = @($ev1.Json.items).Count
    Write-Result "E5 quy tắc có ≥ 1 sự kiện" ($evCount1 -ge 1) ("sự kiện=" + $evCount1)
    $mail1 = Get-MailCount $ownerEmail
    Write-Result "E5 Mailpit: có thư cảnh báo tới chủ tài khoản" ($mail1 -ge 1) ("thư=" + $mail1)
    $w2 = Invoke-Worker @("--job", "evaluate-alerts", "--as-of", $sNow)
    Write-Result "E5 chạy lại evaluate-alerts thoát 0" ($w2.Rc -eq 0) ("rc=" + $w2.Rc)
    $ev2 = Invoke-Check "E5 sự kiện sau khi chạy lại (200)" "GET" "/api/v1/alert-rules/$rid/events" $owner
    Test-Num "E5 chạy lại: số sự kiện không đổi" @($ev2.Json.items).Count $evCount1
    Test-Num "E5 chạy lại: số thư không tăng" (Get-MailCount $ownerEmail) $mail1
} catch {
    Write-Result "E5 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E6 · Báo cáo
Write-Output ""
Write-Output "== E6 · Báo cáo: tạo, worker build-reports, tải tệp, SHA-256 khớp =="
try {
    $rep = Invoke-Check "E6 tạo báo cáo xlsx kỳ 2026-10-01..15 (202)" "POST" "/api/v1/portfolios/$vn/reports" $owner '{"period_kind":"custom","period_start":"2026-10-01","period_end":"2026-10-15","format":"xlsx"}' 202
    $jobId = [string]$rep.Json.id
    $wr = Invoke-Worker @("--job", "build-reports")
    Write-Result "E6 worker build-reports thoát 0" ($wr.Rc -eq 0) ("rc=" + $wr.Rc)
    $job = Invoke-Check "E6 trạng thái báo cáo (200)" "GET" "/api/v1/portfolios/$vn/reports/$jobId" $owner
    Test-Value "E6 trạng thái = done" $job.Json.status "done"
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("demo-v2-" + $ts + ".xlsx")
    $dl = Invoke-Api -Method "GET" -Path "/api/v1/portfolios/$vn/reports/$jobId/file" -Sess $owner.Sess -OutFile $tmp
    Write-Result "E6 tải tệp (200)" ($dl.Status -eq 200) ("HTTP " + $dl.Status)
    $sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $tmp).Hash
    Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
    Test-Value "E6 SHA-256 tệp = file_sha256" $sha ([string]$job.Json.file_sha256).ToUpper()
    $listRep = Invoke-Check "E6 danh sách báo cáo (200)" "GET" "/api/v1/portfolios/$vn/reports" $owner
    Write-Result "E6 danh sách có báo cáo vừa tạo" ([bool](@($listRep.Json.items) | Where-Object { $_.id -eq $jobId })) "không thấy job"
} catch {
    Write-Result "E6 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E7 · Danh sách theo dõi và bộ lọc
Write-Output ""
Write-Output "== E7 · Danh sách theo dõi, báo giá và bộ lọc =="
try {
    $wl = Invoke-Check "E7 tạo danh sách theo dõi (201)" "POST" "/api/v1/watchlists" $owner ('{"name":"Theo dõi E7 ' + $ts + '"}') 201
    $wlId = [string]$wl.Json.id
    $null = Invoke-Check "E7 thêm MSA vào danh sách (201)" "POST" "/api/v1/watchlists/$wlId/items" $owner ('{"asset_id":"' + $msa + '"}') 201
    $wls = Invoke-Check "E7 danh sách theo dõi của tôi (200)" "GET" "/api/v1/watchlists" $owner
    $mine = @($wls.Json.items) | Where-Object { $_.id -eq $wlId } | Select-Object -First 1
    $mineItems = @(@($mine.items) | Where-Object { $null -ne $_ })
    Test-Num "E7 danh sách có 1 mã" $mineItems.Count "1"
    Test-Value "E7 mã trong danh sách là MSA" $mineItems[0].symbol "MSA"
    $qt = Invoke-Check "E7 báo giá theo dõi, as_of 2026-10-13 (200)" "GET" "/api/v1/watchlists/$wlId/quotes?as_of=2026-10-13" $owner
    Test-Value "E7 báo giá: MSA, VND" ((@($qt.Json.quotes)[0]).symbol + "/" + (@($qt.Json.quotes)[0]).currency) "MSA/VND"
    $scr = Invoke-Check "E7 bộ lọc sàn XSTC (200)" "GET" "/api/v1/screener?exchange=XSTC" $owner
    Write-Result "E7 bộ lọc có kết quả" ([int]$scr.Json.total -ge 1) ("tổng=" + $scr.Json.total)
    Write-Result "E7 mọi kết quả thuộc XSTC" (@($scr.Json.items | Where-Object { $_.exchange -ne "XSTC" }).Count -eq 0) "có mã khác sàn"
} catch {
    Write-Result "E7 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E8 · Nhóm lớp giao dịch giấy
Write-Output ""
Write-Output "== E8 · Nhóm lớp giấy: hai người đặt lệnh, khớp, xếp hạng, người ngoài nhận 404 =="
try {
    $base = [DateTime]::ParseExact($today, "yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture)
    $gStart = $base.AddDays(-30).ToString("yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture)
    $gEnd = $base.AddDays(60).ToString("yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture)
    # Giá mục tiêu: hai phiên XSTC từ hôm nay trở đi (mã ABC, 11000), thêm phiên liền trước làm giá tham chiếu (QĐ 22 Điều 33 khoản 2, T31). Khớp ở phiên mục tiêu, kiểm bằng as_of = phiên thứ hai.
    $null = Invoke-Sql ("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) SELECT a.id, t.session_date, 11000.00000000, 'fixture', true, 'VND' FROM assets a CROSS JOIN ((SELECT session_date FROM trading_calendars WHERE calendar_id = 'XSTC' AND session_date < '" + $today + "' ORDER BY session_date DESC LIMIT 1) UNION ALL (SELECT session_date FROM trading_calendars WHERE calendar_id = 'XSTC' AND session_date >= '" + $today + "' ORDER BY session_date LIMIT 2)) t WHERE a.symbol = 'ABC' AND a.exchange = 'XSTC' ON CONFLICT DO NOTHING;")
    $s1 = (Invoke-Sql ("SELECT session_date FROM trading_calendars WHERE calendar_id = 'XSTC' AND session_date >= '" + $today + "' ORDER BY session_date LIMIT 1 OFFSET 1;")).Trim()
    $grp = Invoke-Check "E8 tạo nhóm lớp, ngày tương đối (201)" "POST" "/api/v1/paper-groups" $owner ('{"name":"Lớp E8 ' + $ts + '","start_cash":"100000000","currency":"VND","start_date":"' + $gStart + '","end_date":"' + $gEnd + '"}') 201
    $gid = [string]$grp.Json.id
    $gPid = [string]$grp.Json.portfolio_id
    $gCode = [string]$grp.Json.join_code
    $member = New-Session $memberEmail $password
    $join = Invoke-Check "E8 thành viên tham gia bằng mã (200)" "POST" "/api/v1/paper-groups/join" $member ('{"join_code":"' + $gCode + '"}') 200
    $mPid = [string]$join.Json.portfolio_id
    $oOrd = Invoke-Check "E8 chủ nhóm đặt mua 100 ABC (201)" "POST" "/api/v1/portfolios/$gPid/paper-orders" $owner ('{"asset_id":"' + $abc + '","side":"buy","quantity":"100"}') 201
    Test-Value "E8 lệnh của chủ đang chờ" $oOrd.Json.status "pending"
    $mOrd = Invoke-Check "E8 thành viên đặt mua 200 ABC (201)" "POST" "/api/v1/portfolios/$mPid/paper-orders" $member ('{"asset_id":"' + $abc + '","side":"buy","quantity":"200"}') 201
    Test-Value "E8 lệnh của thành viên đang chờ" $mOrd.Json.status "pending"
    $wm = Invoke-Worker @("--job", "match-paper-orders", "--as-of", $s1)
    Write-Result "E8 match-paper-orders --as-of $s1 thoát 0" ($wm.Rc -eq 0) ("rc=" + $wm.Rc)
    $oList = Invoke-Check "E8 lệnh của chủ nhóm (200)" "GET" "/api/v1/portfolios/$gPid/paper-orders" $owner
    $o1 = @($oList.Json.items)[0]
    Test-Value "E8 lệnh của chủ đã khớp" $o1.status "filled"
    Test-Num "E8 giá khớp = 11000" $o1.fill_price "11000"
    $mList = Invoke-Check "E8 lệnh của thành viên (200)" "GET" "/api/v1/portfolios/$mPid/paper-orders" $member
    Test-Value "E8 lệnh của thành viên đã khớp" (@($mList.Json.items)[0]).status "filled"
    $lb = Invoke-Check "E8 bảng xếp hạng nhóm (200)" "GET" "/api/v1/paper-groups/$gid/leaderboard" $owner
    $items = @($lb.Json.items)
    Test-Num "E8 xếp hạng có 2 thành viên" $items.Count "2"
    Write-Result "E8 mỗi thành viên có 1 giao dịch" (@($items | Where-Object { $_.trades -eq 1 }).Count -eq 2) "số giao dịch không khớp"
    $outsider = New-Session $outsiderEmail $password
    $null = Invoke-Check -Name "E8 người ngoài nhóm đọc bảng xếp hạng: 404" -Method "GET" -Path "/api/v1/paper-groups/$gid/leaderboard" -Who $outsider -Body $null -Expect 404
} catch {
    Write-Result "E8 · lỗi thực thi" $false $_.Exception.Message
}

# ------------------------------------------------------------------ E9 · Trợ lý AI (stub)
Write-Output ""
Write-Output "== E9 · Trợ lý: bật, tóm tắt stub, câu miễn trừ, tin đã duyệt =="
try {
    $fixtureSql = Get-Content -Raw -Encoding UTF8 -LiteralPath $newsSql
    $newsLoad = Invoke-Dc @("exec", "-T", "postgres", "psql", "-U", "iprm", "-d", "iprm", "-v", "ON_ERROR_STOP=1", "-f", "-") $fixtureSql
    Write-Result "E9 nạp tin mẫu fixture (psql)" ($newsLoad.Rc -eq 0) ("rc=" + $newsLoad.Rc)
    $null = Invoke-Check "E9 bật trợ lý trong hồ sơ (200)" "PATCH" "/api/v1/profile" $owner '{"assistant_enabled":true}' 200
    $sum = Invoke-Check "E9 tóm tắt trợ lý, as_of 2026-10-23 (200)" "POST" "/api/v1/portfolios/$vn/assistant/summary" $owner '{"as_of":"2026-10-23"}' 200
    Test-Value "E9 câu miễn trừ nguyên văn" $sum.Json.disclaimer $disclaimerExpected
    Test-Value "E9 guard_status = ok" $sum.Json.guard_status "ok"
    $news = Invoke-Check "E9 tin đã duyệt, as_of 2026-11-27 (200)" "GET" "/api/v1/portfolios/$vn/assistant/news?as_of=2026-11-27" $owner
    # Tin fixture e9-a (tăng 5%) được hiển thị; tin e9-b ("Nên mua ...") là khuyến nghị nên bị G1 loại, không được trả.
    $nItems = @(@($news.Json.items) | Where-Object { @($_.symbols) -contains "MSA" })
    Test-Num "E9 tin về MSA đã duyệt: đúng 1 tin" $nItems.Count "1"
    Write-Result "E9 tin hiển thị là tin tăng 5% sau báo cáo quý" (@($nItems | Where-Object { $_.title -like "*tăng 5%*" }).Count -eq 1) "tiêu đề không khớp"
    Write-Result "E9 tin khuyến nghị 'Nên mua' bị loại" (@(@($news.Json.items) | Where-Object { $_.title -like "*Nên mua*" }).Count -eq 0) "tin khuyến nghị còn hiển thị"
} catch {
    Write-Result "E9 · lỗi thực thi" $false $_.Exception.Message
}

Write-Output ""
Write-Output ("Tổng hợp: {0}/{1} bước PASS." -f $script:Pass, $script:Total)
$failures = $script:Total - $script:Pass
if ($failures -gt 0) {
    Write-Output ("Có {0} bước FAIL." -f $failures)
    exit 1
}
Write-Output "Luồng demo v2 hoàn tất."
exit 0
