# IPRM V3 · dựng sạch và trạng thái nghiệm thu

Ứng viên sản phẩm F12: `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`. Hồ sơ đang mở, **chưa đủ điều kiện ký**: website 9443 đang phục vụ bản cũ hơn ứng viên; staging thực và kiểm thật còn chờ bằng chứng. Phần README 2.0 bên dưới giữ hướng dẫn V2.

## Dựng V3 trên máy thử sạch

Chỉ dùng máy hoặc VM thử đã xác minh có Docker daemon và storage độc lập với máy website. Tên project và Docker context khác nhau chưa chứng minh cách ly. Overlay V3 dùng tag và subnet cố định nên build trên daemon dùng chung có thể làm thay đổi tài nguyên hiện có. Nếu chưa xác minh được máy, daemon và storage riêng, DỪNG. Lần đầu build cần mạng.

Dùng một phiên PowerShell dành riêng cho lượt thử. Trên máy website, chỉ đọc ID bằng `docker info --format '{{.ID}}'` và ghi lại qua kênh vận hành. Trên máy thử, xác minh context trỏ đúng daemon thử và nhập ID được bảo vệ vào khối bên dưới. Không dùng lại phiên shell này cho website. Khối đầu định nghĩa các hàm kiểm. Hàm xóa biến môi trường kế thừa trong tiến trình PowerShell, giữ các biến hệ điều hành cần cho công cụ và đặt cấu hình thử tường minh. Docker dùng context được chỉ định sau khi làm sạch môi trường.

~~~powershell
$ErrorActionPreference = 'Stop'

function Set-F12Environment {
  $keep = @('PATH','PATHEXT','SYSTEMROOT','WINDIR','COMSPEC','USERPROFILE',
    'HOMEDRIVE','HOMEPATH','TEMP','TMP','APPDATA','LOCALAPPDATA','PROGRAMDATA',
    'ALLUSERSPROFILE','PROGRAMFILES','PROGRAMFILES(X86)','PSMODULEPATH')
  foreach ($entry in @(Get-ChildItem Env:)) {
    if ($keep -notcontains $entry.Name) {
      Remove-Item -LiteralPath ("Env:" + $entry.Name) -ErrorAction Stop
    }
  }
  $env:EDGE_HTTP_PORT = '19491'
  $env:EDGE_HTTPS_PORT = '19492'
  $env:MAILPIT_UI_PORT = '19493'
  $env:IPRM_PUBLIC_BASE_URL = 'https://localhost:19492'
  $env:ALLOWED_ORIGINS = 'https://localhost:19492'
  $env:IPRM_SMTP_URL = 'smtp://mailpit:1025'
  $env:IPRM_SMTP_FROM = 'iprm-demo@localhost'
  $env:IPRM_SMTP_STARTTLS = 'false'
  $env:IPRM_AI_PROVIDER = 'stub'
  $env:IPRM_FEED_MODE = 'simulated'
  $env:IPRM_FEED_SPOT_WS = 'ws://127.0.0.1:1'
  $env:IPRM_FEED_FUTURES_WS = 'ws://127.0.0.1:1'
  $env:IPRM_FEED_SPOT_REST = 'http://127.0.0.1:1'
  $env:IPRM_FEED_FUTURES_REST = 'http://127.0.0.1:1'
}

function Assert-F12EnvFile([string]$EnvFile) {
  $seen = @{}
  foreach ($line in @(Get-Content -LiteralPath $EnvFile -Encoding UTF8 -ErrorAction Stop)) {
    if ($line -match '^\s*(#.*)?$') { continue }
    if ($line -cmatch '^SECRET_KEY=[0-9a-f]{64}$') { $key = 'SECRET_KEY' }
    elseif ($line -cmatch '^POSTGRES_PASSWORD=[0-9a-f]{48}$') { $key = 'POSTGRES_PASSWORD' }
    else { throw 'Tệp env thử có khóa hoặc định dạng không được phép' }
    if ($seen.ContainsKey($key)) { throw 'Tệp env thử có khóa trùng' }
    $seen[$key] = $true
  }
  if ($seen.Count -ne 2) { throw 'Tệp env thử thiếu khóa bắt buộc' }
}

function Assert-F12Config($Config) {
  $expectedServices = @('postgres','migrate','backend','maintenance','worker',
    'frontend','edge','feed','mailpit')
  $services = $Config.services.PSObject.Properties
  if (@(Compare-Object $expectedServices @($services.Name)).Count -ne 0) {
    throw 'Danh sách service không đúng'
  }
  $expected = @{
    IPRM_GOOGLE_CLIENT_ID = ''; IPRM_GOOGLE_CLIENT_SECRET = ''
    IPRM_SMTP_URL = 'smtp://mailpit:1025'; IPRM_SMTP_FROM = 'iprm-demo@localhost'
    IPRM_SMTP_USER = ''; IPRM_SMTP_PASSWORD = ''; IPRM_SMTP_STARTTLS = 'false'
    IPRM_PUBLIC_BASE_URL = 'https://localhost:19492'; ALLOWED_ORIGINS = 'https://localhost:19492'
    ANTHROPIC_API_KEY = ''; TWELVE_DATA_API_KEY = ''; IPRM_AI_PROVIDER = 'stub'
    IPRM_FEED_MODE = 'simulated'; IPRM_FEED_SPOT_WS = 'ws://127.0.0.1:1'
    IPRM_FEED_FUTURES_WS = 'ws://127.0.0.1:1'
    IPRM_FEED_SPOT_REST = 'http://127.0.0.1:1'; IPRM_FEED_FUTURES_REST = 'http://127.0.0.1:1'
  }
  $required = @{
    postgres = @(); frontend = @(); edge = @()
    migrate = @('ALLOWED_ORIGINS','TWELVE_DATA_API_KEY')
    maintenance = @('ALLOWED_ORIGINS','TWELVE_DATA_API_KEY')
    backend = @('ALLOWED_ORIGINS','TWELVE_DATA_API_KEY','IPRM_GOOGLE_CLIENT_ID',
      'IPRM_GOOGLE_CLIENT_SECRET','IPRM_PUBLIC_BASE_URL','IPRM_SMTP_URL','IPRM_SMTP_FROM',
      'IPRM_AI_PROVIDER','ANTHROPIC_API_KEY')
    worker = @('ALLOWED_ORIGINS','TWELVE_DATA_API_KEY','IPRM_SMTP_URL','IPRM_SMTP_FROM',
      'IPRM_AI_PROVIDER','ANTHROPIC_API_KEY')
    feed = @('IPRM_SMTP_URL','IPRM_SMTP_FROM','IPRM_SMTP_USER','IPRM_SMTP_PASSWORD',
      'IPRM_SMTP_STARTTLS','IPRM_FEED_MODE','IPRM_FEED_SPOT_WS','IPRM_FEED_FUTURES_WS',
      'IPRM_FEED_SPOT_REST','IPRM_FEED_FUTURES_REST')
    mailpit = @()
  }
  foreach ($service in $services) {
    $name = $service.Name
    $environment = $service.Value.environment
    foreach ($key in $required[$name]) {
      if ($null -eq $environment -or $null -eq $environment.PSObject.Properties[$key]) {
        throw "Thiếu cấu hình $name / $key"
      }
    }
    if ($null -ne $environment) {
      foreach ($item in $environment.PSObject.Properties) {
        $key = $item.Name
        if ($expected.ContainsKey($key)) {
          if ([string]$item.Value -cne [string]$expected[$key]) {
            throw "Cấu hình bị chặn tại $name / $key"
          }
        } elseif ($key -match 'SMTP|GOOGLE|OAUTH|ANTHROPIC|TWELVE_DATA|PUBLIC_BASE_URL|ALLOWED_ORIGINS') {
          throw "Khóa nhạy cảm ngoài danh sách tại $name / $key"
        }
      }
    }
    $ports = @()
    if ($null -ne $service.Value.ports) { $ports = @($service.Value.ports) }
    $wanted = @()
    if ($name -eq 'edge') { $wanted = @('80:19491','443:19492') }
    if ($name -eq 'mailpit') { $wanted = @('8025:19493') }
    $actual = @()
    foreach ($port in $ports) {
      if ($port.host_ip -ne '127.0.0.1' -or $port.protocol -ne 'tcp') {
        throw "Cổng công bố không hợp lệ tại $name"
      }
      $actual += "$($port.target):$($port.published)"
    }
    if (@(Compare-Object $wanted $actual).Count -ne 0) {
      throw "Cổng công bố sai tại $name"
    }
  }
}

function Assert-F12Compose([string[]]$DockerTarget, [string[]]$ComposeArgs, [string]$EnvFile) {
  Set-F12Environment
  Assert-F12EnvFile $EnvFile
  try {
    $raw = @(& docker @DockerTarget compose @ComposeArgs config --format json 2>$null)
    if ($LASTEXITCODE -ne 0) { throw 'Compose thất bại' }
    $config = ($raw -join "`n") | ConvertFrom-Json -ErrorAction Stop
  } catch { throw 'Không đọc được cấu hình Compose hợp nhất' }
  Assert-F12Config $config
  Write-Output 'Compose hợp nhất đã qua kiểm tra từng service'
}
~~~

Khối tiếp theo chạy trong cùng phiên. Thay hai giá trị giữ chỗ bằng context thử đã xác minh và ID daemon website. Các kiểm daemon, volume, mạng và cổng phải thành công trước khi clone và build. Tệp `deploy/.env` chỉ được tạo trong checkout mới bằng bộ sinh bí mật, chỉ chứa hai khóa được kiểm. Không dùng `-Force` hoặc tệp env của website.

~~~powershell
$testContext = '<context-daemon-thu-rieng>'
$protectedDaemonId = '<ID-daemon-website>'
if ($testContext -like '<*' -or $protectedDaemonId -like '<*' -or
    [string]::IsNullOrWhiteSpace($testContext) -or
    [string]::IsNullOrWhiteSpace($protectedDaemonId)) { throw 'Chưa xác minh đích' }
Set-F12Environment
$dockerTarget = @('--context', $testContext)
function Get-F12DaemonId {
  $id = (& docker @dockerTarget info --format '{{.ID}}' 2>$null | Out-String).Trim()
  if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($id)) {
    throw 'Không đọc được ID daemon thử'
  }
  return $id
}
$testDaemonId = Get-F12DaemonId
if ($testDaemonId -eq $protectedDaemonId) { throw 'Daemon thử trùng website' }
$containers = @(& docker @dockerTarget ps -aq 2>$null)
if ($LASTEXITCODE -ne 0 -or $containers.Count -gt 0) { throw 'Daemon thử có container hoặc không kiểm được' }
$networks = @(& docker @dockerTarget network ls --filter type=custom -q 2>$null)
if ($LASTEXITCODE -ne 0 -or $networks.Count -gt 0) { throw 'Daemon thử có mạng custom hoặc không kiểm được' }
$volumes = @(& docker @dockerTarget volume ls -q 2>$null)
if ($LASTEXITCODE -ne 0 -or $volumes.Count -gt 0) { throw 'Daemon thử có volume hoặc không kiểm được' }
$images = @(& docker @dockerTarget image ls --format '{{.Repository}}:{{.Tag}}' 2>$null)
if ($LASTEXITCODE -ne 0 -or @($images | Where-Object { $_ -match '^iprm-v3-' }).Count -gt 0) {
  throw 'Daemon thử có tag V3 hoặc không kiểm được'
}
try { $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop) }
catch { throw 'Không kiểm được listener' }
if ($listeners.Count -eq 0) { throw 'Danh sách listener rỗng bất thường' }
foreach ($port in 19491,19492,19493) {
  if (@($listeners | Where-Object { $_.LocalPort -eq $port }).Count -gt 0) {
    throw "Cổng thử $port đã được dùng"
  }
}

git clone --no-checkout https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git iprm-v3-clean
if ($LASTEXITCODE -ne 0) { throw 'Clone thất bại' }
Set-Location iprm-v3-clean
git checkout --detach 33ab6b1ff646f9c26ae8f8a019d709dca033aff3
if ($LASTEXITCODE -ne 0) { throw 'Checkout thất bại' }
$sourceSha = (git rev-parse HEAD | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $sourceSha -ne '33ab6b1ff646f9c26ae8f8a019d709dca033aff3') {
  throw 'SHA checkout không đúng'
}
Set-Location deploy
.\gen-secrets.ps1
$envFile = (Resolve-Path -LiteralPath '.env').Path
$composeArgs = @('-p','iprm-f12-demo','--env-file',$envFile,
  '-f','compose.yaml','-f','compose.mail.yaml','-f','compose.v3.yaml','-f','compose.v3.mail.yaml')

Assert-F12Compose -DockerTarget $dockerTarget -ComposeArgs $composeArgs -EnvFile $envFile
if ((Get-F12DaemonId) -ne $testDaemonId) { throw 'Daemon thử đã thay đổi' }
& docker @dockerTarget compose @composeArgs build
if ($LASTEXITCODE -ne 0) { throw 'Build thất bại' }

Assert-F12Compose -DockerTarget $dockerTarget -ComposeArgs $composeArgs -EnvFile $envFile
if ((Get-F12DaemonId) -ne $testDaemonId) { throw 'Daemon thử đã thay đổi' }
& docker @dockerTarget compose @composeArgs up -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Khởi động thất bại' }
~~~

Chỉ truy cập `https://localhost:19492` và Mailpit `http://127.0.0.1:19493` trên máy thử đã xác minh. Chứng chỉ tự ký có thể chưa được tin cậy. Kiểm DB đích và quyền trước mọi thao tác seed. Feed mô phỏng phải có nhãn rõ. Không in đầu ra `compose config` vì có mật khẩu DB và khóa phiên. Sau thử chỉ dừng đúng project đã xác minh, giữ tài nguyên ngoài project. Nếu cần dọn volume thử, xác minh quyền sở hữu và dữ liệu trước khi xóa.

Nếu container healthy nhưng hiện V2, kiểm overlay V3 và build args `VITE_UI=v3`, `VITE_UI_V2` rỗng, rồi đối chiếu entry JS và DOM. Xem [demo](docs/v3/kich-ban-demo.md), [ERD](docs/v3/erd-v3.md), [khôi phục](docs/v3/van-hanh-va-khoi-phuc.md) và [staging](docs/v3/trien-khai.md).

---

# Intelligent Portfolio & Risk Management (IPRM) · bản 2.0

Đồ án quản lý danh mục đầu tư và phân tích rủi ro. Phiên bản API: **2.0.0** (`backend/app/core/version.py`).

Bản 2.0 gồm backend FastAPI + PostgreSQL 17, frontend React/TypeScript build tĩnh, đóng gói bằng Docker Compose sau một cổng Nginx HTTPS. Nội dung README này mô tả bản 2.0. Lệnh v1 chỉ còn giữ để kiểm luồng v1 (mục 6.2).

Tính năng backend (theo `backend/app/api/v1/`): tài khoản và phiên đăng nhập; danh mục, giao dịch, nắm giữ; định giá, hiệu suất, phân bổ, rủi ro; đa tiền tệ USD/VND; lịch sàn và mã tài sản; nhập sao kê CSV; cảnh báo giá (trong ứng dụng và email); lệnh giấy và nhóm lớp; danh mục theo dõi; so sánh với chỉ số; báo cáo định kỳ PDF/XLSX; tóm tắt tin và trợ lý AI (mặc định `stub`).

Giao diện v2 là mặc định. Đặt `VITE_UI_V2=false` rồi build lại nếu cần giao diện v1 (mục 3). README này không mô tả giao diện.

**Dữ liệu trong bản demo là dữ liệu mô phỏng.** Giá, chỉ số, tỷ giá và tin trong bộ seed không phải dữ liệu thị trường thật (mục 2.4).

## 1. Thành phần

`deploy/compose.yaml` có 7 dịch vụ:

| Dịch vụ | Vai trò | Cổng ra máy host |
|---|---|---|
| `edge` | Nginx 1.27, HTTPS tự ký tạo khi khởi động. Trả 404 cho `/docs`, `/redoc`, `/openapi.json`. Giới hạn đăng nhập theo IP. | **127.0.0.1:8080** (chuyển hướng sang HTTPS) và **127.0.0.1:8443** (HTTPS) |
| `frontend` | Nginx không root, phục vụ file tĩnh (Vite build) | Không |
| `backend` | FastAPI/uvicorn, số tiến trình theo `WEB_CONCURRENCY` (mặc định 2). Đọc volume báo cáo (chỉ đọc). | Không |
| `migrate` | `alembic upgrade head`, chạy một lần rồi thoát 0 | Không |
| `maintenance` | Mỗi giờ: dọn phiên hết hạn và bộ đếm đăng nhập sai | Không |
| `worker` | Dựng báo cáo mỗi 10 giây; tóm tắt tin, khớp lệnh giấy, đánh giá cảnh báo mỗi 300 giây (mục 4). Ghi volume báo cáo. | Không |
| `postgres` | PostgreSQL 17, volume `iprm-demo_iprm_demo_pgdata` | Không |

Tệp chồng tùy chọn `deploy/compose.mail.yaml` thêm dịch vụ `mailpit` (mục 6.3). Chỉ `edge` (và `mailpit` khi bật tệp chồng) mở cổng ra máy host, và chỉ trên `127.0.0.1`.

## 2. Dựng sạch từ đầu

### 2.0. Chuẩn bị

- Docker Engine và Docker Compose v2. Trên Windows, bản đã dùng trong repo chạy Docker trong **WSL Ubuntu**; các lệnh `wsl -d Ubuntu -e sh -c "..."` dưới đây gọi Docker trong WSL. Trên Linux, chạy trực tiếp trong thư mục `deploy/`.
- Mã nguồn đặt ở đường dẫn **không chứa ký tự `&`**. Đường dẫn có `&` làm lệnh trong script lỗi, nên chọn thư mục khác. Trong WSL, đường dẫn là `/mnt/c/<thư-mục-dự-án>`.
- Lần build đầu cần Internet để tải base image và gói phụ thuộc.
- Linux: `openssl` cho `gen-secrets.sh`. Windows: `gen-secrets.ps1` không cần openssl.
- Python 3 chỉ cần cho bộ kiểm `deploy/qa/security-v2.py` (mục 6.4).

Kiểm Docker: `docker compose version` (trong WSL hoặc trên Linux).

### 2.1. Tạo bí mật trong `deploy/.env`

Windows PowerShell:

```powershell
cd <thư-mục-dự-án>\deploy
.\gen-secrets.ps1
```

Linux:

```sh
cd <thư-mục-dự-án>/deploy
sh gen-secrets.sh
```

Lệnh tạo `SECRET_KEY` và `POSTGRES_PASSWORD` ngẫu nhiên, không in giá trị. Lệnh không ghi đè `.env` có sẵn. Dùng `-Force` (PowerShell) hoặc `--force` (Linux) chỉ khi muốn tạo lại: lệnh này đổi mật khẩu PostgreSQL, nên không dùng khi volume còn dữ liệu (mục 6.6). `.env` đã nằm trong `.gitignore`.

### 2.2. Build và chạy

Windows PowerShell:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml build && docker compose -f compose.yaml up -d --wait"
```

Linux:

```sh
cd <thư-mục-dự-án>/deploy
docker compose -f compose.yaml build
docker compose -f compose.yaml up -d --wait
```

`--wait` trả về khi các dịch vụ có healthcheck đã `healthy` và `migrate` đã thoát 0.

### 2.3. Chờ healthy và kiểm trạng thái

Windows PowerShell (chạy trong `deploy`):

```powershell
.\wait-healthy.ps1
```

Tham số: `-ProjectName` (mặc định `iprm-demo`) và `-TimeoutSeconds` (mặc định 300). Script in số giây đã chờ, thoát khác 0 khi quá hạn.

Linux:

```sh
sh wait-healthy.sh
```

Tham số: tên project (mặc định `iprm-demo`). Biến `WAIT_HEALTHY_TIMEOUT_SECONDS` đặt thời gian chờ, mặc định 300.

Kỳ vọng: sáu dịch vụ chạy lâu dài (`postgres`, `backend`, `maintenance`, `worker`, `frontend`, `edge`) ở trạng thái `healthy`, và `migrate` ở trạng thái `exited 0`.

Xem trạng thái chi tiết (Windows PowerShell, qua WSL):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
```

Linux: `docker compose -f compose.yaml ps -a` trong `deploy/`.

Mở `https://localhost:8443` và chấp nhận chứng chỉ tự ký (mục 2.6 nếu cần tin cậy chứng chỉ).

### 2.4. Nạp dữ liệu demo và tạo quản trị viên

Windows PowerShell (trong `deploy`):

```powershell
.\demo-seed.ps1 -Email admin@example.com
```

Linux (trong `deploy`):

```sh
sh demo-seed.sh admin@example.com
```

Nếu chưa đặt `ADMIN_PASSWORD`, script hỏi mật khẩu quản trị và không hiển thị. Không nên đặt mật khẩu trong dòng lệnh vì nó vào lịch sử shell.

Script chạy 5 bước, mỗi bước là một lệnh `python -m app.cli` trong image backend:

1. `seed-assets`: nạp danh mục tài sản từ `asset_catalog.json`.
2. `import-prices --simulated`: nạp giá mẫu từ `price_history_demo.csv`.
3. `seed-markets`: nạp lịch, biểu phí và dữ liệu thị trường demo.
4. `create-admin`: tạo tài khoản quản trị viên.
5. `seed-demo-v2`: nạp bộ dữ liệu v2 (mục bên dưới).

Chạy lại không lỗi và không nhân đôi dữ liệu. Nếu chạy lại với **cùng email**, tài khoản quản trị được giữ nguyên và **mật khẩu cũ không đổi**: `create-admin` chỉ tạo tài khoản khi email chưa tồn tại.

**Dữ liệu seed hiện hành (mô phỏng):**

- Danh mục tài sản: `AAPL`, `MSFT`, `SPY`, `GLD`. Giá mẫu: 20 dòng, 5 ngày cho mỗi mã (13–19/10/2026), nạp với `--simulated`.
- `seed-markets`: lịch sàn XNAS mô phỏng từ 2026-01-02 đến 2027-12-31, lịch và biểu phí VN, 20 mã VN với giá mô phỏng, mẫu nhập, và chỉ số mô phỏng VNINDEX, VN30, SPX.
- Tỷ giá USD/VND 25400 mỗi ngày từ 2026-10-12 đến 2026-10-23.
- Mã `ABC` trên sàn XSTC (lô 100).
- Ba danh mục của người dùng có email truyền vào `--email`:
  - "Danh mục VN mẫu 2026": VND, nạp 500 000 000, mua 1 000 `MSA`.
  - "Danh mục đa tiền mẫu 2026": VND, nạp 300 000 000, đổi 25 400 000 VND lấy 1 000 USD, mua 5 `AAPL` giá 100 USD.
  - "Danh mục so sánh chỉ số mẫu 2026": nạp 100 000 000 VND từ 2026-09-21, mua 1 000 `MSA`.
- Nhóm lớp "Nhóm lớp V2B5 2026" với tiền khởi điểm 100 000 000 VND và danh mục giấy của chủ nhóm. Cửa sổ ngày tính từ ngày chạy: 30 ngày trước đến 90 ngày sau.
- Hai quy tắc cảnh báo cho `MSA` với ngưỡng 5, kênh `in_app` và kênh `email`, thời gian chờ 24 giờ.
- Tin mô phỏng từ `news_demo_v2.json`, đánh dấu `is_simulated`.

Khi đã bật tệp chồng Mailpit (mục 6.3), đặt `IPRM_COMPOSE_EXTRA=compose.mail.yaml` trước khi chạy `demo-seed` (Linux: `IPRM_COMPOSE_EXTRA=compose.mail.yaml sh demo-seed.sh ...`; PowerShell: `$env:IPRM_COMPOSE_EXTRA = "compose.mail.yaml"` trước khi chạy script).

### 2.5. Chạy luồng kiểm

Xem mục 6.2 (demo-flow v1 và v2).

### 2.6. Tin cậy chứng chỉ tự ký (Windows PowerShell 5.1)

Chứng chỉ của `edge` là tự ký, có hiệu lực 90 ngày, SAN gồm `localhost` và `127.0.0.1`. `demo-flow.ps1` không tắt kiểm chứng chỉ, nên cần tin cậy chứng chỉ trước khi chạy script này. Chỉ làm trên máy phát triển.

1. Xuất chứng chỉ ra thư mục **ngoài repo** (không lưu trong repo):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml cp edge:/etc/nginx/tls/cert.pem /mnt/c/<thư-mục-ngoài-repo>/iprm-edge-cert.pem"
```

2. Thêm vào kho tin cậy của người dùng hiện tại:

```powershell
certutil -user -addstore Root C:\<thư-mục-ngoài-repo>\iprm-edge-cert.pem
```

Gỡ khi không cần nữa bằng `certmgr.msc` (Trusted Root Certification Authorities). Chứng chỉ đổi khi volume `edge_tls` bị xóa (`down -v`) hoặc khi hết hạn, khi đó phải làm lại.

Linux: thêm chứng chỉ vào kho CA của hệ điều hành, hoặc chỉ truyền đường dẫn qua `SSL_CERT_FILE` cho công cụ dòng lệnh.

## 3. Biến môi trường

Đặt trong `deploy/.env` (mẫu: `deploy/.env.example`). Không ghi khóa thật vào repo; `.env` đã nằm trong `.gitignore`.

**Bắt buộc và bảo mật**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SECRET_KEY` | sinh bởi `gen-secrets` | Ký phiên và CSRF. Ít nhất 32 ký tự; container từ chối giá trị mẫu. |
| `POSTGRES_PASSWORD` | sinh bởi `gen-secrets` | Mật khẩu PostgreSQL, chỉ dùng trong mạng compose. |
| `TWELVE_DATA_API_KEY` | trống | Khóa giá thật. Trống thì `POST /admin/price-sync` trả 503 `price_provider_not_configured`. |

**Cổng, mạng, HTTPS**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `EDGE_HTTP_PORT`, `EDGE_HTTPS_PORT` | `8080`, `8443` | Cổng trên máy host, luôn gắn `127.0.0.1`. |
| `ALLOWED_ORIGINS` | `https://localhost:<EDGE_HTTPS_PORT>` | Origin trình duyệt được chấp nhận. Đặt riêng khi dùng tên miền. |
| `EDGE_HSTS_MAX_AGE` | `0` (tắt) | Bật khi có tên miền và chứng chỉ tin cậy, ví dụ `31536000`. Sau khi đổi, chạy `docker compose -f compose.yaml up -d edge` (không dùng `restart`). |
| `IPRM_API_SUBNET`, `FORWARDED_ALLOW_IPS` | `10.88.0.0/24` | Dải mạng `iprm_api` (chỉ edge và backend). Backend chỉ tin `X-Forwarded-For` từ dải này. |

**Ứng dụng**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `WEB_CONCURRENCY` | `2` | Số tiến trình uvicorn trong backend. |
| `LOGIN_HASH_CONCURRENCY` | `1` | Số lần băm mật khẩu đồng thời trong một tiến trình. Đỉnh bộ nhớ xấp xỉ `WEB_CONCURRENCY` × giá trị này × 64 MiB. Chỉ tăng khi đã đo lại và nâng trần bộ nhớ (mục 6.5). |
| `VITE_UI_V2` | `true` | Build-arg của frontend. Đặt `false` rồi build lại để dùng giao diện v1. |

**Email (SMTP)**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `IPRM_SMTP_URL` | trống (không gửi email) | Ví dụ `smtp://host:1025`. Chỉ backend và worker đọc. Thông báo trong ứng dụng vẫn được ghi. |
| `IPRM_SMTP_FROM` | `iprm-demo@localhost` | Địa chỉ gửi. |

SMTP **không hỗ trợ xác thực**. Không đưa tên người dùng hoặc mật khẩu vào URL. Khi bật `compose.mail.yaml`, `IPRM_SMTP_URL` mặc định là `smtp://mailpit:1025`; đặt biến này trong `.env` để ghi đè.

**Trợ lý AI và báo cáo**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `IPRM_AI_PROVIDER` | `stub` | `stub` không gọi mạng và không cần khóa. `anthropic` gọi Anthropic. |
| `IPRM_AI_MODEL` | `claude-opus-5-5` | Model khi provider là `anthropic`. |
| `IPRM_AI_DAILY_LIMIT` | `20` | Số lượt mỗi người mỗi ngày. Vượt thì `429 ai_quota_exceeded`. |
| `ANTHROPIC_API_KEY` | trống | Khóa chỉ đọc phía server. Không commit, không ghi vào log. |

Mặc định là `stub`, nên CI và phát triển không gọi nhà cung cấp thật. Bật `anthropic` cần khóa riêng do chủ dự án cấp, đặt trong `deploy/.env`, và chi phí phải được duyệt. Theo `backend/README.md` mục 6, lượt Anthropic thật chỉ xét sau khi G1-GAP-01 đạt QA chéo và chủ dự án cấp khóa.

`IPRM_REPORT_DIR` mặc định `/data/reports` trong container. Không cần đổi.

**Mailpit và script**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MAILPIT_UI_PORT` | `8025` | Cổng giao diện web Mailpit, gắn `127.0.0.1`. Chỉ dùng khi bật `compose.mail.yaml`. |
| `COMPOSE_PROJECT_NAME` | `iprm-demo` | Tên project mặc định của các script. |
| `IPRM_COMPOSE_EXTRA` | trống | Tệp compose chồng thêm cho `demo-seed` (ví dụ `compose.mail.yaml`). |
| `WAIT_HEALTHY_TIMEOUT_SECONDS` | `300` | Thời gian chờ của `wait-healthy.sh`. |
| `ADMIN_PASSWORD`, `QA_PASSWORD` | không có | Mật khẩu dùng cho script. Chỉ đặt trong phiên shell hiện tại, không ghi vào tệp. |

## 4. Worker và tác vụ nền

Service `worker` chạy vòng lặp trong `compose.yaml`. `build-reports` chạy mỗi `WORKER_REPORT_INTERVAL` giây (mặc định 10); ba job còn lại chạy theo nhóm, không quá một lần mỗi 300 giây. Thứ tự:

1. `build-reports`: lấy báo cáo ở trạng thái `queued`, tạo tệp PDF/XLSX trong volume báo cáo, ghi `file_sha256` và `file_size`. Chạy lại không tạo trùng.
2. `summarize-news`: tóm tắt tin theo lô. Mặc định dùng nhà cung cấp `stub`.
3. `match-paper-orders`: khớp lệnh giấy đang chờ đến ngày chốt. Chạy lại không ghi trùng.
4. `evaluate-alerts`: đánh giá cảnh báo. Không gửi trùng thư. Gửi email khi `IPRM_SMTP_URL` có giá trị.

Mỗi lượt của job ghi một dòng trong `job_runs`. Job lỗi ghi trạng thái `failed` và vòng lặp tiếp tục. Trước khi `seed-markets` chạy, hai job nghiệp vụ (`match-paper-orders`, `evaluate-alerts`) ghi `failed` ở mỗi vòng.

Chạy tay một job (Linux hoặc trong WSL):

```sh
docker compose -f compose.yaml run --rm --no-deps -T worker python -m app.worker --once --job build-reports
```

Thay `build-reports` bằng `summarize-news`, `match-paper-orders` hoặc `evaluate-alerts`. Mã thoát: 0 khi thành công, 1 khi job ghi `failed`, 2 khi sai cấu hình hoặc tham số, 3 khi lỗi khác.

Xem log: `docker compose -f compose.yaml logs --tail 100 worker`.

## 5. Báo cáo định kỳ và volume báo cáo

- Tạo báo cáo: `POST /api/v1/portfolios/{id}/reports` trả `202` và xếp hàng. Worker là bên ghi tệp.
- Tải báo cáo: `GET /api/v1/portfolios/{id}/reports/{job_id}/download` khi `status=done`. Trước đó trả `404 report_not_ready`. Nếu tệp bị sửa, trả `409 integrity_error` (kiểm theo `file_sha256`).
- Volume: `iprm-demo_iprm_reports` (tên đặt theo project `iprm-demo`, gồm tên project và `_iprm_reports`). Volume gắn ở `/data/reports`: `worker` ghi, `backend` chỉ đọc.
- Nginx không phục vụ thư mục này. Tải về đi qua API có kiểm quyền sở hữu.
- Xem nội dung volume (Linux, hoặc trong WSL):

```sh
docker compose -f compose.yaml run --rm --no-deps -T backend ls -l /data/reports
```

- Xuất XLSX chống formula injection: ô bắt đầu bằng `=`, `+`, `-` hoặc `@` được lưu là văn bản.

## 6. Vận hành

### 6.1. Lệnh thường dùng

Trong `deploy/` (Linux) hoặc qua `wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && ..."` (Windows):

```sh
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail 100 edge
docker compose -f compose.yaml down
docker compose -f compose.yaml down -v
```

`down` giữ volume dữ liệu, báo cáo và chứng chỉ. `down -v` xóa cả ba.

### 6.2. Luồng demo

**Demo v1 (67 bước).** Chạy `deploy\demo-flow.ps1` trong `deploy` bằng Windows PowerShell 5.1 hoặc pwsh. Script đăng ký một người dùng mới, đăng nhập một lần, tạo danh mục, gửi giao dịch có `Idempotency-Key`, đọc holdings, valuation, performance, allocation và risk, rồi gửi lại giao dịch để kiểm replay. Mỗi bước in `PASS` hoặc `FAIL` và script thoát khác 0 nếu có bước `FAIL`. Số kỳ vọng nằm trong đầu tệp và trong `docs/tv2/thu-api-t11.md`.

Dùng `-BaseUrl` khi đổi cổng: `.\demo-flow.ps1 -BaseUrl https://localhost:9443`. Cần tin cậy chứng chỉ trước (mục 2.6).

**Demo v2 (E1–E9).** Chạy `.\demo-flow-v2.ps1 -BaseUrl https://localhost:8443` trong `deploy`. CI (job Demo v2, Linux, pwsh) chạy tệp này trên stack sạch hai vòng, gồm một lượt `-FailOnPurpose` phải thoát khác 0. Windows PowerShell 5.1 mới được kiểm cú pháp, chưa chạy trọn luồng. Tài khoản thử dùng mật khẩu công khai trong tệp, nên chỉ chạy trên stack thử.

### 6.3. Mailpit: hộp thư thử

Mailpit nhận thư SMTP cục bộ và hiển thị trên giao diện web. Không gửi thư ra internet. Cổng SMTP 1025 chỉ trong mạng compose, không mở ra máy host. Giao diện web chỉ gắn `127.0.0.1`.

Windows PowerShell:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -p iprm-demo -f compose.yaml -f compose.mail.yaml up -d --wait"
```

Linux:

```sh
docker compose -p iprm-demo -f compose.yaml -f compose.mail.yaml up -d --wait
```

Mở `http://127.0.0.1:8025`. Khi đã bật tệp chồng, mọi lệnh `docker compose` của project phải truyền thêm `-f compose.mail.yaml`. Image là `axllent/mailpit:v1.34.1`.

### 6.4. Kiểm bảo mật

Windows PowerShell (trong `deploy`):

```powershell
$env:ADMIN_PASSWORD = "<mật khẩu quản trị đã dùng khi seed>"
$env:QA_PASSWORD = "<mật khẩu cho tài khoản thử phần v2>"
.\kiem-tra-bao-mat.ps1 -CaPem "C:\<thư-mục-ngoài-repo>\iprm-edge-cert.pem"
```

Script chạy 7 ca v1, mỗi ca có kiểm âm, rồi chạy `qa/security-v2.py` (20 ca, cần Python 3). Thiếu `-CaPem` (hoặc `SSL_CERT_FILE`) thì phần v2 báo `FAIL`. Thoát khác 0 nếu có ca `FAIL`.

Chạy trực tiếp bộ v2 (trong `deploy`):

```sh
SSL_CERT_FILE=<đường-dẫn-cert.pem> QA_PASSWORD=... python qa/security-v2.py --base-url https://localhost:8443
python qa/security-v2.py --help
```

Tham số: `--base-url`, `--project`, `--compose-file` (lặp được), `--backend-container`, `--docker-exe`, `--out`.

### 6.5. Worker, số tiến trình và băm mật khẩu

- `WEB_CONCURRENCY` (mặc định 2): hai worker dùng chung khóa tư vấn PostgreSQL của lượt đồng bộ giá, nên hai yêu cầu đồng thời chỉ cho một `202` và một `409 sync_already_running`.
- `LOGIN_HASH_CONCURRENCY` (mặc định 1): giới hạn băm Argon2id đồng thời. Giữ 1 với trần bộ nhớ backend 1024M. Muốn tăng thì đo lại đỉnh bộ nhớ và nâng trần theo `docs/tv2/trien-khai.md` mục 8.14.
- `POST /api/v1/auth/register` băm mật khẩu nhưng chưa đi qua giới hạn `LOGIN_HASH_CONCURRENCY`. Giữ tải đăng ký trong giới hạn.

### 6.6. Nơi lưu `deploy/.env`, quyền truy cập, xoay khóa

- Vị trí: `deploy/.env`, đã `.gitignore`, mỗi worktree một tệp. Không nằm trong image (`backend/.dockerignore`) và không nằm trong bản sao lưu.
- Trên Windows, kiểm ACL bằng `icacls deploy\.env`. Chỉ giữ tài khoản đang chạy và nhóm quản trị cần thiết; bỏ `Users` hoặc `Everyone` nếu có. Trên WSL, `chmod 600` không thay ACL của NTFS (`/mnt/c/...`). Kiểm cả hai phía: `icacls` trên Windows và `stat -c '%a %U:%G' deploy/.env` trong WSL.
- Xoay `SECRET_KEY`: sửa `deploy/.env`, rồi `docker compose -f compose.yaml up -d backend maintenance worker edge`. Mọi phiên đang đăng nhập bị vô hiệu. **Không** chạy `gen-secrets --force` khi volume còn dữ liệu, vì lệnh này đổi cả `POSTGRES_PASSWORD`.
- Xoay mật khẩu PostgreSQL: `docker compose exec postgres psql -U iprm -d iprm`, rồi `\password iprm`; cập nhật `POSTGRES_PASSWORD` trong `.env` và chạy `docker compose up -d`. Không dùng `\password` trên máy có người khác đang dùng lịch sử lệnh.

### 6.7. Hai project chạy song song

Mỗi project có thư mục `deploy/` và `.env` riêng. Project thứ hai đặt cổng và dải mạng khác:

```dotenv
EDGE_HTTP_PORT=8081
EDGE_HTTPS_PORT=8444
IPRM_API_SUBNET=10.91.0.0/24
ALLOWED_ORIGINS=https://localhost:8444
```

Thêm `-p iprm-demo-b` vào mọi lệnh `docker compose`. Script Windows nhận `-ProjectName iprm-demo-b`. Script Linux: `sh backup.sh -p iprm-demo-b`, `sh demo-seed.sh -p iprm-demo-b <email>`, `sh wait-healthy.sh iprm-demo-b`. Hai commit khác nhau không chạy cạnh nhau được, vì tên image `iprm-demo-*:local` cố định: build của project này ghi đè image của project kia.

### 6.8. Sao lưu và khôi phục

Sao lưu (Windows PowerShell, trong `deploy`):

```powershell
.\backup.ps1
# Project khác: .\backup.ps1 -ProjectName iprm-demo-b
```

Linux: `sh backup.sh` hoặc `sh backup.sh -p iprm-demo-b`.

`backup.ps1` chỉ là lớp bọc: trên Windows nó gọi `backup.sh` trong WSL (Ubuntu); trên pwsh chạy Linux (CI) nó gọi `backup.sh` trực tiếp. Mọi logic sao lưu nằm trong `backup.sh`, đã chạy thật trong CI (job Demo v2, vòng 2). Lớp bọc `backup.ps1` chạy thật trên pwsh Linux trong CI (bước "sao lưu bằng backup.ps1"); lớp WSL của nó trên Windows chỉ được kiểm cú pháp trên Windows PowerShell 5.1, chưa chạy thật.

Script ghi hai tệp vào `deploy/backups/` (thư mục này đã `.gitignore`):

- `iprm_<UTC>.dump`: `pg_dump -Fc` của PostgreSQL. Chứa dữ liệu người dùng, không commit.
- `reports_<UTC>.tar`: nội dung volume báo cáo, tar từ service `backend`.

Nếu bước báo cáo lỗi, script thoát 1 và giữ nguyên dump đã ghi.

Khôi phục (các lệnh chạy trong WSL hoặc trên Linux, trong `deploy/`):

```sh
docker compose -f compose.yaml stop backend maintenance worker
docker compose -f compose.yaml exec -T postgres pg_restore -U iprm -d iprm --clean --if-exists < backups/iprm_<UTC>.dump
docker compose -f compose.yaml run --rm --no-deps -T worker sh -c 'find /data/reports -mindepth 1 -delete && tar -C /data/reports -xf -' < backups/reports_<UTC>.tar
docker compose -f compose.yaml start backend maintenance worker
```

Lưu ý:

- Bước khôi phục báo cáo xóa mọi báo cáo hiện có trước khi giải nén. Nên dùng cặp tệp có cùng mốc thời gian UTC.
- Chuỗi sao lưu, xóa, khôi phục và so SHA-256 chạy tự động trên stack sạch của CI (job Demo v2, Linux), qua `backup.sh`. Lớp bọc `backup.ps1` trên Windows (WSL) chưa chạy thật; chạy thử trên project riêng trước khi cần khôi phục thật.
- Backend chỉ đọc volume báo cáo, nên bước giải nén dùng `worker` (có quyền ghi).

Khôi phục với project khác: thêm `-p <tên-project>` vào mọi lệnh và đổi tên tệp cho đúng.

### 6.9. HSTS và chứng chỉ

Mặc định không gửi `Strict-Transport-Security`. Khi có tên miền và chứng chỉ tin cậy, đặt `EDGE_HSTS_MAX_AGE=31536000` và chạy `docker compose -f compose.yaml up -d edge`. Kiểm bằng `curl -kI https://localhost:8443/api/v1/health`.

## 7. Kiểm thử (mã nguồn)

Backend (cần PostgreSQL 17 và `DATABASE_URL_TEST` trỏ tới database riêng):

```powershell
cd backend
uv sync --locked --group dev
$env:DATABASE_URL_TEST = "postgresql+psycopg://iprm:<mật-khẩu>@127.0.0.1:<cổng>/<db-riêng>"
uv run --locked pytest
```

Ca cần PostgreSQL đánh dấu `postgres` và được bỏ qua khi thiếu `DATABASE_URL_TEST`.

Frontend:

```sh
npm --prefix frontend ci
npm --prefix frontend run build
npm --prefix frontend test
```

Playwright: xem mục **Chạy Playwright** trong [hướng dẫn sử dụng](docs/tv1/huong-dan-su-dung.md). Bộ kiểm cần project Compose và volume thử nghiệm riêng đã seed dữ liệu mẫu.

Kiểm build sạch: `docker compose -p iprm-g5-buildcheck -f compose.yaml build --no-cache` trong `deploy/`. Ghi lại SHA nguồn, SHA-256 của ZIP, phiên bản Docker và Compose, thời lượng và mã thoát.

## 8. Khi gặp lỗi

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| **Một dịch vụ chết** (ví dụ `frontend`, `edge`, `worker`) | `ps` thấy `restarting` hoặc `unhealthy`; `https://localhost:8443` trả 502 hoặc không kết nối | `docker compose -f compose.yaml logs --tail 100 <dịch vụ>`; sửa nguyên nhân rồi `docker compose -f compose.yaml up -d <dịch vụ>`. `edge` phụ thuộc `backend` và `frontend`, nên sửa dịch vụ gốc trước. |
| **PostgreSQL chết** | `backend` và `maintenance` chuyển `unhealthy` sau khoảng 30 giây; `docker compose exec backend python -m app.maintenance db-check` trả mã 3 | `docker compose -f compose.yaml start postgres`. Nếu volume hỏng, khôi phục theo mục 6.8. `GET /api/v1/health` vẫn trả 200 khi DB chết (hợp đồng D20). Đọc trạng thái `healthy` của `backend`, không dùng `/api/v1/health`. |
| **Nguồn giá lỗi** | `POST /api/v1/admin/price-sync` trả 503 `price_provider_not_configured` khi thiếu `TWELVE_DATA_API_KEY`; lượt đồng bộ có `status = failed` hoặc `partial` | Đặt khóa trong `deploy/.env` rồi `docker compose -f compose.yaml up -d backend`. Xem lịch sử: `GET /api/v1/admin/price-sync-runs`. |
| **Job worker lỗi** | Dòng `failed` trong `job_runs`; `logs worker` có lỗi | Xem log, sửa nguyên nhân, chạy tay job bằng lệnh ở mục 4. |
| **Trình duyệt hoặc script báo lỗi chứng chỉ** | `demo-flow.ps1` hoặc công cụ dòng lệnh báo lỗi TLS | Tin cậy chứng chỉ (mục 2.6) hoặc truyền `SSL_CERT_FILE`. |

## 9. Hạn chế đã biết

- **SMTP không hỗ trợ xác thực.** Không đưa thông tin đăng nhập vào URL.
- **Dữ liệu mô phỏng.** Giá, chỉ số, tỷ giá, lịch, biểu phí và tin trong bộ seed là dữ liệu mô phỏng, không phải số liệu thị trường thật.
- **Lệnh giấy** chỉ kiểm bước giá, biên độ ±7% và lô 100 cho XSTC phiên thường; chưa có HNX, UPCoM, lô lẻ và ngoại lệ.
- **Trợ lý AI** chạy `stub`. Lớp chặn khuyến nghị còn lọt, chưa dùng model thật.
- **Gói phát hành** tạo theo `docs/tv2/goi-nop.md`.
- **Demo v2** (`deploy/demo-flow-v2.ps1`) đã chạy trên CI (Linux); chưa chạy trọn trên Windows PowerShell 5.1. Chỉ chạy trên stack thử.
- **`backup.ps1`** là lớp bọc WSL của `backup.sh`. `backup.sh` đã chạy trong CI; lớp bọc chạy thật trên pwsh Linux trong CI, còn trên Windows PowerShell 5.1 chỉ kiểm cú pháp, chưa chạy thật qua WSL.
- `/api/v1/health` không kiểm DB (D20). Dưới tải đăng nhập sai, endpoint này có thể chậm, xem `docs/tv2/trien-khai.md` mục 8.15.
- Đăng ký (`POST /api/v1/auth/register`) chưa đi qua `LOGIN_HASH_CONCURRENCY`.
- Giới hạn đăng nhập của Nginx trả `retry_after_seconds: 12` cố định và tính theo IP. Dưới Docker Desktop hoặc WSL, IP mà Nginx thấy là cổng bridge, không phải IP máy thật.
- Chứng chỉ `edge` là tự ký. Trình duyệt và công cụ cần được cấu hình tin cậy (mục 2.6).

## 10. Tài liệu

- [Hướng dẫn sử dụng bản demo (T13/T16)](docs/tv1/huong-dan-su-dung.md)
- [Triển khai chi tiết, giới hạn đã biết và số đo](docs/tv2/trien-khai.md)
- [Kiến trúc v2](docs/tv2/architecture-v2.md) và [ERD v2](docs/tv2/erd-v2.md)
- [Gói bản nộp](docs/tv2/goi-nop.md)
- [Hướng dẫn chạy dev](docs/tv2/huong-dan-chay-dev.md)
- [Backend](backend/README.md)
- [Hợp đồng API](docs/hop-dong/openapi.yaml), [thử API T08](docs/tv2/thu-api-t08.md), [thử API T11](docs/tv2/thu-api-t11.md)
- [Cách làm việc trên GitHub](Ke_hoach_phan_cong/08_Workflow_GitHub.md)

## Bản mở rộng v3: màn hình Thị trường (nhánh `v3/thi-truong`)

Mỗi mã có biểu đồ nến, chỉ báo kỹ thuật (14 chỉ báo, ba đồng hồ), mùa vụ, tin tức và lịch kinh tế. Màn hình nối với danh mục qua ba chỗ:

- dấu mua bán và đường giá vốn trên biểu đồ, lấy từ sổ giao dịch của danh mục;
- "Thử trước khi mua": gửi một lệnh giả định và so danh mục trước và sau. Không ghi gì vào sổ;
- cảnh báo theo chỉ báo: giá trên hoặc dưới đường trung bình 20, 50 hoặc 200 phiên; RSI 14 vượt hoặc xuống dưới mức 0–100.

Giá, chỉ số, tin và lịch kinh tế trong bản demo là **dữ liệu mô phỏng**. Màn hình hiện nhãn "Dữ liệu mô phỏng" ở chỗ có dữ liệu như vậy.

### Nạp lịch sử giá và lịch kinh tế

Chạy sau khi đã dựng stack và seed demo (mục 2.4). Trong `deploy/`, dùng đúng bộ tệp compose của stack đang chạy:

```text
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-economic-events
```

- `seed-market-history` lấp lịch sử giá ngày từ 03/01/2022 đến phiên có giá mới nhất. Chạy lại không đổi gì.
- `seed-economic-events` thay bộ sự kiện kinh tế mô phỏng. Giờ công bố tính từ lúc chạy, nên chạy sát giờ xem. Chạy lại không nhân đôi, và sự kiện thật không bị xóa.

Đánh giá cảnh báo chỉ có kết quả khi `--as-of` trùng một phiên có giá của mã đó. Ví dụ: `python -m app.cli evaluate-alerts --as-of <ngày có giá của mã>`. Cách chọn ngày và ngưỡng xem trong [kịch bản demo](docs/v3/kich-ban-demo.md).

### Giới hạn

- Không có giá thời gian thực và không có nến trong ngày. Nến mới nhất là phiên đã chốt trong bộ dữ liệu.
- Độ biến động ở "Thử trước khi mua" chưa tính biến động tỷ giá.
- Số thực tế của lịch kinh tế chỉ hiện sau giờ công bố.
- Trợ lý AI vẫn ở chế độ `stub`.
