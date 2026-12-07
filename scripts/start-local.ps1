# Starts Lguitou on this PC: Docker, API (8010), web (3100), collector.
# Safe to run twice: what already runs is left alone. Prints no secret.
#
#   powershell -ExecutionPolicy Bypass -File scripts\start-local.ps1
#   ... -CheckOnly      only says what runs
#   ... -Build          rebuilds the web first (after a change in web\)
#   ... -NoCollector    no Telegram collection
param(
    [int]$ApiPort = 8010,
    [int]$WebPort = 3100,
    [switch]$Build,
    [switch]$NoCollector,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root ".venv\Scripts\python.exe"

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect("127.0.0.1", $Port); return $true }
    catch { return $false }
    finally { $client.Close() }
}

function Test-Url([string]$Url) {
    try { return (Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 20).StatusCode -eq 200 }
    catch { return $false }
}

function Get-Collector {
    # A one-shot cycle and the loop both count: one collection at a time.
    Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" |
        Where-Object { $_.CommandLine -match "lguitou_ingest(\.service|\s)" }
}

function Start-Window([string]$Title, [string]$Command) {
    # The window stays open after an error, so the message can be read.
    $script = "`$Host.UI.RawUI.WindowTitle='$Title'; Set-Location '$root'; $Command"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $script | Out-Null
}

function Wait-Url([string]$Url, [int]$Seconds) {
    $end = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $end) {
        if (Test-Url $Url) { return $true }
        Start-Sleep -Seconds 2
    }
    return $false
}

$apiUrl = "http://127.0.0.1:$ApiPort/health"
$webUrl = "http://127.0.0.1:$WebPort/ar"

if ($CheckOnly) {
    "API  $ApiPort : $(if (Test-Url $apiUrl) { 'khedama' } else { 'ma tjawebch' })"
    "Web  $WebPort : $(if (Test-Url $webUrl) { 'khedam' } else { 'ma yjawebch' })"
    "Collector : $(if (Get-Collector) { 'khedam' } else { 'mtfi' })"
    exit 0
}

if (-not (Test-Path $python)) { throw ".venv na9es: chouf docs\RUN-LOCAL.md" }
if (-not (Test-Path (Join-Path $root ".env"))) { throw ".env na9es: chouf docs\RUN-LOCAL.md" }

"1/4 Docker (Postgres, Redis)"
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { throw "Docker ma tlancach: 7el Docker Desktop" }
& $python -m lguitou_api.db.migrate
if ($LASTEXITCODE -ne 0) { throw "migrate fchlat" }

"2/4 API"
if (Test-LocalPort $ApiPort) {
    if (-not (Test-Url $apiUrl)) { throw "port $ApiPort chaddou programme akhor" }
    "  deja khedama (bach tched code jdid: sedd nafidha ta3ha w 3awed)"
} else {
    Start-Window "Lguitou API" "& '$python' -m uvicorn lguitou_api.main:app --host 127.0.0.1 --port $ApiPort"
}

"3/4 Web"
if (Test-LocalPort $WebPort) {
    if (-not (Test-Url $webUrl)) { throw "port $WebPort chaddou programme akhor" }
    "  deja khedam"
    if ($Build) { "  -Build ma ttba9ach: sedd nafidha ta3 web w 3awed" }
} else {
    if ($Build -or -not (Test-Path (Join-Path $root "web\.next\BUILD_ID"))) {
        npm --prefix web run build
        if ($LASTEXITCODE -ne 0) { throw "build ta3 web fchel" }
    }
    Start-Window "Lguitou web" "npm --prefix web run start -- -p $WebPort"
}

"4/4 Collector"
if ($NoCollector) { "  bla (-NoCollector)" }
elseif (Get-Collector) { "  deja khedam: ma nlanciwch wa7ed tani" }
else { Start-Window "Lguitou collector" "& '$python' -m lguitou_ingest.service" }

if (-not (Wait-Url $apiUrl 90)) { throw "API ma jawbatch: chouf nafidha ta3ha" }
if (-not (Wait-Url $webUrl 90)) { throw "web ma jawebch: chouf nafidha ta3ou" }
"Mli7: $webUrl"
