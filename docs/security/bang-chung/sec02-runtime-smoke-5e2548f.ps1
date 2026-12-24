param(
    [Parameter(Mandatory = $true)] [string] $BackendImage
)

$ErrorActionPreference = 'Stop'
$suffix = [guid]::NewGuid().ToString('N').Substring(0, 12)
$network = "sec02-smoke-net-$suffix"
$postgres = "sec02-smoke-pg-$suffix"
$backend = "sec02-smoke-api-$suffix"
$env:SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
$env:DATABASE_URL = "postgresql+psycopg://iprm:$($env:POSTGRES_PASSWORD)@pg:5432/iprm"
$env:IPRM_FEED_MODE = 'simulated'
$env:IPRM_EURUSD_LIVE = 'false'
$env:IPRM_USD_CALENDAR_LIVE = 'false'
$env:WEB_CONCURRENCY = '1'

function Invoke-Sec02Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed with exit code $LASTEXITCODE" }
}

try {
    # The host has many QA networks and its automatic address pools are exhausted.
    Invoke-Sec02Docker network create --subnet 10.254.253.0/28 $network
    Invoke-Sec02Docker run -d --rm --name $postgres --network $network --network-alias pg `
        --tmpfs /var/lib/postgresql/data -e POSTGRES_PASSWORD -e POSTGRES_USER=iprm -e POSTGRES_DB=iprm postgres:17
    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        & docker exec $postgres pg_isready -U iprm -d iprm *> $null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $ready) { throw 'PostgreSQL readiness timed out' }
    Invoke-Sec02Docker run --rm --network $network -e SECRET_KEY -e DATABASE_URL $BackendImage alembic upgrade head
    Invoke-Sec02Docker run --rm --network $network -e SECRET_KEY -e DATABASE_URL $BackendImage alembic current
    Invoke-Sec02Docker run -d --rm --name $backend --network $network -e SECRET_KEY -e DATABASE_URL `
        -e IPRM_FEED_MODE -e IPRM_EURUSD_LIVE -e IPRM_USD_CALENDAR_LIVE -e WEB_CONCURRENCY $BackendImage
    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        & docker exec $backend python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health',timeout=3).read()" *> $null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $ready) { throw 'Backend health timed out' }
    Write-Output 'HEALTH=PASS'
    Invoke-Sec02Docker run --rm --network $network -e SECRET_KEY -e DATABASE_URL $BackendImage `
        python -m app.worker --once --job sample --as-of 2026-12-23
    Invoke-Sec02Docker run --rm --network $network -e SECRET_KEY -e DATABASE_URL $BackendImage `
        python -m app.worker --once --job build-reports --as-of 2026-12-23
    Invoke-Sec02Docker run --rm --network $network -e SECRET_KEY -e DATABASE_URL -e PYTHONPATH=/app `
        --mount "type=bind,source=$PSScriptRoot,target=/audit,readonly" --entrypoint python $BackendImage `
        /audit/sec02-report-worker-5e2548f.py
    $reportCheck = "from app.services.reports import ReportDoc, render_pdf, render_xlsx; from io import BytesIO; from openpyxl import load_workbook; d=ReportDoc('SEC-02', [('test','1')], [], []); assert render_pdf(d).startswith(b'%PDF'); assert load_workbook(BytesIO(render_xlsx(d))).active['A1'].value == 'SEC-02'; print('PDF_XLSX=PASS')"
    Invoke-Sec02Docker run --rm --entrypoint python $BackendImage -c $reportCheck
} finally {
    # Only remove containers and the network created with this invocation's random suffix.
    & docker rm -f $backend $postgres *> $null
    & docker network rm $network *> $null
}
