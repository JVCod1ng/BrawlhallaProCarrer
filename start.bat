@echo off
title BPC - Esports Manager
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/3] Criando ambiente Python e instalando dependencias...
    python -m venv backend\.venv
    backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
)

backend\.venv\Scripts\python.exe -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo [1/3] Instalando janela dedicada do jogo pywebview...
    backend\.venv\Scripts\python.exe -m pip install pywebview
)

if not exist "frontend\dist\index.html" (
    echo [2/3] Gerando build do Frontend...
    pushd frontend
    call npm.cmd install
    call npm.cmd run build
    popd
)

if /I "%~1"=="--browser" (
    echo Iniciando em modo navegador...
    backend\.venv\Scripts\python.exe backend\launcher.py --browser
    if errorlevel 1 pause
    exit /b %errorlevel%
)

if exist "backend\.venv\Scripts\pythonw.exe" (
    start "" "backend\.venv\Scripts\pythonw.exe" "backend\launcher.py" %*
) else (
    start "" "backend\.venv\Scripts\python.exe" "backend\launcher.py" %*
)
exit /b 0
