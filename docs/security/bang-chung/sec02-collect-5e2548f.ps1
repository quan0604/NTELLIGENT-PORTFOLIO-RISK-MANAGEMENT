param(
    [Parameter(Mandatory = $true)] [ValidateSet('backend','frontend','edge')] [string] $Service,
    [Parameter(Mandatory = $true)] [string] $IndexDigest
)

$ErrorActionPreference = 'Stop'
$sha = '5e2548f6bd4433374678e32af13b7121a6430626'
if ($IndexDigest -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Invalid index digest' }
$repository = "ghcr.io/quan0604/iprm-$Service"
$reference = "$repository@$IndexDigest"
$output = Join-Path $PSScriptRoot '5e2548f'
New-Item -ItemType Directory -Force -Path $output | Out-Null

function Invoke-Sec02Command {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed with exit code $LASTEXITCODE" }
}

$indexText = Invoke-Sec02Command buildx imagetools inspect $reference --format '{{json .Manifest}}' | Out-String
$index = $indexText | ConvertFrom-Json
if ($index.digest -ne $IndexDigest) { throw 'Index digest mismatch' }
$platform = @($index.manifests | Where-Object { $_.platform.os -eq 'linux' -and $_.platform.architecture -eq 'amd64' })
if ($platform.Count -ne 1) { throw 'Expected exactly one linux/amd64 manifest' }
$attestation = @($index.manifests | Where-Object { $_.annotations.'vnd.docker.reference.digest' -eq $platform[0].digest })
if ($attestation.Count -ne 1) { throw 'Expected one build attestation' }
$platformRef = "$repository@$($platform[0].digest)"
$indexText | Set-Content -Encoding utf8NoBOM (Join-Path $output "$Service-index.json")
$provenance = Invoke-Sec02Command buildx imagetools inspect $reference --format '{{json .Provenance}}' | Out-String
if (-not ($provenance | ConvertFrom-Json).SLSA) { throw 'BuildKit SLSA provenance missing' }
$provenance | Set-Content -Encoding utf8NoBOM (Join-Path $output "$Service-buildkit-provenance.json")
Invoke-Sec02Command pull --platform linux/amd64 $reference
$revision = Invoke-Sec02Command image inspect $reference --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
if ($revision.Trim() -ne $sha) { throw 'Image revision mismatch' }

# The registry is private. Pass the existing GitHub credential only to the
# short-lived scanner processes, and check outputs before copying to the dossier.
$scratch = Join-Path $env:TEMP ("sec02-scan-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
$token = (& gh auth token).Trim()
if ($LASTEXITCODE -ne 0 -or -not $token) { throw 'GitHub credential unavailable' }
try {
    $env:SYFT_REGISTRY_AUTH_USERNAME = 'quan0604'
    $env:SYFT_REGISTRY_AUTH_PASSWORD = $token
    $env:GRYPE_REGISTRY_AUTH_USERNAME = 'quan0604'
    $env:GRYPE_REGISTRY_AUTH_PASSWORD = $token
    Invoke-Sec02Command run --rm --mount "type=bind,source=$scratch,target=/work" `
        -e SYFT_REGISTRY_AUTH_USERNAME -e SYFT_REGISTRY_AUTH_PASSWORD anchore/syft:v1.58.0 `
        scan "registry:$platformRef" --platform linux/amd64 -o "cyclonedx-json=/work/$Service-sbom.cyclonedx.json"
    $grype = Invoke-Sec02Command image inspect anchore/grype:latest --format '{{.Id}}'
    Invoke-Sec02Command run --rm --mount "type=bind,source=$scratch,target=/work" `
        --mount 'type=volume,source=grype-cache,target=/.cache/grype,readonly' `
        -e GRYPE_DB_AUTO_UPDATE=false `
        -e GRYPE_REGISTRY_AUTH_USERNAME -e GRYPE_REGISTRY_AUTH_PASSWORD $grype.Trim() `
        "registry:$platformRef" --platform linux/amd64 --scope squashed -o json --file "/work/$Service-grype.json"
    foreach ($file in @("$Service-sbom.cyclonedx.json", "$Service-grype.json")) {
        $path = Join-Path $scratch $file
        if (Select-String -LiteralPath $path -Pattern $token -SimpleMatch -Quiet) { throw 'Credential found in scanner output' }
        Copy-Item -LiteralPath $path -Destination (Join-Path $output $file) -Force
    }
} finally {
    Remove-Item Env:SYFT_REGISTRY_AUTH_USERNAME,Env:SYFT_REGISTRY_AUTH_PASSWORD,Env:GRYPE_REGISTRY_AUTH_USERNAME,Env:GRYPE_REGISTRY_AUTH_PASSWORD -ErrorAction SilentlyContinue
    $token = $null
    foreach ($file in @("$Service-sbom.cyclonedx.json", "$Service-grype.json")) {
        $path = Join-Path $scratch $file
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    }
    Remove-Item -LiteralPath $scratch
}

$record = [ordered]@{
    revision = $sha; repository = $repository; index_digest = $IndexDigest
    platform = 'linux/amd64'; platform_digest = $platform[0].digest
    attestation_digest = $attestation[0].digest; syft = '1.58.0'; grype = '0.124.0'
    sbom_sha256 = (Get-FileHash (Join-Path $output "$Service-sbom.cyclonedx.json") -Algorithm SHA256).Hash.ToLowerInvariant()
    scan_sha256 = (Get-FileHash (Join-Path $output "$Service-grype.json") -Algorithm SHA256).Hash.ToLowerInvariant()
    provenance_sha256 = (Get-FileHash (Join-Path $output "$Service-buildkit-provenance.json") -Algorithm SHA256).Hash.ToLowerInvariant()
}
$record | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8NoBOM (Join-Path $output "$Service-evidence.json")
Write-Output "COLLECTED=$Service $IndexDigest $($platform[0].digest)"
