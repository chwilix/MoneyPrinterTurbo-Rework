@echo off
chcp 65001 >nul
title Backlot Studio - Video Kutuphanesi
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ======================================================================
echo             MoneyPrinterTurbo - Backlot Video Kutuphanesi
echo ======================================================================
echo.
echo Backlot Web Portali baslatiliyor...
echo.
echo Adres: http://127.0.0.1:8090
echo Kapatmak icin bu pencereyi kapatabilir veya Ctrl + C yapabilirsiniz.
echo ======================================================================
echo.

set "PY_CMD="

if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_CMD="%~dp0.venv\Scripts\python.exe""
) else (
    where uv >nul 2>nul
    if not errorlevel 1 (
        set "PY_CMD=uv run python"
    ) else (
        where python >nul 2>nul
        if not errorlevel 1 (
            set "PY_CMD=python"
        )
    )
)

if not defined PY_CMD (
    echo [HATA] Python veya uv bulunamadi!
    pause
    exit /b 1
)

start "" http://127.0.0.1:8090

curl.exe -s --connect-timeout 1 http://127.0.0.1:8090/ >nul 2>nul
if %errorlevel% equ 0 (
    echo [OK] Backlot Studio su an zaten aktif ve calisiyor (Docker veya arka plan)!
    echo Tarayiciniz acildi. Bu pencereyi kapatabilirsiniz.
    timeout /t 3 >nul
    goto :eof
)

%PY_CMD% app/backlot/server.py

if errorlevel 1 (
    echo.
    echo [BILGI] Backlot sunucusu kapandi.
    pause
)