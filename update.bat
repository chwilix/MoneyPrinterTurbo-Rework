@echo off
chcp 65001 >nul
title MoneyPrinterTurboMax - Otomatik Guncelleme
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ======================================================================
echo           MoneyPrinterTurboMax - Guncelleme Kontrolu
echo ======================================================================
echo.

:: Portable arac yollarini PATH'e ekle (eger varsa)
if exist "%~dp0tools\git\cmd" set "PATH=%~dp0tools\git\cmd;%PATH%"
if exist "%~dp0tools\node" set "PATH=%~dp0tools\node;%PATH%"
if exist "%~dp0tools\uv" set "PATH=%~dp0tools\uv;%PATH%"

where git >nul 2>nul
if errorlevel 1 (
    echo [HATA] Git bulunamadi! Guncelleme yapilamiyor.
    pause
    exit /b 1
)

echo [1/3] En son guncellemeler GitHub'dan cekiliyor...
git pull origin main
if errorlevel 1 (
    echo.
    echo [UYARI] Git guncellemesi sirasinda bir cakisma veya internet hatasi olustu.
    echo         Yerel degisiklikleriniz korunmus olabilir.
) else (
    echo [OK] Kodlar basariyla en son surume guncellendi.
)

echo.
echo [2/3] Python kutuphaneleri denetleniyor...
if exist "%~dp0.venv\Scripts\python.exe" (
    where uv >nul 2>nul
    if not errorlevel 1 (
        uv sync
        echo [OK] Python ortami guncellendi.
    ) else (
        echo [BILGI] uv bulunamadi, mevcut .venv korundu.
    )
)

echo.
echo [3/3] Remotion OpenMontage bilesenleri denetleniyor...
if exist "%~dp0engines\remotion-composer\package.json" (
    where npm >nul 2>nul
    if not errorlevel 1 (
        echo Remotion paketleri kontrol ediliyor...
        cd "%~dp0engines\remotion-composer"
        call npm install --no-audit --no-fund
        cd "%~dp0"
        echo [OK] Remotion bilesenleri guncel.
    )
)

echo.
echo ======================================================================
echo  [TAMAMLANDI] MoneyPrinterTurboMax basariyla guncellendi!
echo ======================================================================
echo.
pause
