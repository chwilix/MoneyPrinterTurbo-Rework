@echo off
chcp 65001 >nul
title MoneyPrinterTurbo - OpenAI Codex Bridge
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ======================================================================
echo    MoneyPrinterTurbo - OpenAI Codex (ChatGPT Plus / Pro OAuth) Koprusu
echo ======================================================================
echo.
echo Bu pencere acik oldugu surece MoneyPrinterTurbo, ChatGPT Plus uyeliginizi
echo ucretsiz olarak kullanarak senaryo ve video anahtar kelimeleri olusturur.
echo.
echo Kopru Portu: http://127.0.0.1:8765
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
    echo [HATA] Python veya uv bulunamadi! Lutfen Python yukleyin veya .venv kurun.
    pause
    exit /b 1
)

%PY_CMD% codex_bridge.py

if errorlevel 1 (
    echo.
    echo [BILGI] Kopru kapandi veya hata olustu.
    pause
)