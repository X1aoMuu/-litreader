# LitReader one-click launcher (called by start.bat)
# Kept ASCII-only on purpose: Windows PowerShell 5.1 reads .ps1 as ANSI
# when there is no BOM, so non-ASCII text would be garbled.

$ErrorActionPreference = 'Continue'

$root   = Split-Path -Parent $MyInvocation.MyCommand.Path
# Keep every downloaded resource (pip wheels, HuggingFace models) on E: drive.
if (Test-Path 'E:\LitReaderCache') {
    $env:HF_HOME       = 'E:\LitReaderCache\huggingface'
    $env:HF_HUB_CACHE  = 'E:\LitReaderCache\huggingface\hub'
    $env:PIP_CACHE_DIR = 'E:\LitReaderCache\pip'
}
$bport  = 8001
$fport  = 5174
$logdir = Join-Path $root 'logs'
$utf8   = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $utf8

if (-not (Test-Path $logdir)) { New-Item -ItemType Directory -Path $logdir | Out-Null }

function Write-Line([string]$text = '') { Write-Host $text }

function Test-Port([int]$port) {
    $c = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    return ($null -ne $c)
}

function Find-Python {
    $cands = New-Object System.Collections.ArrayList
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { [void]$cands.Add($cmd.Source) }
    [void]$cands.Add((Join-Path $root 'backend\.venv\Scripts\python.exe'))
    [void]$cands.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'))
    [void]$cands.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'))
    [void]$cands.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'))
    [void]$cands.Add('C:\Python313\python.exe')
    [void]$cands.Add('C:\Users\asus\.workbuddy\binaries\python\versions\3.13.12\python.exe')

    foreach ($c in $cands) {
        if (-not $c) { continue }
        if (-not (Test-Path $c)) { continue }
        & $c -c "import uvicorn, fastapi, sklearn, pymysql" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return $c }
    }
    return $null
}

function Wait-Port([int]$port, [int]$seconds) {
    $ticks = [int]($seconds * 2)
    for ($i = 0; $i -lt $ticks; $i++) {
        if (Test-Port $port) { return $true }
        Write-Host -NoNewline '.'
        Start-Sleep -Milliseconds 500
    }
    return (Test-Port $port)
}

Clear-Host
Write-Line '============================================================'
Write-Line '  LitReader QA - Literature Assistant with RAG Chat'
Write-Line "  Backend : http://127.0.0.1:$bport"
Write-Line "  Frontend: http://localhost:$fport"
Write-Line '============================================================'
Write-Line

# ---------- 1. environment ----------
$python = Find-Python
if (-not $python) {
    Write-Line '[ERROR] No Python with fastapi / uvicorn / sklearn / pymysql found.'
    Write-Line '        1) install Python 3.10+ from https://www.python.org/downloads/'
    Write-Line '        2) pip install -r backend\requirements.txt'
    Write-Line '        3) run start.bat again'
    Write-Line
    Read-Host 'Press Enter to exit'
    exit 1
}
Write-Line "[1/4] Python OK   $python"

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npm) {
    Write-Line '[ERROR] npm not found in PATH. Install Node.js 18+ from https://nodejs.org/'
    Write-Line
    Read-Host 'Press Enter to exit'
    exit 1
}
Write-Line '[1/4] Node   OK'

# quick environment self-check (also creates the demo accounts on a fresh DB)
Push-Location (Join-Path $root 'backend')
& $python 'scripts\check_env.py' 2>$null | Out-Null
$envOk = ($LASTEXITCODE -eq 0)
Pop-Location
if (-not $envOk) { Write-Line '[1/4] WARNING self-check failed - see: python backend\scripts\check_env.py' }
Write-Line

# ---------- 2. already running? ----------
$backUp  = Test-Port $bport
$frontUp = Test-Port $fport
if ($backUp)  { Write-Line "[2/4] Backend  already running on $bport  -- reuse" } else { Write-Line "[2/4] Backend  not running, will start" }
if ($frontUp) { Write-Line "[2/4] Frontend already running on $fport -- reuse" } else { Write-Line "[2/4] Frontend not running, will start" }
Write-Line

# ---------- 3. start what is missing ----------
$blog = Join-Path $logdir 'backend.log'
$flog = Join-Path $logdir 'frontend.log'

if (-not $backUp) {
    Write-Line '[3/4] Starting backend  (loads the semantic model, ~10s) ...'
    $bcmd = '/c ""' + $python + '" -m uvicorn app.main:app --host 127.0.0.1 --port ' + $bport + ' 1> "' + $blog + '" 2>&1"'
    Start-Process -FilePath 'cmd.exe' -ArgumentList $bcmd -WorkingDirectory (Join-Path $root 'backend') -WindowStyle Hidden | Out-Null
}

if (-not $frontUp) {
    Write-Line '[3/4] Starting frontend ...'
    $fcmd = '/c "npm run dev 1> "' + $flog + '" 2>&1"'
    Start-Process -FilePath 'cmd.exe' -ArgumentList $fcmd -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden | Out-Null
}

if ($backUp -and $frontUp) { Write-Line '[3/4] Nothing to start - both services already up.' }
Write-Line

# ---------- 4. wait and open browser ----------
Write-Line '[4/4] Waiting for services ...'
if (-not (Wait-Port $bport 120)) {
    Write-Line ''
    Write-Line "[ERROR] Backend did not answer on $bport within 120s."
    Write-Line "        See $blog"
    Write-Line '        Common causes: MySQL service stopped, wrong DB password in'
    Write-Line '        backend\app\core\config.py, or the port is taken by another program.'
    Write-Line
    Read-Host 'Press Enter to exit'
    exit 1
}
if (-not (Wait-Port $fport 60)) {
    Write-Line ''
    Write-Line "[ERROR] Frontend did not answer on $fport within 60s."
    Write-Line "        See $flog  (usually 'npm install' was never run)"
    Write-Line
    Read-Host 'Press Enter to exit'
    exit 1
}
Write-Line ''

Start-Process "http://localhost:$fport" | Out-Null

Write-Line '============================================================'
Write-Line "  READY - the browser is opening http://localhost:$fport"
Write-Line '============================================================'
Write-Line
Write-Line '  Demo accounts : demo / 123456        testuser / 123456'
Write-Line "  API docs      : http://127.0.0.1:$bport/docs"
Write-Line "  Logs          : logs\backend.log   logs\frontend.log"
Write-Line ''
Write-Line '  Quick QA demo : open the "Intelligent QA" tab, ask'
Write-Line '                  "What is attention mechanism?"'
Write-Line
Write-Line '  The first search may take a few seconds while the model warms up.'
Write-Line '  Services run in their own background processes - this window can be'
Write-Line '  closed at any time. Run stop.bat to shut the services down.'
Write-Line '============================================================'
Write-Line
Read-Host 'Press Enter to close this launcher'
