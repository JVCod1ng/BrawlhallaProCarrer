@echo off
title Pro Brawlhalla Career — Gerador de Build Alpha (.exe + .zip)
cd /d "%~dp0"

echo ============================================================
echo   GERANDO BUILD ALPHA (ProBrawlhallaCareer.exe + .zip)
echo ============================================================
echo.

echo [1/3] Atualizando build do Frontend (Vite)...
pushd frontend
call npm.cmd run build
if errorlevel 1 (
    popd
    echo [ERRO] Falha no build do Frontend!
    pause
    exit /b 1
)
popd

echo [2/3] Verificando PyInstaller e Pillow...
backend\.venv\Scripts\python.exe -m pip install --quiet pyinstaller pillow

echo [3/3] Empacotando executavel e arquivo .zip...
backend\.venv\Scripts\python.exe build_alpha.py
if errorlevel 1 (
    echo [ERRO] Falha ao gerar executavel!
    pause
    exit /b 1
)

echo.
echo Pronto! Envie o arquivo release\ProBrawlhallaCareer_Alpha.zip para seu amigo!
pause
