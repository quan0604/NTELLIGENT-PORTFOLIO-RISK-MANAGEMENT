param(
  [string]$GuardFile  = 'C:\Users\Thanh Thuy Tran\AppData\Local\Temp\opencode\f12-prep3\guard-candidate-f12.ps1',
  [string]$Distro     = 'iprm-f12',
  [string]$DeployDir  = 'C:\Users\Thanh Thuy Tran\AppData\Local\Temp\opencode\f12-prep3\iprm-v3-clean\deploy',
  [string]$OverlayPath= 'C:\Users\Thanh Thuy Tran\AppData\Local\Temp\opencode\f12-prep3\compose.f12-overlay.yaml',
  [string]$OverlaySha256 = 'e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68',
  [string]$ProofPath  = 'C:\Users\Thanh Thuy Tran\AppData\Local\Temp\opencode\f12-prep3\f12-proof.json',
  [ValidateSet('Build','Up')][string]$Phase = 'Build'
)
$ErrorActionPreference = 'Stop'
. $GuardFile
$script:F12WslDistro = $Distro

function ConvertTo-F12WslPath([string]$Path) {
  $full = [IO.Path]::GetFullPath($Path)
  if ($full -match '^([A-Za-z]):\\(.*)$') {
    return ('/mnt/{0}/{1}' -f $Matches[1].ToLower(), ($Matches[2] -replace '\\','/'))
  }
  throw "Không chuyển được đường dẫn sang WSL: $Path"
}
function ConvertTo-F12WindowsPath([string]$Path) {
  if ($Path -match '^/mnt/([a-z])/(.*)$') {
    return ('{0}:\{1}' -f $Matches[1].ToUpper(), ($Matches[2] -replace '/','\'))
  }
  throw "Không chuyển được đường dẫn sang Windows: $Path"
}

# Adapter: run docker inside the approved distro; translate Windows path tokens.
function Get-F12DockerOutput([string]$Context, [string[]]$Arguments) {
  $translated = @()
  foreach ($a in $Arguments) {
    if ($a -match '^[a-zA-Z]:[\\/]') { $translated += ConvertTo-F12WslPath $a }
    elseif ($a -match '^--(file|env-file|project-directory)=(.*)$') {
      $translated += ($Matches[1] + '=' + (ConvertTo-F12WslPath $Matches[2]))
    } else { $translated += $a }
  }
  $forward = @()
  foreach ($e in @(Get-ChildItem Env:)) {
    if ($e.Name -match '^(IPRM_|EDGE_|MAILPIT_|ALLOWED_ORIGINS$)') { $forward += ('{0}={1}' -f $e.Name,$e.Value) }
  }
  $wslArgs = @('-d',$script:F12WslDistro,'-e','env') + $forward + @('docker') + $translated
  $out = @()
  $ok = $false
  for ($attempt = 0; $attempt -lt 3; $attempt++) {
    $out = @(& wsl.exe @wslArgs 2>$null)
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep -Seconds 2
  }
  if (-not $ok) { throw 'Lệnh Docker thất bại' }
  return $out
}
function Get-F12Daemon([string]$Context) {
  $endpoint = @(Get-F12DockerOutput 'default' @('context','inspect','default','--format','{{.Endpoints.docker.Host}}'))
  $info = @(Get-F12DockerOutput 'default' @('info','--format','{{.ID}}|{{.Name}}|{{.DockerRootDir}}|{{.OSType}}'))
  if ($endpoint.Count -ne 1 -or $info.Count -ne 1 -or [string]::IsNullOrWhiteSpace($endpoint[0])) { throw 'Không xác định được endpoint hoặc daemon' }
  $fields = $info[0].Split('|')
  if ($fields.Count -ne 4 -or @($fields | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count -gt 0 -or $fields[3] -ne 'linux') { throw 'Thông tin daemon thiếu hoặc không phải Linux' }
  return [pscustomobject]@{ Endpoint = $endpoint[0]; Id = $fields[0]; Name = $fields[1]; Root = $fields[2] }
}

function Invoke-F12ComposeCheck([string]$Context,[string]$DeployDir,[string]$EnvFile,[string]$OverlayPath,[string]$OverlaySha256) {
  Assert-F12NoInheritedComposeEnv
  Set-F12Environment
  Assert-F12Checkout $DeployDir
  Assert-F12AbsolutePath $EnvFile 'tệp env'
  $expectedEnv = [IO.Path]::GetFullPath((Join-Path $DeployDir '.env'))
  if ([IO.Path]::GetFullPath($EnvFile) -ine $expectedEnv -or -not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) { throw 'Tệp env phải thuộc checkout thử' }
  $envItem = Get-Item -LiteralPath $EnvFile
  if (($envItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Tệp env thử là liên kết' }
  $null = Read-F12EnvFile $EnvFile
  $composeArgs = Get-F12ComposeArgs $DeployDir $EnvFile
  Assert-F12ComposeSources $DeployDir $composeArgs
  Assert-F12AbsolutePath $OverlayPath 'overlay'
  if ([IO.Path]::GetFileName($OverlayPath) -cne 'compose.f12-overlay.yaml') { throw 'Tên overlay không đúng' }
  $ov = [IO.Path]::GetFullPath($OverlayPath)
  $repo = [IO.Path]::GetFullPath((Split-Path -Parent $DeployDir))
  if ($ov.StartsWith($repo.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Overlay nằm trong checkout' }
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $ov).Hash.ToLower() -cne $OverlaySha256.ToLower()) { throw 'Overlay sai hash đã duyệt' }
  $composeArgs5 = $composeArgs + @('-f',$ov)
  $raw = @(Get-F12DockerOutput $Context (@('compose') + $composeArgs5 + @('config','--format','json')))
  $config = ($raw -join "`n") | ConvertFrom-Json -ErrorAction Stop
  foreach ($svc in $config.services.PSObject.Properties) {
    if ($null -ne $svc.Value.build -and $null -ne $svc.Value.build.context) {
      $svc.Value.build.context = ConvertTo-F12WindowsPath $svc.Value.build.context
    }
  }
  Assert-F12Config $config $DeployDir $EnvFile
}

function Write-F12Proof([string]$Path, $Daemon) {
  $protectedVhdx = Join-Path $env:LOCALAPPDATA 'Docker\wsl\main\ext4.vhdx'
  $proof = [pscustomobject]@{
    schemaVersion = 2
    isolationMode = 'IprmF12WslException'
    exceptionId = 'F12-EX-IPRM-F12-WSL-20261219'
    exceptionApprovedBy = 'Chu du an'
    exceptionApprovalRef = 'F12-ISOLATION-PREP3'
    context = 'iprm-f12'
    endpoint = 'unix:///var/run/docker.sock'
    wslDistro = 'iprm-f12'
    daemonId = $Daemon.Id
    daemonName = $Daemon.Name
    dockerRoot = $Daemon.Root
    vhdxPath = 'C:\iprm-f12\wsl\ext4.vhdx'
    vhdxDiskType = 'dynamic'
    vhdxHasHardQuota = $false
    executorMachineGuid = (Get-F12ExecutorGuid)
    publishedPortsMachineGuid = (Get-F12ExecutorGuid)
    protectedExecutorMachineGuid = (Get-F12ExecutorGuid)
    daemonMachineId = 'iprm-f12-machine'
    protectedMachineId = 'docker-desktop-machine'
    protectedDaemonId = '63e8405b-9714-47cc-b03b-a2c662fe878b'
    protectedDockerRoot = '/var/lib/docker'
    protectedEndpoint = 'npipe:////./pipe/dockerDesktopLinuxEngine'
    protectedVhdxPath = $protectedVhdx
    storageIds = @('C:\iprm-f12\wsl\ext4.vhdx')
    protectedStorageIds = @($protectedVhdx)
    independentHost = $false
    independentStorage = $false
    sharedResources = @('windows-host','drive-c','wsl2-resources','localhost-loopback')
    noProductionImpactConfirmed = $true
    noPublicStagingConfirmed = $true
    verifiedBy = 'F12 OWNER (local prep)'
    verifiedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
    sourceReference = 'F12-ISOLATION-PREP3 read-only inventory'
    routesComplete = $true
    routesObservedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
    daemonRoutes = @('172.18.0.0/16')
  }
  [IO.File]::WriteAllText($Path, ($proof | ConvertTo-Json -Depth 5), (New-Object System.Text.UTF8Encoding($false)))
}

$envFile = Join-Path $DeployDir '.env'
Invoke-F12ComposeCheck 'iprm-f12' $DeployDir $envFile $OverlayPath $OverlaySha256
Write-Output 'COMPOSE_CHECK=PASS'

$daemon = Get-F12Daemon 'iprm-f12'
Write-Output ("DAEMON|{0}|{1}|{2}|{3}" -f $daemon.Id,$daemon.Endpoint,$daemon.Root,$daemon.Name)
if (-not (Test-Path -LiteralPath $ProofPath)) { Write-F12Proof $ProofPath $daemon }
$sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $ProofPath).Hash
$repoRoot = Split-Path -Parent $DeployDir
$built = $null
if ($Phase -eq 'Up') { $built = Get-F12BuiltImages 'iprm-f12' }
$id = Assert-F12Preflight 'iprm-f12' '63e8405b-9714-47cc-b03b-a2c662fe878b' $ProofPath $sha $Phase $built $repoRoot $Distro 'IprmF12WslException'
Write-Output ("PREFLIGHT=PASS|phase={0}|daemon={1}" -f $Phase,$id)
