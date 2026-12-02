@echo off
title Pro Brawlhalla Career v4 - Valhalla Esports Manager
cd /d "%~dp0"

echo ============================================================
echo   PRO BRAWLHALLA CAREER v4 - Brawlhalla Career Manager
echo ============================================================
echo.

if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/3] Criando ambiente Python e instalando dependencias...
    python -m venv backend\.venv
    backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
)

if not exist "frontend\dist\index.html" (
    echo [2/3] Gerando build do Frontend...
    pushd frontend
    call npm.cmd install
    call npm.cmd run build
    popd
)

echo [3/3] Encerrando qualquer instancia antiga na porta 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo Iniciando servidor v4 em http://127.0.0.1:8000 ...
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start "" http://127.0.0.1:8000"
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
