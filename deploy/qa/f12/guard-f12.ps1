$ErrorActionPreference = 'Stop'
$F12Product = '33ab6b1ff646f9c26ae8f8a019d709dca033aff3'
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
  $env:IPRM_API_SUBNET = '10.200.0.0/24'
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
  $wanted = @('10.200.0.0/24','10.200.1.0/24','10.200.2.0/24')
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
  $subnets = @{ iprm_api = '10.200.0.0/24'; iprm_data = '10.200.1.0/24'; iprm_web = '10.200.2.0/24' }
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
    FORWARDED_ALLOW_IPS = '10.200.0.0/24'; LOGIN_HASH_CONCURRENCY = '1'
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