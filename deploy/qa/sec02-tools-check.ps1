# SEC-02 self-check for security/check_exceptions.py and security/audit_gate.py.
# ASCII-only on purpose: Windows PowerShell 5.1 reads BOM-less files as ANSI.
# Run from the repo root:  pwsh -NoProfile -File deploy/qa/sec02-tools-check.ps1
param(
    [string]$Python = "backend/.venv/Scripts/python.exe"
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $Python)) { $Python = "python" }

$root = Join-Path $env:TEMP ("sec02-tools-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root | Out-Null
try {
    $pip = Join-Path $root "pip.json"
    $npm = Join-Path $root "npm.json"
    $none = Join-Path $root "none.json"
    $ok = Join-Path $root "ok.json"
    $expired = Join-Path $root "expired.json"

    '{"dependencies":[{"name":"demo-pkg","version":"1.0.0","vulns":[{"id":"GHSA-test-0001","fix_versions":["1.0.1"]}]}]}' |
        Set-Content -Encoding ascii -LiteralPath $pip
    '{"vulnerabilities":{"demo-npm":{"severity":"high","range":"<2.0.0","via":[{"url":"https://github.com/advisories/GHSA-npm1-0002","title":"demo"}]}}}' |
        Set-Content -Encoding ascii -LiteralPath $npm
    '{"schema_version":1,"exceptions":[]}' | Set-Content -Encoding ascii -LiteralPath $none
    '{"schema_version":1,"exceptions":[{"id":"SEC-EX-T1","tool":"pip-audit","finding":"GHSA-test-0001","package":"demo-pkg","version":"*","scope":"backend","approver":"Project owner","reason":"no compatible patch in this cycle","owner":"SEC","expires":"2099-01-01"}]}' |
        Set-Content -Encoding ascii -LiteralPath $ok
    '{"schema_version":1,"exceptions":[{"id":"SEC-EX-T2","tool":"pip-audit","finding":"GHSA-test-0001","package":"demo-pkg","version":"*","scope":"backend","approver":"Project owner","reason":"no compatible patch in this cycle","owner":"SEC","expires":"2020-01-01"}]}' |
        Set-Content -Encoding ascii -LiteralPath $expired

    function Invoke-Expect([int]$Expected, [string]$Name, [scriptblock]$Block) {
        & $Block | Out-Host
        if ($LASTEXITCODE -ne $Expected) {
            throw "$Name : expected exit $Expected, got $LASTEXITCODE"
        }
        Write-Output "PASS $Name (exit $Expected)"
    }

    Invoke-Expect 1 "unexcepted pip finding is blocked" {
        & $Python security/audit_gate.py --tool pip-audit --input $pip --exceptions $none
    }
    Invoke-Expect 0 "approved pip exception is accepted" {
        & $Python security/audit_gate.py --tool pip-audit --input $pip --exceptions $ok
    }
    Invoke-Expect 1 "high npm finding is blocked" {
        & $Python security/audit_gate.py --tool npm-audit --input $npm --exceptions $none
    }
    Invoke-Expect 1 "expired exception is rejected" {
        & $Python security/check_exceptions.py --path $expired
    }
    Invoke-Expect 0 "repository exceptions are valid" {
        & $Python security/check_exceptions.py
    }
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
