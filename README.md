# IPRM V3 · dựng sạch và trạng thái nghiệm thu

Ứng viên sản phẩm F12 hiện hành: `16e84af509d506f093730775b3f519d166fee617` (tách biệt với SHA hồ sơ cuối; đã gồm sửa SMTP `364fd67`, nút Google tab Đăng ký `09e2629`, và sửa lệch đồng hồ Google ID token `16e84af`). Đã kiểm runtime, Mailtrap STARTTLS 3/3, ngrok Let's Encrypt TLS, backup/restore/rollback, ERD `0021` và Google OAuth thật trên stack cô lập `iprm-f12-ngrok-oauth`; **CI cho `16e84af` và SHA hồ sơ cuối chờ push** (CI `09e2629` run `50616691490` đạt 10/10). Website `9443` giữ nguyên bản `50a5212` theo chốt của Chủ dự án. Hồ sơ chờ QA độc lập kiểm cuối và chữ ký Chủ dự án. Phần README 2.0 bên dưới giữ hướng dẫn V2.

## Dựng V3 trên máy thử sạch

Dùng máy hoặc VM thử đã xác minh có daemon và storage độc lập với website (`IsolationMode = 'Strict'`, mặc định), hoặc đúng môi trường WSL `iprm-f12` theo ngoại lệ có phạm vi đã được Chủ dự án duyệt (`IsolationMode = 'IprmF12WslException'`). Overlay V3 dùng tag và subnet cố định. Context khác tên hoặc daemon khác ID chưa đủ chứng minh cách ly. Nếu thiếu bằng chứng về máy, daemon, đường dẫn dữ liệu và storage backing, DỪNG trước build/up.

Ngoại lệ `IprmF12WslException` chỉ áp dụng cho `iprm-f12` trên máy hiện hữu ở lượt dựng sạch F12:
- Daemon (`8190974b-ab7b-486c-af24-c81dfd1895d3`), socket (`unix:///var/run/docker.sock`), Docker root (`/var/lib/docker-f12`), distro (`iprm-f12`) và VHDX (`C:\iprm-f12\wsl\ext4.vhdx`) phải được xác minh tách biệt với Docker Desktop (`desktop-linux`, `npipe:////./pipe/dockerDesktopLinuxEngine`, `63e8405b-9714-47cc-b03b-a2c662fe878b`, `/var/lib/docker`).
- Chấp nhận dùng chung Windows host (`f3188b00-87b1-41e2-b043-58f74e78b1f9`), ổ `C:`, tài nguyên WSL2 và đường localhost; phải kiểm soát cổng, subnet, route, dung lượng và quyền truy cập trước build/up.
- Ngoại lệ không cho phép tác động website/DB hiện hữu, không mở staging công khai và không thay thế bằng chứng QA hoặc quyết định nghiệm thu F12.
- Không áp dụng ngoại lệ cho daemon Docker Desktop hiện hữu hay bất kỳ môi trường nào khác chỉ vì daemon ID khác nhau.

Chạy các khối trong cùng phiên PowerShell riêng trên máy Windows thử nhận cổng loopback. WSL2 hoặc Docker Desktop trên cùng host có thể dùng chung VM, VHDX hoặc storage dù tên distro/context khác nhau. Route Windows cũng có thể khác route trong môi trường chạy daemon. Cần xác minh riêng cả hai và đối chiếu backing disk/VHDX cùng chuỗi đĩa cha với môi trường website. Với context từ xa, route và cổng publish thuộc host của daemon. Quy trình này dừng nếu chưa chứng minh được cổng loopback thuộc máy Windows thử đang thực thi. Listener và route trong distro WSL chạy daemon được đọc trực tiếp cùng inventory Windows ngay trước các mốc build/up; không dùng lại snapshot cũ như bằng chứng cổng còn trống. Thiếu hoặc không đọc được inventory là dừng trước build/up.

### Bằng chứng cách ly và route

DEVOPS cung cấp một tệp JSON kiểm chứng ngoài checkout và SHA-256 của tệp qua kênh vận hành đã xác minh. **Chỉ chấp nhận đường dẫn tuyệt đối đầy đủ (`X:\...` hoặc UNC)**; mọi đường dẫn tương đối (`.\`, `..\`, `C:foo`, `\foo`) đều bị từ chối để tránh lệch giữa `[Environment]::CurrentDirectory` và `$PWD`. Đường dẫn thực của bằng chứng (sau khi giải symlink/junction) phải nằm ngoài checkout và ngoài `.git`. Tệp bằng chứng phải là tệp thường duy nhất có `NumberOfLinks = 1`, được kiểm qua Win32 `GetFileInformationByHandle` trên chính handle dùng để đọc byte (fail-closed nếu không kiểm được) để chặn mọi hardlink ngoài checkout cùng inode với tệp trong checkout hoặc `.git`.

Hash SHA-256 chỉ xác minh toàn vẹn tệp đã duyệt, **không tự chứng minh nội dung proof là đúng**; DEVOPS phải đối chiếu nguồn hạ tầng, ID máy/VM, ánh xạ endpoint tới daemon, đường dẫn Docker root, đĩa/volume backing và chuỗi đĩa cha của cả hai môi trường. Tệp phải ghi rõ người xác minh (`verifiedBy`), thời điểm (`verifiedAtUtc`, `routesObservedAtUtc`), nguồn chứng cứ (`sourceReference`) và danh sách route IPv4 đầy đủ từ môi trường chạy daemon.

- Chế độ `Strict` (`schemaVersion = 1`): các trường bắt buộc gồm `schemaVersion`, `context`, `endpoint`, `daemonId`, `daemonName`, `dockerRoot`, `executorMachineGuid`, `publishedPortsMachineGuid`, `protectedExecutorMachineGuid`, `daemonMachineId`, `protectedMachineId`, `protectedDaemonId`, `storageIds`, `protectedStorageIds`, `independentHost` (`true`), `independentStorage` (`true`), `verifiedBy`, `verifiedAtUtc`, `sourceReference`, `routesComplete` (`true`), `routesObservedAtUtc` và `daemonRoutes`.
- Chế độ `IprmF12WslException` (`schemaVersion = 2`): giữ kiểm tách biệt daemon/endpoint/root/VHDX với Docker Desktop, ghi rõ `isolationMode` (`IprmF12WslException`), `exceptionId` (`F12-EX-IPRM-F12-WSL-20261219`), `exceptionApprovedBy`, `exceptionApprovalRef`, `wslDistro` (`iprm-f12`), `vhdxPath` (`C:\iprm-f12\wsl\ext4.vhdx`), `vhdxDiskType` (`dynamic`), `vhdxHasHardQuota` (`false`), `protectedDockerRoot`, `protectedEndpoint`, `protectedVhdxPath`, `independentHost` (`false`), `independentStorage` (`false`), `sharedResources` (đúng bốn mục `windows-host`, `drive-c`, `wsl2-resources`, `localhost-loopback`), `noProductionImpactConfirmed` (`true`) và `noPublicStagingConfirmed` (`true`).

Thời điểm dùng ISO 8601 có múi giờ. `verifiedAtUtc` chứng thực máy/storage và có hạn riêng 15 phút; `routesObservedAtUtc` chứng thực route và có hạn riêng 15 phút. Snapshot route mới không làm mới chứng thực storage cũ. Route mặc định `0.0.0.0/0` được nhận diện riêng, các route cụ thể đều được so với ba subnet thử.

Dung lượng và VHDX: `C:\iprm-f12\wsl\ext4.vhdx` hiện là **đĩa động (~2,45 GiB), chưa có giới hạn cứng (quota) 20 GB**; `df` bên trong WSL báo đĩa ảo 1 TiB và **không** phản ánh dung lượng trống thực của ổ `C:` (~41,1 GiB tại thời điểm kiểm). Quy trình kiểm dung lượng trống thực của ổ chứa VHDX trước build/up với **ngưỡng bắt đầu `30 GiB`** (`$F12DiskStartMinGiB`) và **ngưỡng dừng `20 GiB`** (`$F12DiskStopMinGiB`). Hai ngưỡng này là kiểm soát preflight và điều kiện dừng vận hành, **không phải quota cứng**. Nhiệm vụ F12-FIX4 không resize, compact, di chuyển hay xóa VHDX.

Khối đầu định nghĩa các hàm kiểm. Các biến Compose kế thừa (`COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES`, `COMPOSE_ENV_FILES`, `COMPOSE_PATH_SEPARATOR`) bị **từ chối** trước khi gọi `Set-F12Environment` trong khối Build, trong `Assert-F12Compose` và trong `Assert-F12ComposeSources`; hàm `Set-F12Environment` tiếp tục xóa các biến môi trường ngoài allowlist trong phiên thử riêng (gồm biến OAuth/SMTP/API/`DOCKER_HOST`). Tệp env tạo trong checkout mới chỉ nhận hai khóa do bộ sinh bí mật tạo. Không in JSON Compose, mật khẩu, token hay giá trị canary.

~~~powershell
$ErrorActionPreference = 'Stop'
$F12Product = '16e84af509d506f093730775b3f519d166fee617'
$F12StorageEvidenceMaxAgeMinutes = 15
$F12RouteEvidenceMaxAgeMinutes = 15
$F12DiskStartMinGiB = 30
$F12DiskStopMinGiB = 20
$F12ApprovedException = [pscustomobject]@{
  ExceptionId         = 'F12-EX-IPRM-F12-WSL-20261219'
  WslDistro           = 'iprm-f12'
  Endpoint            = 'unix:///var/run/docker.sock'
  DaemonId            = '8190974b-ab7b-486c-af24-c81dfd1895d3'
  DockerRoot          = '/var/lib/docker-f12'
  VhdxPath            = 'C:\iprm-f12\wsl\ext4.vhdx'
  ProtectedContext    = 'desktop-linux'
  ProtectedEndpoint   = 'npipe:////./pipe/dockerDesktopLinuxEngine'
  ProtectedDaemonId   = '63e8405b-9714-47cc-b03b-a2c662fe878b'
  ProtectedDockerRoot = '/var/lib/docker'
  SharedMachineGuid   = 'f3188b00-87b1-41e2-b043-58f74e78b1f9'
  SharedResources     = @('windows-host','drive-c','wsl2-resources','localhost-loopback')
}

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
  $env:IPRM_API_SUBNET = '10.88.0.0/24'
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

function Read-F12EnvFile([string]$EnvFile) {
  $seen = @{}
  foreach ($line in @(Get-Content -LiteralPath $EnvFile -Encoding UTF8 -ErrorAction Stop)) {
    if ($line -match '^\s*(#.*)?$') { continue }
    if ($line -cmatch '^SECRET_KEY=([0-9a-f]{64})$') { $key = 'SECRET_KEY'; $value = $Matches[1] }
    elseif ($line -cmatch '^POSTGRES_PASSWORD=([0-9a-f]{48})$') { $key = 'POSTGRES_PASSWORD'; $value = $Matches[1] }
    else { throw 'Tệp env thử có khóa hoặc định dạng không được phép' }
    if ($seen.ContainsKey($key)) { throw 'Tệp env thử có khóa trùng' }
    $seen[$key] = $value
  }
  if ($seen.Count -ne 2) { throw 'Tệp env thử thiếu khóa bắt buộc' }
  return $seen
}

function Assert-F12Keys($Object, [string[]]$Keys, [string]$Label, [switch]$AllowSubset) {
  if ($null -eq $Object) {
    if ($Keys.Count -eq 0) { return }
    throw "Thiếu $Label"
  }
  if ($Object -isnot [pscustomobject]) { throw "Sai kiểu $Label" }
  $actual = @($Object.PSObject.Properties | ForEach-Object { $_.Name })
  foreach ($key in $actual) {
    if ($Keys -cnotcontains $key) { throw "Khóa ngoài danh sách tại $Label" }
  }
  if (-not $AllowSubset) {
    foreach ($key in $Keys) {
      if ($actual -cnotcontains $key) { throw "Thiếu khóa tại $Label / $key" }
    }
  }
}

function Get-F12Range([string]$Cidr) {
  $parts = $Cidr.Split('/')
  if ($parts.Count -ne 2 -or $parts[1] -notmatch '^[0-9]{1,3}$') { throw 'CIDR không hợp lệ' }
  $prefix = [int]$parts[1]
  if ($parts[0].Contains(':')) {
    $ip = $null
    if ($prefix -gt 128 -or -not [Net.IPAddress]::TryParse($parts[0], [ref]$ip) -or
        $ip.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetworkV6 -or $ip.IsIPv4MappedToIPv6) {
      throw 'CIDR IPv6 không hợp lệ'
    }
    return [pscustomobject]@{ Family = 6; Prefix = $prefix }
  }
  if ($parts[0] -notmatch '^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})$' -or
      $prefix -gt 32) { throw 'CIDR IPv4 không hợp lệ' }
  $number = [uint64]0
  foreach ($octet in $parts[0].Split('.')) {
    $n = [int]$octet
    if ($n -gt 255) { throw 'Octet IPv4 không hợp lệ' }
    $number = $number * 256 + $n
  }
  $size = [uint64][math]::Pow(2, (32 - $prefix))
  $start = [uint64]([math]::Floor($number / $size) * $size)
  return [pscustomobject]@{ Family = 4; Prefix = $prefix; Start = $start; End = ($start + $size - 1) }
}

function Assert-F12NetworkSafety($Networks, $ExecutorRoutes, $DaemonRoutes) {
  $wanted = @('10.88.0.0/24','10.98.1.0/24','10.98.2.0/24')
  if (@($Networks).Count -eq 0 -or @($ExecutorRoutes).Count -eq 0 -or @($DaemonRoutes).Count -eq 0) {
    throw 'Thiếu inventory mạng hoặc route'
  }
  $seen = @{}
  $sources = @()
  foreach ($network in $Networks) {
    if ([string]::IsNullOrWhiteSpace($network.Name) -or $seen.ContainsKey($network.Name)) {
      throw 'Tên mạng thiếu hoặc trùng'
    }
    $seen[$network.Name] = $true
    $subnets = @($network.Subnets | Where-Object { $null -ne $_ })
    if ($subnets.Count -eq 0 -and $network.Name -notin @('host','none')) {
      throw 'Không đọc được IPAM của mạng'
    }
    foreach ($subnet in $subnets) {
      $sources += [pscustomobject]@{ Kind = 'network'; Cidr = $subnet }
    }
  }
  foreach ($route in $ExecutorRoutes) { $sources += [pscustomobject]@{ Kind = 'executor-route'; Cidr = $route } }
  foreach ($route in $DaemonRoutes) { $sources += [pscustomobject]@{ Kind = 'daemon-route'; Cidr = $route } }
  foreach ($source in $sources) {
    $range = Get-F12Range $source.Cidr
    if ($range.Family -ne 4) { continue }
    if ($source.Kind -ne 'network' -and $range.Prefix -eq 0) { continue }
    foreach ($target in $wanted) {
      $candidate = Get-F12Range $target
      if ($range.Start -le $candidate.End -and $candidate.Start -le $range.End) {
        throw ("Subnet trùng tại " + $source.Kind + " với " + $target)
      }
    }
  }
}

function Convert-F12Utc($Value) {
  if ($Value -is [DateTime] -and $Value.Kind -ne [DateTimeKind]::Unspecified) {
    return [DateTimeOffset]$Value
  }
  $parsed = [DateTimeOffset]::MinValue
  if ($Value -isnot [string] -or $Value -notmatch '(Z|[+-][0-9]{2}:[0-9]{2})$' -or
      -not [DateTimeOffset]::TryParse($Value, [ref]$parsed)) { throw 'Thời điểm không hợp lệ' }
  return $parsed
}

function Assert-F12AbsolutePath([string]$Path, [string]$Label) {
  if ([string]::IsNullOrWhiteSpace($Path)) { throw "Đường dẫn rỗng tại $Label" }
  if (-not [IO.Path]::IsPathRooted($Path) -or
      ($Path -notmatch '^[a-zA-Z]:[\\/]' -and $Path -notmatch '^\\\\[^\\/]+[\\/][^\\/]+')) {
    throw "Chỉ chấp nhận đường dẫn tuyệt đối tại $Label"
  }
}

function Initialize-F12FileGuard {
  if ('F12FileGuard' -as [type]) { return }
  Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class F12FileGuard {
  [StructLayout(LayoutKind.Sequential)]
  public struct BY_HANDLE_FILE_INFORMATION {
    public uint FileAttributes;
    public System.Runtime.InteropServices.ComTypes.FILETIME CreationTime;
    public System.Runtime.InteropServices.ComTypes.FILETIME LastAccessTime;
    public System.Runtime.InteropServices.ComTypes.FILETIME LastWriteTime;
    public uint VolumeSerialNumber;
    public uint FileSizeHigh;
    public uint FileSizeLow;
    public uint NumberOfLinks;
    public uint FileIndexHigh;
    public uint FileIndexLow;
  }
  [DllImport("kernel32.dll", SetLastError = true)]
  private static extern bool GetFileInformationByHandle(SafeFileHandle hFile, out BY_HANDLE_FILE_INFORMATION info);
  private const uint FILE_ATTRIBUTE_DIRECTORY = 0x10;
  private const uint FILE_ATTRIBUTE_REPARSE_POINT = 0x400;
  private static BY_HANDLE_FILE_INFORMATION InspectHandle(FileStream fs) {
    BY_HANDLE_FILE_INFORMATION info;
    if (!GetFileInformationByHandle(fs.SafeFileHandle, out info)) {
      throw new IOException("Khong doc duoc thong tin lien ket tep");
    }
    if ((info.FileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0) {
      throw new IOException("Duong dan la thu muc");
    }
    if ((info.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0) {
      throw new IOException("Tep la reparse point");
    }
    if (info.NumberOfLinks != 1) {
      throw new IOException("Tep co hardlink (NumberOfLinks != 1)");
    }
    return info;
  }
  public static uint CheckSingleLink(string path) {
    using (var fs = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) {
      return InspectHandle(fs).NumberOfLinks;
    }
  }
  public static byte[] ReadSingleLinkBytes(string path) {
    using (var fs = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.Read)) {
      InspectHandle(fs);
      using (var ms = new MemoryStream()) {
        fs.CopyTo(ms);
        return ms.ToArray();
      }
    }
  }
}
'@ -ErrorAction Stop
}

function Get-F12FileIdentity([string]$Path) {
  try {
    Initialize-F12FileGuard
    return [F12FileGuard]::CheckSingleLink($Path)
  } catch {
    throw 'Không xác minh được liên kết cứng của tệp (có hardlink hoặc lỗi kiểm)'
  }
}

function Read-F12ProtectedBytes([string]$Path) {
  try {
    Initialize-F12FileGuard
    return [F12FileGuard]::ReadSingleLinkBytes($Path)
  } catch {
    throw 'Bằng chứng cách ly có hardlink hoặc không xác minh được liên kết cứng'
  }
}

function Get-F12VolumeFreeBytes([string]$Path) {
  Assert-F12AbsolutePath $Path 'đường dẫn ổ đĩa'
  $root = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path))
  if ($root -notmatch '^[a-zA-Z]:\\$') { throw 'Không xác định được ổ đĩa chứa VHDX' }
  try {
    $drive = [IO.DriveInfo]::new($root)
    if (-not $drive.IsReady) { throw 'Ổ đĩa chưa sẵn sàng' }
    $free = [uint64]$drive.AvailableFreeSpace
  } catch { throw 'Không đọc được dung lượng trống ổ chứa VHDX' }
  if ($free -le 0) { throw 'Không đọc được dung lượng trống ổ chứa VHDX' }
  return $free
}

function Assert-F12DiskSpace([uint64]$FreeBytes, [ValidateSet('Build','Up')][string]$Phase,
                             [double]$StartMinGiB, [double]$StopMinGiB) {
  if ($StartMinGiB -le 0 -or $StopMinGiB -le 0 -or $StartMinGiB -lt $StopMinGiB) {
    throw 'Ngưỡng dung lượng không hợp lệ'
  }
  if ($FreeBytes -le 0) { throw 'Không đọc được dung lượng trống ổ chứa VHDX' }
  $freeGiB = $FreeBytes / 1GB
  if ($Phase -eq 'Build' -and $freeGiB -lt $StartMinGiB) {
    throw ("Dung lượng trống dưới ngưỡng bắt đầu ({0} GiB)" -f $StartMinGiB)
  }
  if ($Phase -eq 'Up' -and $freeGiB -lt $StopMinGiB) {
    throw ("Dung lượng trống dưới ngưỡng dừng ({0} GiB)" -f $StopMinGiB)
  }
}

function Assert-F12VhdxState([string]$VhdxPath, [string]$ProtectedVhdxPath,
                             [ValidateSet('Build','Up')][string]$Phase) {
  Assert-F12AbsolutePath $VhdxPath 'đường dẫn VHDX'
  Assert-F12AbsolutePath $ProtectedVhdxPath 'đường dẫn VHDX được bảo vệ'
  $realVhdx = Resolve-F12RealPath $VhdxPath
  if (-not (Test-Path -LiteralPath $realVhdx -PathType Leaf)) { throw 'Không tìm thấy tệp VHDX đã duyệt' }
  $null = Get-F12FileIdentity $realVhdx
  $protectedReal = [IO.Path]::GetFullPath($ProtectedVhdxPath)
  if (Test-Path -LiteralPath $ProtectedVhdxPath) {
    $protectedReal = Resolve-F12RealPath $ProtectedVhdxPath
  }
  if ($realVhdx.Equals($protectedReal, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'VHDX thử trùng VHDX Docker Desktop'
  }
  if (-not $realVhdx.Equals($F12ApprovedException.VhdxPath, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'VHDX không khớp ngoại lệ iprm-f12 đã duyệt'
  }
  $freeBytes = Get-F12VolumeFreeBytes $realVhdx
  Assert-F12DiskSpace $freeBytes $Phase $F12DiskStartMinGiB $F12DiskStopMinGiB
  return [pscustomobject]@{ RealPath = $realVhdx; FreeBytes = $freeBytes; Drive = [IO.Path]::GetPathRoot($realVhdx) }
}

function Assert-F12Isolation($Evidence, $Daemon, [string]$Context, [string]$ExecutorGuid,
                             [string]$ProtectedDaemonId,
                             [ValidateSet('Strict','IprmF12WslException')][string]$IsolationMode = 'Strict',
                             [string]$DaemonWslDistro = '') {
  if ($IsolationMode -eq 'IprmF12WslException') {
    $required = @('schemaVersion','isolationMode','exceptionId','exceptionApprovedBy','exceptionApprovalRef',
      'context','endpoint','wslDistro','daemonId','daemonName','dockerRoot','vhdxPath','vhdxDiskType',
      'vhdxHasHardQuota','executorMachineGuid','publishedPortsMachineGuid','protectedExecutorMachineGuid',
      'daemonMachineId','protectedMachineId','protectedDaemonId','protectedDockerRoot','protectedEndpoint',
      'protectedVhdxPath','storageIds','protectedStorageIds','independentHost','independentStorage',
      'sharedResources','noProductionImpactConfirmed','noPublicStagingConfirmed','verifiedBy',
      'verifiedAtUtc','sourceReference','routesComplete','routesObservedAtUtc','daemonRoutes')
    Assert-F12Keys $Evidence $required 'bằng chứng ngoại lệ iprm-f12'
    if (($Evidence.schemaVersion -isnot [int] -and $Evidence.schemaVersion -isnot [long]) -or
        $Evidence.schemaVersion -ne 2 -or
        $Evidence.isolationMode -isnot [string] -or $Evidence.isolationMode -cne 'IprmF12WslException' -or
        $Evidence.exceptionId -isnot [string] -or $Evidence.exceptionId -cne $F12ApprovedException.ExceptionId) {
      throw 'Chứng thực không khớp ngoại lệ iprm-f12 đã duyệt'
    }
    if ($Evidence.independentHost -isnot [bool] -or $Evidence.independentHost -or
        $Evidence.independentStorage -isnot [bool] -or $Evidence.independentStorage -or
        $Evidence.vhdxDiskType -isnot [string] -or $Evidence.vhdxDiskType -cne 'dynamic' -or
        $Evidence.vhdxHasHardQuota -isnot [bool] -or $Evidence.vhdxHasHardQuota -or
        $Evidence.noProductionImpactConfirmed -isnot [bool] -or -not $Evidence.noProductionImpactConfirmed -or
        $Evidence.noPublicStagingConfirmed -isnot [bool] -or -not $Evidence.noPublicStagingConfirmed -or
        $Evidence.routesComplete -isnot [bool] -or -not $Evidence.routesComplete) {
      throw 'Thiếu xác nhận giới hạn dùng chung của ngoại lệ iprm-f12'
    }
    foreach ($key in @('exceptionApprovedBy','exceptionApprovalRef','context','endpoint','wslDistro',
        'daemonId','daemonName','dockerRoot','vhdxPath','executorMachineGuid','publishedPortsMachineGuid',
        'protectedExecutorMachineGuid','daemonMachineId','protectedMachineId','protectedDaemonId',
        'protectedDockerRoot','protectedEndpoint','protectedVhdxPath','verifiedBy','sourceReference')) {
      if ($Evidence.$key -isnot [string] -or [string]::IsNullOrWhiteSpace($Evidence.$key) -or
          $Evidence.$key -match '^\s*<') { throw "Thiếu bằng chứng $key" }
    }
    if ($Context -ieq $F12ApprovedException.ProtectedContext -or
        $Evidence.context -ieq $F12ApprovedException.ProtectedContext) {
      throw 'Không áp dụng ngoại lệ cho context Docker Desktop'
    }
    if ($Evidence.wslDistro -cne $F12ApprovedException.WslDistro -or
        $DaemonWslDistro -cne $F12ApprovedException.WslDistro) {
      throw 'Distro WSL không khớp ngoại lệ iprm-f12'
    }
    if ($Evidence.endpoint -cne $F12ApprovedException.Endpoint -or
        $Daemon.Endpoint -cne $F12ApprovedException.Endpoint -or
        $Evidence.endpoint -match '^npipe://' -or $Evidence.endpoint -match 'dockerDesktopLinuxEngine') {
      throw 'Endpoint/socket không khớp ngoại lệ iprm-f12'
    }
    if ($Evidence.daemonId -cne $F12ApprovedException.DaemonId -or
        $Daemon.Id -cne $F12ApprovedException.DaemonId -or
        $Daemon.Id -eq $ProtectedDaemonId -or
        $Daemon.Id -eq $F12ApprovedException.ProtectedDaemonId) {
      throw 'Daemon ID không khớp ngoại lệ iprm-f12 hoặc trùng Docker Desktop'
    }
    if ($Evidence.dockerRoot -cne $F12ApprovedException.DockerRoot -or
        $Daemon.Root -cne $F12ApprovedException.DockerRoot -or
        $Daemon.Root -ceq $F12ApprovedException.ProtectedDockerRoot) {
      throw 'Docker root không khớp ngoại lệ iprm-f12 hoặc trùng Docker Desktop'
    }
    if ($Evidence.context -cne $Context -or $Evidence.daemonName -cne $Daemon.Name -or
        $Evidence.protectedDaemonId -cne $ProtectedDaemonId -or
        $Evidence.protectedDaemonId -cne $F12ApprovedException.ProtectedDaemonId -or
        $Evidence.protectedDockerRoot -cne $F12ApprovedException.ProtectedDockerRoot -or
        $Evidence.protectedEndpoint -cne $F12ApprovedException.ProtectedEndpoint) {
      throw 'Bằng chứng không khớp đích hoặc mốc Docker Desktop được bảo vệ'
    }
    Assert-F12AbsolutePath $Evidence.vhdxPath 'vhdxPath'
    Assert-F12AbsolutePath $Evidence.protectedVhdxPath 'protectedVhdxPath'
    $vhdxNorm = [IO.Path]::GetFullPath($Evidence.vhdxPath)
    $protVhdxNorm = [IO.Path]::GetFullPath($Evidence.protectedVhdxPath)
    if (-not $vhdxNorm.Equals($F12ApprovedException.VhdxPath, [StringComparison]::OrdinalIgnoreCase) -or
        $vhdxNorm.Equals($protVhdxNorm, [StringComparison]::OrdinalIgnoreCase)) {
      throw 'Đường dẫn VHDX không khớp ngoại lệ iprm-f12 hoặc trùng Docker Desktop'
    }
    if ($Evidence.executorMachineGuid -ine $ExecutorGuid -or
        $Evidence.publishedPortsMachineGuid -ine $ExecutorGuid -or
        $Evidence.protectedExecutorMachineGuid -ine $ExecutorGuid -or
        $ExecutorGuid -ine $F12ApprovedException.SharedMachineGuid) {
      throw 'Host Windows không khớp ngoại lệ iprm-f12 đã duyệt'
    }
    if ($Evidence.daemonMachineId -ieq $Evidence.protectedMachineId) {
      throw 'Định danh môi trường daemon trùng Docker Desktop'
    }
    if ($Evidence.sharedResources -isnot [array] -or
        $Evidence.sharedResources.Count -ne $F12ApprovedException.SharedResources.Count) {
      throw 'Danh sách tài nguyên dùng chung chưa đầy đủ'
    }
    foreach ($res in $F12ApprovedException.SharedResources) {
      if ($Evidence.sharedResources -cnotcontains $res) {
        throw "Thiếu khai báo tài nguyên dùng chung: $res"
      }
    }
    if ($Evidence.storageIds -isnot [array] -or $Evidence.protectedStorageIds -isnot [array] -or
        $Evidence.storageIds.Count -eq 0 -or $Evidence.protectedStorageIds.Count -eq 0) {
      throw 'Thiếu ID storage backing'
    }
    foreach ($id in @($Evidence.storageIds) + @($Evidence.protectedStorageIds)) {
      if ($id -isnot [string] -or [string]::IsNullOrWhiteSpace($id) -or $id -match '^\s*<') {
        throw 'ID storage không hợp lệ'
      }
    }
    if (@($Evidence.storageIds | Where-Object { $_.Equals($vhdxNorm, [StringComparison]::OrdinalIgnoreCase) }).Count -eq 0) {
      throw 'storageIds thiếu đường dẫn VHDX iprm-f12'
    }
    foreach ($id in $Evidence.storageIds) {
      if ($Evidence.protectedStorageIds -icontains $id) { throw 'Storage backing trùng Docker Desktop' }
    }
  } else {
    $required = @('schemaVersion','context','endpoint','daemonId','daemonName','dockerRoot',
      'executorMachineGuid','publishedPortsMachineGuid','protectedExecutorMachineGuid',
      'daemonMachineId','protectedMachineId','protectedDaemonId','storageIds','protectedStorageIds',
      'independentHost','independentStorage','verifiedBy','verifiedAtUtc','sourceReference',
      'routesComplete','routesObservedAtUtc','daemonRoutes')
    Assert-F12Keys $Evidence $required 'bằng chứng cách ly'
    if (($Evidence.schemaVersion -isnot [int] -and $Evidence.schemaVersion -isnot [long]) -or
        $Evidence.schemaVersion -ne 1 -or $Evidence.independentHost -isnot [bool] -or
        $Evidence.independentStorage -isnot [bool] -or $Evidence.routesComplete -isnot [bool] -or
        -not $Evidence.independentHost -or -not $Evidence.independentStorage -or -not $Evidence.routesComplete) {
      throw 'Chưa xác minh độc lập máy, storage hoặc route'
    }
    foreach ($key in @('context','endpoint','daemonId','daemonName','dockerRoot','executorMachineGuid',
        'publishedPortsMachineGuid','protectedExecutorMachineGuid','daemonMachineId','protectedMachineId',
        'protectedDaemonId','verifiedBy','sourceReference')) {
      if ($Evidence.$key -isnot [string] -or [string]::IsNullOrWhiteSpace($Evidence.$key) -or
          $Evidence.$key -match '^\s*<') { throw "Thiếu bằng chứng $key" }
    }
    if ($Evidence.context -cne $Context -or $Evidence.endpoint -cne $Daemon.Endpoint -or
        $Evidence.daemonId -cne $Daemon.Id -or $Evidence.daemonName -cne $Daemon.Name -or
        $Evidence.dockerRoot -cne $Daemon.Root -or $Evidence.executorMachineGuid -ine $ExecutorGuid -or
        $Evidence.publishedPortsMachineGuid -ine $ExecutorGuid -or
        $Evidence.protectedDaemonId -cne $ProtectedDaemonId) { throw 'Bằng chứng không khớp đích đang kiểm' }
    if ($Daemon.Id -eq $ProtectedDaemonId -or
        $Evidence.daemonMachineId -ieq $Evidence.protectedMachineId -or
        $Evidence.executorMachineGuid -ieq $Evidence.protectedExecutorMachineGuid) {
      throw 'Máy hoặc daemon trùng môi trường được bảo vệ'
    }
    if ($Evidence.storageIds -isnot [array] -or $Evidence.protectedStorageIds -isnot [array] -or
        $Evidence.storageIds.Count -eq 0 -or $Evidence.protectedStorageIds.Count -eq 0) {
      throw 'Thiếu ID storage backing'
    }
    foreach ($id in @($Evidence.storageIds) + @($Evidence.protectedStorageIds)) {
      if ($id -isnot [string] -or [string]::IsNullOrWhiteSpace($id) -or $id -match '^\s*<') {
        throw 'ID storage không hợp lệ'
      }
    }
    foreach ($id in $Evidence.storageIds) {
      if ($Evidence.protectedStorageIds -icontains $id) { throw 'Storage backing trùng website' }
    }
  }
  if ($Evidence.daemonRoutes -isnot [array] -or $Evidence.daemonRoutes.Count -eq 0) {
    throw 'Thiếu route của môi trường daemon'
  }
  $verified = Convert-F12Utc $Evidence.verifiedAtUtc
  $observed = Convert-F12Utc $Evidence.routesObservedAtUtc
  $now = [DateTimeOffset]::UtcNow
  if ($verified -gt $now) { throw 'Thời điểm chứng thực máy/storage ở tương lai' }
  if ($observed -gt $now) { throw 'Thời điểm quan sát route ở tương lai' }
  if (($now - $verified).TotalMinutes -gt $F12StorageEvidenceMaxAgeMinutes) {
    throw 'Chứng thực máy/storage đã cũ'
  }
  if (($now - $observed).TotalMinutes -gt $F12RouteEvidenceMaxAgeMinutes) {
    throw 'Snapshot route đã cũ'
  }
}

function Resolve-F12RealPath([string]$Path) {
  if ([string]::IsNullOrWhiteSpace($Path)) { throw 'Đường dẫn rỗng' }
  $full = [IO.Path]::GetFullPath($Path)
  for ($depth = 0; $depth -lt 40; $depth++) {
    $root = [IO.Path]::GetPathRoot($full)
    $parts = @($full.Substring($root.Length) -split '[\\/]' | Where-Object { $_ -ne '' })
    $current = $root
    $changed = $false
    for ($index = 0; $index -lt $parts.Count; $index++) {
      $part = $parts[$index]
      $next = Join-Path $current $part
      $item = Get-Item -LiteralPath $next -Force -ErrorAction Stop
      if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        $target = @($item.Target)[0]
        if ([string]::IsNullOrWhiteSpace($target)) { throw "Không xác định được đích liên kết $next" }
        if ($target.StartsWith('\\?\')) { $target = $target.Substring(4) }
        elseif ($target.StartsWith('\??\')) { $target = $target.Substring(4) }
        if (-not [IO.Path]::IsPathRooted($target)) {
          $target = Join-Path (Split-Path -Parent $next) $target
        }
        $resolved = [IO.Path]::GetFullPath($target)
        $tail = @()
        if ($index + 1 -lt $parts.Count) { $tail = @($parts[($index + 1)..($parts.Count - 1)]) }
        if ($tail.Count -gt 0) {
          $resolved = [IO.Path]::GetFullPath(
            $resolved.TrimEnd([char[]]@('\','/')) + '\' + ($tail -join '\'))
        }
        $full = $resolved
        $changed = $true
        break
      }
      $current = $next
    }
    if (-not $changed) { return [IO.Path]::GetFullPath($current) }
  }
  throw 'Quá nhiều liên kết khi xác định đường dẫn thực'
}

function Read-F12Isolation([string]$Path, [string]$Sha256, $Daemon, [string]$Context,
                            [string]$ExecutorGuid, [string]$ProtectedDaemonId, [string]$RepoRoot,
                            [ValidateSet('Strict','IprmF12WslException')][string]$IsolationMode = 'Strict',
                            [string]$DaemonWslDistro = '') {
  if ($Sha256 -notmatch '^[0-9a-fA-F]{64}$') { throw 'Thiếu tệp hoặc hash bằng chứng cách ly' }
  Assert-F12AbsolutePath $Path 'bằng chứng cách ly'
  Assert-F12AbsolutePath $RepoRoot 'gốc checkout'
  $realPath = Resolve-F12RealPath $Path
  if (-not (Test-Path -LiteralPath $realPath -PathType Leaf)) { throw 'Thiếu tệp hoặc hash bằng chứng cách ly' }
  $repo = Resolve-F12RealPath $RepoRoot
  $separators = [char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
  $prefix = $repo.TrimEnd($separators) + [IO.Path]::DirectorySeparatorChar
  if ($realPath.Equals($repo, [StringComparison]::OrdinalIgnoreCase) -or
      $realPath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Bằng chứng cách ly nằm trong checkout'
  }
  $bytes = Read-F12ProtectedBytes $realPath
  $hasher = [Security.Cryptography.SHA256]::Create()
  try { $digest = [BitConverter]::ToString($hasher.ComputeHash($bytes)).Replace('-','') }
  finally { $hasher.Dispose() }
  if ($digest -ine $Sha256) { throw 'Hash bằng chứng cách ly không khớp' }
  try {
    $text = [Text.Encoding]::UTF8.GetString($bytes).TrimStart([char]0xFEFF)
    $evidence = $text | ConvertFrom-Json -ErrorAction Stop
  } catch { throw 'Không đọc được bằng chứng cách ly' }
  Assert-F12Isolation $evidence $Daemon $Context $ExecutorGuid $ProtectedDaemonId $IsolationMode $DaemonWslDistro
  return $evidence
}

function Get-F12DockerOutput([string]$Context, [string[]]$Arguments) {
  if ([string]::IsNullOrWhiteSpace($Context) -or $Context -like '<*') { throw 'Thiếu context đã xác minh' }
  try {
    $out = @(& docker --context $Context @Arguments 2>$null)
    if ($LASTEXITCODE -ne 0) { throw 'Lệnh Docker thất bại' }
  } catch { throw 'Không đọc được inventory Docker của context đã chọn' }
  return $out
}

function Get-F12Daemon([string]$Context) {
  $endpoint = @(Get-F12DockerOutput $Context @('context','inspect',$Context,'--format','{{.Endpoints.docker.Host}}'))
  $info = @(Get-F12DockerOutput $Context @('info','--format','{{.ID}}|{{.Name}}|{{.DockerRootDir}}|{{.OSType}}'))
  if ($endpoint.Count -ne 1 -or $info.Count -ne 1 -or [string]::IsNullOrWhiteSpace($endpoint[0])) {
    throw 'Không xác định được endpoint hoặc daemon'
  }
  $fields = $info[0].Split('|')
  if ($fields.Count -ne 4 -or @($fields | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count -gt 0 -or
      $fields[3] -ne 'linux') { throw 'Thông tin daemon thiếu hoặc không phải Linux' }
  return [pscustomobject]@{ Endpoint = $endpoint[0]; Id = $fields[0]; Name = $fields[1]; Root = $fields[2] }
}

function Get-F12Networks([string]$Context) {
  $rows = @(Get-F12DockerOutput $Context @('network','ls','--no-trunc','--format','{{.ID}}|{{.Name}}'))
  if ($rows.Count -eq 0) { throw 'Không đọc được danh sách mạng Docker' }
  foreach ($row in $rows) {
    $fields = $row.Split('|')
    if ($fields.Count -ne 2 -or [string]::IsNullOrWhiteSpace($fields[0]) -or
        [string]::IsNullOrWhiteSpace($fields[1])) { throw 'Inventory mạng sai định dạng' }
    $raw = @(Get-F12DockerOutput $Context @('network','inspect','--format','{{json .IPAM.Config}}',$fields[0]))
    if ($raw.Count -ne 1) { throw 'Không đọc được IPAM mạng' }
    try { $ipam = $raw[0] | ConvertFrom-Json -ErrorAction Stop }
    catch { throw 'IPAM mạng sai định dạng' }
    $subnets = @()
    foreach ($entry in @($ipam)) {
      if ($null -eq $entry) { continue }
      if ($entry.Subnet -isnot [string] -or [string]::IsNullOrWhiteSpace($entry.Subnet)) {
        throw 'IPAM thiếu subnet'
      }
      $subnets += $entry.Subnet
    }
    [pscustomobject]@{ Name = $fields[1]; Subnets = $subnets }
  }
}

function Get-F12ExecutorRoutes {
  try { $routes = @(Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore -ErrorAction Stop) }
  catch { throw 'Không đọc được route IPv4 của máy thực thi' }
  if ($routes.Count -eq 0) { throw 'Danh sách route máy thực thi rỗng' }
  foreach ($route in $routes) {
    if ($route.DestinationPrefix -isnot [string] -or [string]::IsNullOrWhiteSpace($route.DestinationPrefix)) {
      throw 'Route máy thực thi thiếu prefix'
    }
    $route.DestinationPrefix
  }
}

function Invoke-F12Wsl([string[]]$Arguments) {
  $out = @(& wsl.exe @Arguments 2>$null)
  if ($LASTEXITCODE -ne 0) { throw 'Lệnh WSL thất bại' }
  return $out
}

function Get-F12WslListeners([string]$Distro) {
  if ([string]::IsNullOrWhiteSpace($Distro)) { return @() }
  if ($Distro -like '<*') { throw 'Thiếu distro WSL đã xác minh' }
  $running = @(Invoke-F12Wsl @('-l','--running','-q') |
    ForEach-Object { ($_ -replace "`0",'').Trim() } | Where-Object { $_ -ne '' })
  if ($running -cnotcontains $Distro) { throw "Daemon WSL chưa chạy $Distro" }
  $lines = @(Invoke-F12Wsl @('-d',$Distro,'-e','ss','-lntH'))
  $rows = @()
  foreach ($line in $lines) {
    $clean = ($line -replace "`0",'').Trim()
    if ($clean -eq '') { continue }
    if ($clean -notmatch '^LISTEN\s+\d+\s+\d+\s+\S+:(\d+)\s+\S+$') {
      throw "Inventory listener WSL sai định dạng $Distro"
    }
    $port = [int]$Matches[1]
    if ($port -lt 1 -or $port -gt 65535) {
      throw "Cổng listener WSL ngoài phạm vi $Distro"
    }
    $rows += [pscustomobject]@{ Environment = 'wsl'; Distro = $Distro; Port = $port }
  }
  if ($rows.Count -eq 0) { throw "Inventory listener WSL rỗng $Distro" }
  return $rows
}

function Get-F12WslRoutes([string]$Distro) {
  if ([string]::IsNullOrWhiteSpace($Distro)) { return @() }
  if ($Distro -like '<*') { throw 'Thiếu distro WSL đã xác minh' }
  $running = @(Invoke-F12Wsl @('-l','--running','-q') |
    ForEach-Object { ($_ -replace "`0",'').Trim() } | Where-Object { $_ -ne '' })
  if ($running -cnotcontains $Distro) { throw "Daemon WSL chưa chạy $Distro" }
  $lines = @(Invoke-F12Wsl @('-d',$Distro,'-e','ip','-4','route','show'))
  $routes = @()
  foreach ($line in $lines) {
    $clean = ($line -replace "`0",'').Trim()
    if ($clean -eq '') { continue }
    if ($clean -match '^default\b') {
      $routes += '0.0.0.0/0'
    } elseif ($clean -match '^(?:(?:blackhole|unreachable|prohibit|throw)\s+)?(\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?)\b') {
      $cidr = $Matches[1]
      if (-not $cidr.Contains('/')) { $cidr += '/32' }
      $null = Get-F12Range $cidr
      $routes += $cidr
    } else {
      throw "Inventory route WSL sai định dạng $Distro"
    }
  }
  if ($routes.Count -eq 0) { throw "Inventory route WSL rỗng $Distro" }
  return $routes
}

function Get-F12ExecutorGuid {
  try { $id = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Cryptography' -Name MachineGuid -ErrorAction Stop }
  catch { throw 'Không đọc được định danh máy thực thi' }
  if ([string]::IsNullOrWhiteSpace($id)) { throw 'Định danh máy thực thi rỗng' }
  return $id
}

function Assert-F12Config($Config, [string]$DeployDir, [string]$EnvFile) {
  $secrets = Read-F12EnvFile $EnvFile
  Assert-F12Keys $Config @('name','services','networks','volumes','x-backend-build','x-backend-env',
    'x-backend-notify-ai-env') 'Compose' -AllowSubset
  foreach ($key in @('name','services','networks','volumes')) {
    if ($null -eq $Config.$key) { throw "Compose thiếu $key" }
  }
  if ($Config.name -isnot [string] -or $Config.name -cne 'iprm-f12-demo') { throw 'Tên project sai' }
  $names = @('postgres','migrate','backend','maintenance','worker','frontend','edge','feed','mailpit')
  Assert-F12Keys $Config.services $names 'service'
  $nets = @{
    postgres = @('iprm_data'); migrate = @('iprm_data'); maintenance = @('iprm_data')
    backend = @('iprm_api','iprm_data'); worker = @('iprm_data')
    frontend = @('iprm_web'); edge = @('iprm_api','iprm_web')
    feed = @('iprm_data','iprm_web'); mailpit = @('iprm_data','iprm_web')
  }
  $subnets = @{ iprm_api = '10.88.0.0/24'; iprm_data = '10.98.1.0/24'; iprm_web = '10.98.2.0/24' }
  Assert-F12Keys $Config.networks @($subnets.Keys) 'network'
  foreach ($name in $subnets.Keys) {
    $network = $Config.networks.$name
    Assert-F12Keys $network @('name','ipam') "network $name"
    if ($network.name -isnot [string] -or $network.name -cne ("iprm-f12-demo_" + $name)) { throw "Tên network sai tại $name" }
    Assert-F12Keys $network.ipam @('config') "IPAM $name"
    $cfg = $network.ipam.config
    if ($cfg -isnot [array] -or $cfg.Count -ne 1) { throw "IPAM sai kiểu tại $name" }
    Assert-F12Keys $cfg[0] @('subnet') "subnet $name"
    if ($cfg[0].subnet -isnot [string] -or $cfg[0].subnet -cne $subnets[$name]) {
      throw "Subnet sai tại $name"
    }
  }
  $volumes = @('iprm_demo_pgdata','iprm_reports','edge_tls')
  Assert-F12Keys $Config.volumes $volumes 'volume'
  foreach ($name in $volumes) {
    $volume = $Config.volumes.$name
    Assert-F12Keys $volume @('name') "volume $name"
    if ($volume.name -isnot [string] -or $volume.name -cne ("iprm-f12-demo_" + $name)) { throw "Tên volume sai tại $name" }
  }
  $mounts = @{
    postgres = @('iprm_demo_pgdata','/var/lib/postgresql/data','rw')
    backend = @('iprm_reports','/data/reports','ro')
    worker = @('iprm_reports','/data/reports','rw')
    edge = @('edge_tls','/etc/nginx/tls','rw')
  }
  $baseEnv = @('ALLOWED_ORIGINS','COOKIE_SECURE','DATABASE_URL','FORWARDED_ALLOW_IPS',
    'LOGIN_HASH_CONCURRENCY','LOGIN_LOCK_MINUTES','LOGIN_MAX_ATTEMPTS','SECRET_KEY',
    'SESSION_ABSOLUTE_HOURS','SESSION_IDLE_MINUTES','TWELVE_DATA_API_KEY',
    'UVICORN_TIMEOUT_WORKER_HEALTHCHECK','WEB_CONCURRENCY')
  $notify = @('ANTHROPIC_API_KEY','IPRM_AI_DAILY_LIMIT','IPRM_AI_MODEL','IPRM_AI_PROVIDER',
    'IPRM_SMTP_FROM','IPRM_SMTP_URL')
  $envKeys = @{
    postgres = @('POSTGRES_DB','POSTGRES_USER','POSTGRES_PASSWORD')
    migrate = $baseEnv; maintenance = $baseEnv
    backend = $baseEnv + $notify + @('IPRM_FEED_STALE_SECONDS','IPRM_GOOGLE_CLIENT_ID',
      'IPRM_GOOGLE_CLIENT_SECRET','IPRM_PUBLIC_BASE_URL')
    worker = $baseEnv + $notify + @('WORKER_REPORT_INTERVAL')
    feed = @('DATABASE_URL','SECRET_KEY','IPRM_FEED_FUTURES_REST','IPRM_FEED_FUTURES_WS',
      'IPRM_FEED_MODE','IPRM_FEED_SPOT_REST','IPRM_FEED_SPOT_WS','IPRM_FEED_STALE_SECONDS',
      'IPRM_SMTP_FROM','IPRM_SMTP_PASSWORD','IPRM_SMTP_STARTTLS','IPRM_SMTP_URL','IPRM_SMTP_USER')
    edge = @('EDGE_HSTS_MAX_AGE','EDGE_HTTPS_PORT'); frontend = @(); mailpit = @()
  }
  $values = @{
    POSTGRES_DB = 'iprm'; POSTGRES_USER = 'iprm'; POSTGRES_PASSWORD = $secrets.POSTGRES_PASSWORD
    SECRET_KEY = $secrets.SECRET_KEY
    DATABASE_URL = ('postgresql+psycopg://iprm:{0}@postgres:5432/iprm' -f $secrets.POSTGRES_PASSWORD)
    ALLOWED_ORIGINS = 'https://localhost:19492'; COOKIE_SECURE = 'true'
    FORWARDED_ALLOW_IPS = '10.88.0.0/24'; LOGIN_HASH_CONCURRENCY = '1'
    LOGIN_LOCK_MINUTES = '15'; LOGIN_MAX_ATTEMPTS = '5'; SESSION_ABSOLUTE_HOURS = '168'
    SESSION_IDLE_MINUTES = '30'; TWELVE_DATA_API_KEY = ''
    UVICORN_TIMEOUT_WORKER_HEALTHCHECK = '30'; WEB_CONCURRENCY = '2'
    ANTHROPIC_API_KEY = ''; IPRM_AI_DAILY_LIMIT = '20'; IPRM_AI_MODEL = 'claude-opus-5-5'
    IPRM_AI_PROVIDER = 'stub'; IPRM_SMTP_FROM = 'iprm-demo@localhost'
    IPRM_SMTP_URL = 'smtp://mailpit:1025'; IPRM_SMTP_USER = ''; IPRM_SMTP_PASSWORD = ''
    IPRM_SMTP_STARTTLS = 'false'; IPRM_GOOGLE_CLIENT_ID = ''; IPRM_GOOGLE_CLIENT_SECRET = ''
    IPRM_PUBLIC_BASE_URL = 'https://localhost:19492'; IPRM_FEED_STALE_SECONDS = '15'
    IPRM_FEED_MODE = 'simulated'; IPRM_FEED_SPOT_WS = 'ws://127.0.0.1:1'
    IPRM_FEED_FUTURES_WS = 'ws://127.0.0.1:1'; IPRM_FEED_SPOT_REST = 'http://127.0.0.1:1'
    IPRM_FEED_FUTURES_REST = 'http://127.0.0.1:1'; WORKER_REPORT_INTERVAL = '10'
    EDGE_HSTS_MAX_AGE = '0'; EDGE_HTTPS_PORT = '19492'
  }
  $repoDir = Split-Path -Parent $DeployDir
  foreach ($name in $names) {
    $svc = $Config.services.$name
    Assert-F12Keys $svc @('deploy','restart','command','entrypoint','environment','image','networks',
      'volumes','build','depends_on','healthcheck','ports','pull_policy') "service $name" -AllowSubset
    if ($null -ne $svc.entrypoint) { throw "Entrypoint ngoài phạm vi tại $name" }
    if ($null -ne $svc.command) {
      if ($svc.command -isnot [string] -and
          ($svc.command -isnot [array] -or @($svc.command | Where-Object { $_ -isnot [string] }).Count -gt 0)) {
        throw "Command sai kiểu tại $name"
      }
    }
    if ($null -ne $svc.healthcheck) {
      Assert-F12Keys $svc.healthcheck @('test','interval','timeout','retries','start_period','start_interval','disable') "healthcheck $name" -AllowSubset
      if ($null -eq $svc.healthcheck.test) { throw "Healthcheck thiếu test tại $name" }
      if ($svc.healthcheck.test -isnot [string] -and
          ($svc.healthcheck.test -isnot [array] -or @($svc.healthcheck.test | Where-Object { $_ -isnot [string] }).Count -gt 0)) {
        throw "Healthcheck test sai kiểu tại $name"
      }
    }
    $image = 'iprm-v3-backend:local'
    if ($name -eq 'frontend') { $image = 'iprm-v3-frontend:local' }
    if ($name -eq 'edge') { $image = 'iprm-v3-edge:local' }
    if ($name -eq 'postgres') { $image = 'postgres:17' }
    if ($name -eq 'mailpit') { $image = 'axllent/mailpit:v1.34.1' }
    if ($svc.image -isnot [string] -or $svc.image -cne $image) { throw "Image sai tại $name" }
    if ($name -in @('postgres','mailpit')) {
      if ($null -ne $svc.build) { throw "Build ngoài phạm vi tại $name" }
    } else {
      $buildKeys = @('context','dockerfile')
      if ($name -eq 'frontend') { $buildKeys += 'args' }
      Assert-F12Keys $svc.build $buildKeys "build $name"
      $context = Join-Path $repoDir 'backend'
      if ($name -eq 'frontend') { $context = Join-Path $repoDir 'frontend' }
      if ($name -eq 'edge') { $context = Join-Path $DeployDir 'nginx' }
      if ($svc.build.context -isnot [string] -or -not [IO.Path]::IsPathRooted($svc.build.context) -or
          [IO.Path]::GetFullPath($svc.build.context) -ine [IO.Path]::GetFullPath($context) -or
          $svc.build.dockerfile -isnot [string] -or $svc.build.dockerfile -cne 'Dockerfile') { throw "Build context sai tại $name" }
      if ($name -eq 'frontend') {
        Assert-F12Keys $svc.build.args @('VITE_UI','VITE_UI_V2') 'build args frontend'
        if ($svc.build.args.VITE_UI -isnot [string] -or $svc.build.args.VITE_UI_V2 -isnot [string] -or $svc.build.args.VITE_UI -cne 'v3' -or $svc.build.args.VITE_UI_V2 -cne '') {
          throw 'Build args frontend sai'
        }
      }
    }
    if ($name -eq 'feed') {
      if ($svc.pull_policy -isnot [string] -or $svc.pull_policy -cne 'build') { throw 'Pull policy feed sai' }
    } elseif ($null -ne $svc.pull_policy) { throw "Pull policy ngoài phạm vi tại $name" }
    Assert-F12Keys $svc.networks $nets[$name] "network service $name"
    foreach ($network in $nets[$name]) {
      $options = $svc.networks.$network
      if ($null -ne $options) { Assert-F12Keys $options @() "network options $name" }
    }
    Assert-F12Keys $svc.environment $envKeys[$name] "environment $name"
    foreach ($key in $envKeys[$name]) {
      $value = $svc.environment.$key
      if (-not $values.ContainsKey($key) -or $value -isnot [string] -or $value -cne $values[$key]) {
        throw "Environment bị chặn tại $name / $key"
      }
    }
    $actualMounts = @()
    if ($null -ne $svc.volumes) {
      if ($svc.volumes -isnot [array]) { throw "Mount sai kiểu tại $name" }
      $actualMounts = @($svc.volumes)
    }
    if ($mounts.ContainsKey($name)) {
      if ($actualMounts.Count -ne 1) { throw "Số mount sai tại $name" }
      $mount = $actualMounts[0]
      Assert-F12Keys $mount @('type','source','target','read_only','volume') "mount $name" -AllowSubset
      if ($mount.type -isnot [string] -or $mount.source -isnot [string] -or
          $mount.target -isnot [string] -or
          ($null -ne $mount.read_only -and $mount.read_only -isnot [bool]) -or
          $mount.type -cne 'volume' -or $mount.source -cne $mounts[$name][0] -or
          $mount.target -cne $mounts[$name][1] -or
          (($mount.read_only -eq $true) -ne ($mounts[$name][2] -eq 'ro'))) {
        throw "Mount sai tại $name"
      }
      if ($null -ne $mount.volume) { Assert-F12Keys $mount.volume @() "volume options $name" }
    } elseif ($actualMounts.Count -ne 0) { throw "Mount ngoài phạm vi tại $name" }
    $ports = @()
    if ($null -ne $svc.ports) {
      if ($svc.ports -isnot [array]) { throw "Port sai kiểu tại $name" }
      $ports = @($svc.ports)
    }
    $wanted = @()
    if ($name -eq 'edge') { $wanted = @('80:19491','443:19492') }
    if ($name -eq 'mailpit') { $wanted = @('8025:19493') }
    $actual = @()
    foreach ($port in $ports) {
      Assert-F12Keys $port @('host_ip','target','published','protocol','mode') "port $name" -AllowSubset
      if ($port.host_ip -isnot [string] -or $port.protocol -isnot [string] -or
          $port.published -isnot [string] -or
          ($port.target -isnot [int] -and $port.target -isnot [long]) -or
          $port.host_ip -cne '127.0.0.1' -or $port.protocol -cne 'tcp' -or
          ($null -ne $port.mode -and ($port.mode -isnot [string] -or $port.mode -cne 'ingress'))) { throw "Port sai tại $name" }
      $actual += ("{0}:{1}" -f $port.target, $port.published)
    }
    if ($actual.Count -ne $wanted.Count -or @($actual | Where-Object { $_ -notin $wanted }).Count -gt 0 -or
        @($actual | Select-Object -Unique).Count -ne $actual.Count) { throw "Port sai tại $name" }
    if ($null -ne $svc.depends_on) {
      foreach ($dep in $svc.depends_on.PSObject.Properties) {
        if ($dep.Name -notin $names) { throw "Dependency ngoài phạm vi tại $name" }
        Assert-F12Keys $dep.Value @('condition','required','restart') "dependency $name" -AllowSubset
      }
    }
    if ($null -ne $svc.deploy) {
      Assert-F12Keys $svc.deploy @('resources','placement') "deploy $name" -AllowSubset
      if ($null -ne $svc.deploy.placement) { Assert-F12Keys $svc.deploy.placement @() "placement $name" }
      Assert-F12Keys $svc.deploy.resources @('limits') "resources $name"
      Assert-F12Keys $svc.deploy.resources.limits @('cpus','memory') "limits $name"
    }
  }
}

function Get-F12ComposeArgs([string]$DeployDir, [string]$EnvFile) {
  Assert-F12AbsolutePath $DeployDir 'thư mục deploy'
  Assert-F12AbsolutePath $EnvFile 'tệp env'
  $dir = [IO.Path]::GetFullPath($DeployDir)
  $argsList = @('--project-directory',$dir,'-p','iprm-f12-demo','--env-file',[IO.Path]::GetFullPath($EnvFile))
  foreach ($file in @('compose.yaml','compose.mail.yaml','compose.v3.yaml','compose.v3.mail.yaml')) {
    $argsList += @('-f',(Join-Path $dir $file))
  }
  return ,$argsList
}

function Assert-F12NoInheritedComposeEnv {
  foreach ($name in @('COMPOSE_FILE','COMPOSE_PROJECT_NAME','COMPOSE_PROFILES','COMPOSE_ENV_FILES','COMPOSE_PATH_SEPARATOR')) {
    $val = [Environment]::GetEnvironmentVariable($name)
    if (-not [string]::IsNullOrEmpty($val)) {
      throw "Biến môi trường Compose kế thừa bị chặn: $name"
    }
  }
}

function Assert-F12Checkout([string]$DeployDir) {
  Assert-F12AbsolutePath $DeployDir 'thư mục deploy'
  $repo = Split-Path -Parent ([IO.Path]::GetFullPath($DeployDir))
  $head = @(git -C $repo rev-parse HEAD 2>$null)
  if ($LASTEXITCODE -ne 0 -or $head.Count -ne 1 -or $head[0] -cne $F12Product) {
    throw 'Checkout thử sai SHA'
  }
  $status = @(git -C $repo status --porcelain --untracked-files=all 2>$null)
  if ($LASTEXITCODE -ne 0 -or $status.Count -ne 0) { throw 'Checkout thử có thay đổi' }
}

function Assert-F12ComposeSources([string]$DeployDir, [string[]]$ComposeArgs) {
  Assert-F12NoInheritedComposeEnv
  Assert-F12AbsolutePath $DeployDir 'thư mục deploy'
  $deployFull = [IO.Path]::GetFullPath($DeployDir)
  $wantEnv = [IO.Path]::GetFullPath((Join-Path $deployFull '.env'))
  $files = @()
  for ($i = 0; $i -lt $ComposeArgs.Count; $i++) {
    $tok = $ComposeArgs[$i]
    if ($tok -ceq '-f' -or $tok -ceq '--file') {
      if ($i + 1 -ge $ComposeArgs.Count -or [string]::IsNullOrWhiteSpace($ComposeArgs[$i + 1])) {
        throw "Thiếu giá trị sau $tok"
      }
      $files += $ComposeArgs[$i + 1]
      $i++
    } elseif ($tok -cmatch '^--file=(.*)$') {
      if ([string]::IsNullOrWhiteSpace($Matches[1])) { throw 'Thiếu giá trị sau --file=' }
      $files += $Matches[1]
    } elseif ($tok -cmatch '^-f(.+)$') {
      $files += $Matches[1]
    } elseif ($tok -ceq '-p' -or $tok -ceq '--project-name') {
      if ($i + 1 -ge $ComposeArgs.Count -or $ComposeArgs[$i + 1] -cne 'iprm-f12-demo') {
        throw 'Tên project Compose ngoài phạm vi'
      }
      $i++
    } elseif ($tok -cmatch '^--project-name=(.*)$') {
      if ($Matches[1] -cne 'iprm-f12-demo') { throw 'Tên project Compose ngoài phạm vi' }
    } elseif ($tok -ceq '--project-directory') {
      if ($i + 1 -ge $ComposeArgs.Count) { throw 'Thiếu giá trị sau --project-directory' }
      Assert-F12AbsolutePath $ComposeArgs[$i + 1] 'project-directory'
      if ([IO.Path]::GetFullPath($ComposeArgs[$i + 1]) -ine $deployFull) {
        throw 'Thư mục project Compose ngoài phạm vi'
      }
      $i++
    } elseif ($tok -cmatch '^--project-directory=(.*)$') {
      Assert-F12AbsolutePath $Matches[1] 'project-directory'
      if ([IO.Path]::GetFullPath($Matches[1]) -ine $deployFull) {
        throw 'Thư mục project Compose ngoài phạm vi'
      }
    } elseif ($tok -ceq '--env-file') {
      if ($i + 1 -ge $ComposeArgs.Count) { throw 'Thiếu giá trị sau --env-file' }
      Assert-F12AbsolutePath $ComposeArgs[$i + 1] 'env-file'
      if ([IO.Path]::GetFullPath($ComposeArgs[$i + 1]) -ine $wantEnv) {
        throw 'Tệp env Compose ngoài phạm vi'
      }
      $i++
    } elseif ($tok -cmatch '^--env-file=(.*)$') {
      Assert-F12AbsolutePath $Matches[1] 'env-file'
      if ([IO.Path]::GetFullPath($Matches[1]) -ine $wantEnv) {
        throw 'Tệp env Compose ngoài phạm vi'
      }
    } else {
      throw "Cờ Compose không được phép: $tok"
    }
  }
  $expected = @('compose.yaml','compose.mail.yaml','compose.v3.yaml','compose.v3.mail.yaml')
  if ($files.Count -ne $expected.Count) { throw 'Số nguồn Compose khác bốn tệp ghim' }
  for ($i = 0; $i -lt $expected.Count; $i++) {
    Assert-F12AbsolutePath $files[$i] 'nguồn Compose'
    $want = [IO.Path]::GetFullPath((Join-Path $deployFull $expected[$i]))
    if ([IO.Path]::GetFullPath($files[$i]) -ine $want) { throw 'Nguồn Compose ngoài bốn tệp ghim' }
  }
}

function Assert-F12Compose([string]$Context, [string]$DeployDir, [string]$EnvFile) {
  Assert-F12NoInheritedComposeEnv
  Set-F12Environment
  Assert-F12Checkout $DeployDir
  Assert-F12AbsolutePath $EnvFile 'tệp env'
  $expectedEnv = [IO.Path]::GetFullPath((Join-Path $DeployDir '.env'))
  $actualEnv = [IO.Path]::GetFullPath($EnvFile)
  if ($actualEnv -ine $expectedEnv -or -not (Test-Path -LiteralPath $actualEnv -PathType Leaf)) {
    throw 'Tệp env phải thuộc checkout thử'
  }
  $envItem = Get-Item -LiteralPath $actualEnv -ErrorAction Stop
  if (($envItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    throw 'Tệp env thử là liên kết'
  }
  $null = Read-F12EnvFile $EnvFile
  $composeArgs = Get-F12ComposeArgs $DeployDir $EnvFile
  Assert-F12ComposeSources $DeployDir $composeArgs
  try {
    $raw = @(Get-F12DockerOutput $Context (@('compose') + $composeArgs + @('config','--format','json')))
    $config = ($raw -join "`n") | ConvertFrom-Json -ErrorAction Stop
  } catch { throw 'Không đọc được Compose hợp nhất' }
  Assert-F12Config $config $DeployDir $EnvFile
}

function Assert-F12Preflight([string]$Context, [string]$ProtectedDaemonId, [string]$EvidencePath,
                             [string]$EvidenceSha256, [ValidateSet('Build','Up')][string]$Phase,
                             $BuiltImages, [string]$RepoRoot, [string]$DaemonWslDistro,
                             [ValidateSet('Strict','IprmF12WslException')][string]$IsolationMode = 'Strict') {
  if ($IsolationMode -eq 'IprmF12WslException') {
    if ($Context -ieq $F12ApprovedException.ProtectedContext) {
      throw 'Không áp dụng ngoại lệ cho context Docker Desktop'
    }
    if ($DaemonWslDistro -cne $F12ApprovedException.WslDistro) {
      throw 'Distro WSL không khớp ngoại lệ iprm-f12'
    }
  }
  $daemon = Get-F12Daemon $Context
  if ([string]::IsNullOrWhiteSpace($ProtectedDaemonId) -or $ProtectedDaemonId -like '<*' -or
      $daemon.Id -eq $ProtectedDaemonId) { throw 'ID daemon được bảo vệ thiếu hoặc trùng' }
  if ($IsolationMode -eq 'IprmF12WslException') {
    if ($ProtectedDaemonId -cne $F12ApprovedException.ProtectedDaemonId -or
        $daemon.Endpoint -cne $F12ApprovedException.Endpoint -or
        $daemon.Endpoint -match '^npipe://' -or
        $daemon.Endpoint -match 'dockerDesktopLinuxEngine' -or
        $daemon.Id -cne $F12ApprovedException.DaemonId -or
        $daemon.Id -eq $F12ApprovedException.ProtectedDaemonId -or
        $daemon.Root -cne $F12ApprovedException.DockerRoot -or
        $daemon.Root -ceq $F12ApprovedException.ProtectedDockerRoot) {
      throw 'Daemon thực tế không khớp ngoại lệ iprm-f12 hoặc trùng Docker Desktop'
    }
  }
  if ($daemon.Endpoint -match '^unix://' -and [string]::IsNullOrWhiteSpace($DaemonWslDistro)) {
    throw 'Daemon dùng Unix socket: cần chỉ rõ distro WSL để kiểm listener'
  }
  $executorGuid = Get-F12ExecutorGuid
  $proof = Read-F12Isolation $EvidencePath $EvidenceSha256 $daemon $Context $executorGuid $ProtectedDaemonId $RepoRoot $IsolationMode $DaemonWslDistro
  if ($IsolationMode -eq 'IprmF12WslException') {
    $null = Assert-F12VhdxState $proof.vhdxPath $proof.protectedVhdxPath $Phase
  }
  $networks = @(Get-F12Networks $Context)
  $routes = @(Get-F12ExecutorRoutes)
  $wslRoutes = @(Get-F12WslRoutes $DaemonWslDistro)
  $wslListeners = @(Get-F12WslListeners $DaemonWslDistro)
  $allDaemonRoutes = @($proof.daemonRoutes) + @($wslRoutes)
  Assert-F12NetworkSafety $networks $routes $allDaemonRoutes
  $containers = @(Get-F12DockerOutput $Context @('ps','-aq'))
  $volumes = @(Get-F12DockerOutput $Context @('volume','ls','-q'))
  if ($containers.Count -ne 0 -or $volumes.Count -ne 0) { throw 'Daemon thử có container hoặc volume' }
  if (@($networks | Where-Object { $_.Name -notin @('bridge','host','none') }).Count -gt 0) {
    throw 'Daemon thử có mạng custom'
  }
  $images = @(Get-F12DockerOutput $Context @('image','ls','--format','{{.Repository}}:{{.Tag}}'))
  $v3 = @($images | Where-Object { $_ -match '^iprm-v3-' })
  if ($Phase -eq 'Build' -and $v3.Count -gt 0) { throw 'Daemon thử đã có tag V3' }
  if ($Phase -eq 'Up') {
    $expected = @('iprm-v3-backend:local','iprm-v3-frontend:local','iprm-v3-edge:local')
    if ($null -eq $BuiltImages -or $BuiltImages.Count -ne 3 -or $v3.Count -ne 3 -or
        @($v3 | Where-Object { $_ -notin $expected }).Count -gt 0 -or
        @($v3 | Select-Object -Unique).Count -ne 3) { throw 'Thiếu inventory image sau build' }
    foreach ($tag in $expected) {
      $id = @(Get-F12DockerOutput $Context @('image','inspect','--format','{{.Id}}',$tag))
      if ($id.Count -ne 1 -or $id[0] -cne $BuiltImages[$tag]) { throw "Image đã đổi tại $tag" }
    }
  }
  try { $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop) }
  catch { throw 'Không đọc được listener máy thử' }
  if ($listeners.Count -eq 0) { throw 'Danh sách listener rỗng' }
  $listenerPorts = @($listeners | ForEach-Object { [int]$_.LocalPort }) +
    @($wslListeners | ForEach-Object { [int]$_.Port })
  foreach ($port in 19491,19492,19493) {
    if ($listenerPorts -contains $port) {
      throw "Cổng thử đã được dùng $port"
    }
  }
  return $daemon.Id
}

function Get-F12BuiltImages([string]$Context) {
  $result = @{}
  foreach ($tag in @('iprm-v3-backend:local','iprm-v3-frontend:local','iprm-v3-edge:local')) {
    $id = @(Get-F12DockerOutput $Context @('image','inspect','--format','{{.Id}}',$tag))
    if ($id.Count -ne 1 -or $id[0] -notmatch '^sha256:[0-9a-f]{64}$') { throw "Thiếu image ID tại $tag" }
    $result[$tag] = $id[0]
  }
  return $result
}
~~~

Khối dựng dùng context và bằng chứng đã xác minh. Thay các giá trị giữ chỗ qua kênh vận hành. Clone mới từ SHA sản phẩm, tạo env riêng và kiểm Compose hợp nhất cùng inventory trước build.

~~~powershell
$testContext = '<context-daemon-thu-rieng>'
$protectedDaemonId = '<ID-daemon-website>'
$evidencePath = '<duong-dan-tuyet-doi-tep-bang-chung>'
$evidenceSha256 = '<sha256-qua-kenh-van-hanh>'
# Chọn 'Strict' (máy/storage độc lập) hoặc 'IprmF12WslException' (ngoại lệ iprm-f12 đã duyệt).
$isolationMode = 'Strict'
# Đặt tên distro WSL nếu daemon thử chạy trong WSL ('iprm-f12' với ngoại lệ đã duyệt); rỗng khi không ở WSL.
$daemonWslDistro = ''
Assert-F12NoInheritedComposeEnv
foreach ($value in @($testContext,$protectedDaemonId,$evidencePath,$evidenceSha256)) {
  if ([string]::IsNullOrWhiteSpace($value) -or $value -like '<*') { throw 'Thiếu thông tin xác minh' }
}
Set-F12Environment
git clone --no-checkout https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git iprm-v3-clean
if ($LASTEXITCODE -ne 0) { throw 'Clone thất bại' }
Set-Location iprm-v3-clean
git checkout --detach $F12Product
if ($LASTEXITCODE -ne 0) { throw 'Checkout thất bại' }
$deployDir = (Resolve-Path -LiteralPath 'deploy').Path
$repoRoot = Split-Path -Parent $deployDir
Set-Location $deployDir
.\gen-secrets.ps1
if ($LASTEXITCODE -ne 0) { throw 'Tạo bí mật thử thất bại' }
$envFile = (Resolve-Path -LiteralPath '.env').Path
$composeArgs = Get-F12ComposeArgs $deployDir $envFile
Assert-F12Compose $testContext $deployDir $envFile
$composeArgs = Get-F12ComposeArgs $deployDir $envFile
$buildDaemonId = Assert-F12Preflight $testContext $protectedDaemonId $evidencePath $evidenceSha256 Build $null $repoRoot $daemonWslDistro $isolationMode
& docker --context $testContext compose @composeArgs build
if ($LASTEXITCODE -ne 0) { throw 'Build thất bại' }
$builtImages = Get-F12BuiltImages $testContext
~~~

Trước khối up, đối chiếu lại bằng chứng route. Nếu snapshot quá 15 phút, lấy bản và hash mới qua kênh vận hành rồi cập nhật `$evidencePath` và `$evidenceSha256` trong phiên hiện tại. Nếu guard dừng, giữ nguyên trạng thái để kiểm nguyên nhân. Không chạy lại build trên tag đã có. Khối sau kiểm lại cấu hình, daemon, route, storage, dung lượng, inventory, cổng và ID image trước up.

~~~powershell
Assert-F12Compose $testContext $deployDir $envFile
$composeArgs = Get-F12ComposeArgs $deployDir $envFile
$upDaemonId = Assert-F12Preflight $testContext $protectedDaemonId $evidencePath $evidenceSha256 Up $builtImages $repoRoot $daemonWslDistro $isolationMode
if ($upDaemonId -cne $buildDaemonId) { throw 'Daemon đã đổi sau build' }
& docker --context $testContext compose @composeArgs up -d --wait --no-build
if ($LASTEXITCODE -ne 0) { throw 'Khởi động thất bại' }
~~~

Chỉ truy cập `https://localhost:19492` và Mailpit `http://127.0.0.1:19493` trên máy thử đã xác minh. Chứng chỉ tự ký có thể chưa được tin cậy. Kiểm DB đích và quyền trước mọi thao tác seed. Feed mô phỏng phải có nhãn rõ. Không in đầu ra `compose config` vì có mật khẩu DB và khóa phiên. Sau thử chỉ dừng đúng project đã xác minh, giữ tài nguyên ngoài project. Nếu cần dọn volume thử, xác minh quyền sở hữu và dữ liệu trước khi xóa.

Với đúng bốn tệp, biến shell hoặc env-file có thể làm đổi IPAM API, cổng, URL/origin, SMTP, khóa và các giá trị môi trường khác nếu được nội suy. Quy trình làm sạch shell, chỉ nhận hai khóa sinh mới và kiểm lại cấu hình hiệu lực. Tên image, build context, định nghĩa volume và các mạng trong bộ bốn tệp được ghim bằng Git. Guard đối chiếu cả các trường này, mount và đích DB.

Override YAML bổ sung hoặc JSON bị sửa là đầu vào kiểm phòng vệ ngoài quy trình bốn tệp. Kiểm ngoại tuyến dùng Compose v5.7.0. Khi phiên bản khác chuẩn hóa cấu hình khác dạng được ghim, guard dừng để đối chiếu. Các ca đổi image/build, subnet, volume hoặc tài nguyên external qua override phải bị chặn. Ghi riêng kết quả của hai nhóm khi kiểm QA.

Lựa chọn cho `command` và `healthcheck.test`: guard **ràng buộc nguồn** bằng cách chỉ chấp nhận đúng bốn tệp Compose đã ghim (kiểm đủ `-f`, `-f<giá-trị>`, `--file`, `--file=`, và từ chối cờ ngoài phạm vi), từ chối biến `COMPOSE_FILE`/`COMPOSE_PROJECT_NAME`/`COMPOSE_PROFILES`/`COMPOSE_ENV_FILES`/`COMPOSE_PATH_SEPARATOR` kế thừa trước `Set-F12Environment`, và kiểm kiểu của `command` cùng các khóa/kiểu của `healthcheck.test`; guard không chép lại từng giá trị runtime để so. Nội dung chính xác của bốn tệp được ghim bằng SHA checkout và trạng thái sạch, nên override ngoài bốn tệp không vào được luồng README. Giới hạn: nếu gọi `Assert-F12Config` trực tiếp với JSON đã sửa, hoặc sửa chính bốn tệp/hàm guard, phép kiểm này không chứng minh nguồn gốc; đó là đầu vào ngoài luồng và ngoài mô hình mối đe dọa đã công bố.

Theo dõi dung lượng trong lượt dựng sạch với `iprm-f12`: vì `C:\iprm-f12\wsl\ext4.vhdx` là đĩa động chưa có quota cứng 20 GB, chạy kiểm read-only định kỳ 30–60 giây ở một cửa sổ PowerShell riêng (`Get-Volume -DriveLetter C` và kích thước `C:\iprm-f12\wsl\ext4.vhdx`). Nếu dung lượng trống ổ `C:` tụt dưới `20 GiB` (`$F12DiskStopMinGiB`), dừng build/up ngay và giữ nguyên trạng thái để đối chiếu; **không** tự động resize, compact, di chuyển hay xóa VHDX.

Nếu container healthy nhưng hiện V2, kiểm overlay V3 và build args `VITE_UI=v3`, `VITE_UI_V2` rỗng, rồi đối chiếu entry JS và DOM. Xem [demo](docs/v3/kich-ban-demo.md), [ERD](docs/v3/erd-v3.md), [khôi phục](docs/v3/van-hanh-va-khoi-phuc.md) và [staging](docs/v3/trien-khai.md).

### Chạy guard với daemon trong WSL `iprm-f12` và overlay subnet cho lượt thử

Với ngoại lệ `IprmF12WslException`, `docker --context` trên Windows **không** kết nối được `unix:///var/run/docker.sock` bên trong WSL (context tự tạo báo `Cannot connect to the Docker daemon`, đã kiểm). Guard phải gọi Docker **bên trong đúng distro**, ví dụ `wsl.exe -d iprm-f12 -e docker ...`, và chuyển `C:\...` sang `/mnt/c/...` cho các tham số `-f`, `--file=`, `--env-file`, `--project-directory`. Adapter kèm guard đã điều chỉnh dải subnet nằm ở `deploy/qa/f12/` (`preflight.ps1`, `guard-f12.ps1`). Biến môi trường phiên phải được truyền tường minh vào tiến trình WSL (`env IPRM_...`); WSL không kế thừa biến Windows tùy ý. **Không** mở Docker API qua TCP.

Trước khi chạy, xác minh trong distro: daemon ID `8190974b-ab7b-486c-af24-c81dfd1895d3`, root `/var/lib/docker-f12`, endpoint `unix:///var/run/docker.sock`, distro `iprm-f12`, VHDX `C:\iprm-f12\wsl\ext4.vhdx`; đối chiếu tách khỏi Docker Desktop `63e8405b-9714-47cc-b03b-a2c662fe878b` / `/var/lib/docker` / `npipe:////./pipe/dockerDesktopLinuxEngine`. Nếu không xác minh được thì dừng.

Overlay `deploy/qa/f12/compose.f12-overlay.yaml` (SHA-256 `e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68`) chỉ đổi `ipam.config` của ba mạng sang `10.200.0.0/24`, `10.200.1.0/24`, `10.200.2.0/24`; đặt `IPRM_API_SUBNET=10.200.0.0/24` và `FORWARDED_ALLOW_IPS=10.200.0.0/24` để backend tin đúng dải. Lý do: `10.98.1.0/24` và `10.98.2.0/24` đang bị `iprm-v3_iprm_data`/`iprm-v3_iprm_web` trên Docker Desktop dùng và localhost dùng chung. **Không** đổi subnet mặc định trong `compose.yaml`/`compose.v3.yaml` hay network của stack hiện hữu; khi dùng overlay, guard được cấu hình kỳ vọng đúng ba dải của overlay (bản `guard-f12.ps1` chỉ thay ba literal subnet, giữ nguyên mọi kiểm proof/TTL/Compose/listener/secret/dung lượng).

Khác biệt cấu hình runtime của lượt thử: project `iprm-f12-demo`, cổng `19491`/`19492`/`19493`, URL `https://localhost:19492`, Mailpit `http://127.0.0.1:19493`, DB/volume riêng trong `iprm-f12`. Không dùng cho `9443`/`8443`.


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
| `IPRM_SMTP_URL` | trống (không gửi email) | Ví dụ `smtp://host:1025` hoặc `smtp://sandbox.smtp.mailtrap.io:587`. Chỉ backend, worker (và feed v3) đọc. Thông báo trong ứng dụng vẫn được ghi. |
| `IPRM_SMTP_FROM` | `iprm-demo@localhost` | Địa chỉ gửi. |
| `IPRM_SMTP_USER` | trống | Tên đăng nhập SMTP (chỉ dùng cùng `IPRM_SMTP_PASSWORD` và `IPRM_SMTP_STARTTLS=true`). |
| `IPRM_SMTP_PASSWORD` | trống | Mật khẩu SMTP (chỉ đọc từ môi trường/tệp bí mật ngoài Git, không ghi log). |
| `IPRM_SMTP_STARTTLS` | `false` | Bật STARTTLS trước khi xác thực AUTH (`true` cho SMTP cổng 587 có đăng nhập). |

Không đưa tên người dùng hoặc mật khẩu vào `IPRM_SMTP_URL` và **không dùng AUTH khi chưa bật `IPRM_SMTP_STARTTLS=true`** (mailer từ chối gửi thông tin xác thực qua kết nối chưa mã hóa). Khi bật `compose.mail.yaml`, `IPRM_SMTP_URL` mặc định là `smtp://mailpit:1025` (không xác thực); đặt biến này trong `.env` để ghi đè.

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

- **SMTP xác thực bắt buộc STARTTLS.** Không đưa tên người dùng hoặc mật khẩu vào `IPRM_SMTP_URL`; dùng `IPRM_SMTP_USER`, `IPRM_SMTP_PASSWORD` và đặt `IPRM_SMTP_STARTTLS=true` (không dùng AUTH khi chưa có STARTTLS).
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
