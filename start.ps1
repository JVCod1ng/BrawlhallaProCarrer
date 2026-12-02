$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "backend\.venv\Scripts\python.exe")) {
    python -m venv backend\.venv
    & ".\backend\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
}

if (-not (Test-Path "frontend\dist\index.html")) {
    Push-Location frontend
    & npm.cmd install
    & npm.cmd run build
    Pop-Location
}

# Stop any stale backend already occupying port 8000
$existing = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    $existing | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object {
        Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Milliseconds 500
}

Start-Job -ScriptBlock { Start-Sleep -Seconds 2; Start-Process "http://127.0.0.1:8000" } | Out-Null
Set-Location backend
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
