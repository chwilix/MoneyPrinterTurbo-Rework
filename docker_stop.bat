@echo off
chcp 65001 >nul
title MoneyPrinterTurbo - Docker Hizmetlerini Durdur
cd /d "%~dp0"

echo ======================================================================
echo       MoneyPrinterTurbo - Docker Hizmetlerini Durdur
echo ======================================================================
echo.

where docker-compose >nul 2>nul
if %errorlevel% equ 0 (
    docker-compose down
) else (
    docker compose down
)

echo.
echo [OK] Tum Docker konteynerleri basariyla durduruldu.
echo.
pause
