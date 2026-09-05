@echo off
chcp 65001 >nul
title MoneyPrinterTurbo - Docker Hizmetlerini Baslat
cd /d "%~dp0"

echo ======================================================================
echo       MoneyPrinterTurbo - Docker Tum Hizmetleri Baslatici
echo ======================================================================
echo.

docker info >nul 2>nul
if %errorlevel% neq 0 (
    echo [BILGI] Docker Desktop henuz acik degil veya baslatiliyor...
    echo Lutfen Docker Desktop uygulamasini baslatin ve 10-15 saniye bekleyin.
    echo.
)

docker info >nul 2>nul
if %errorlevel% neq 0 (
    echo.
    echo [HATA] Docker Desktop calismadan konteynerler baslatilamaz!
    echo Lutfen Docker Desktop simgesinin calistigindan emin olun.
    echo.
    pause
    exit /b 1
)

echo [OK] Docker calisiyor. Konteynerler baslatiliyor...
echo.

where docker-compose >nul 2>nul
if %errorlevel% equ 0 (
    docker-compose up -d
) else (
    docker compose up -d
)

if %errorlevel% neq 0 (
    echo.
    echo [HATA] docker-compose baslatilamadi!
    pause
    exit /b 1
)

echo.
echo ======================================================================
echo  [OK] Tum Docker Hizmetleri Basariyla Ayaga Kalkti!
echo ======================================================================
echo.
echo  * MoneyPrinterTurbo WebUI : http://localhost:8501
echo  * Kanal Studyosu & CarTok : http://localhost:8505
echo  * Backlot Video Kutuphane : http://localhost:8090
echo  * API Motoru              : http://localhost:8080
echo.
echo  ------------------------------------------------------------------
echo  NOT: Yerel yapay zekalari kullanmak icin masaustundeki su iki
echo       baslaticiyi da Windows uzerinde acik tutabilirsiniz:
echo         1. Codex Bridge (Port 8765 - ChatGPT Plus OAuth)
echo         2. Fooocus AI   (Port 7865 - RTX Ekran Karti)
echo  ------------------------------------------------------------------
echo.
echo Tarayicida Kanal Studyosu aciliyor...
start "" "http://localhost:8505"

echo.
echo Bu pencereyi kapatabilirsiniz. Konteynerler arka planda calismaya devam eder.
echo Konteynerleri durdurmak icin 'docker_stop.bat' calistirabilirsiniz.
echo.
pause
