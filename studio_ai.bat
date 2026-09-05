@echo off
chcp 65001 >nul
title MoneyPrinterTurbo - Kanal Studyosu (Port 8505)
cd /d "%~dp0"

echo ======================================================================
echo    Kanal Studyosu - Karanlik Tarih ^& Viral Video Senaryo Fabrikasi
echo ======================================================================
echo.
echo  * Adres        : http://127.0.0.1:8505
echo  * Uzmanlik     : Tarihin Garip, Karanlik ve Bilinmeyen Olaylari
echo  * Yapay Zeka   : ChatGPT Plus (Codex) ^& Fooocus (RTX 4050)
echo.
echo ======================================================================
echo.

:: 1. Codex Bridge Kontrolu
curl.exe -s --connect-timeout 2 http://127.0.0.1:8765/ping >nul 2>nul
if %errorlevel% equ 0 goto :codex_active
curl.exe -s --connect-timeout 2 http://127.0.0.1:8765/ >nul 2>nul
if %errorlevel% equ 0 goto :codex_active

echo [BILGI] Codex Bridge (Port 8765) su an kapali gorunuyor.
echo         Fikir ve senaryo uretimi icin masaustundeki 'Codex Bridge'i acabilirsiniz.
echo.
goto :launch_studio

:codex_active
echo [OK] Codex Bridge (ChatGPT Plus) aktif ve bagli.
echo.

:launch_studio
echo [BILGI] Kanal Studyosu web arayuzu aciliyor...
start http://127.0.0.1:8505

curl.exe -s --connect-timeout 1 http://127.0.0.1:8505/api/status >nul 2>nul
if %errorlevel% equ 0 (
    echo [OK] Kanal Studyosu su an zaten aktif ve calisiyor (Docker veya arka plan)!
    echo Tarayiciniz acildi. Bu pencereyi kapatabilirsiniz.
    timeout /t 3 >nul
    goto :eof
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" studio_server.py
    goto :check_exit
)

where uv >nul 2>nul
if %errorlevel% equ 0 goto :run_uv

python studio_server.py
goto :check_exit

:run_uv
uv run python studio_server.py
goto :check_exit

:check_exit
if %errorlevel% neq 0 goto :has_error
goto :eof

:has_error
echo.
echo ======================================================================
echo [HATA] Kanal Studyosu sunucusu bir hata ile sonlandi! (Kod: %errorlevel%)
echo Pencereyi kapatmak icin herhangi bir tusa basin...
echo ======================================================================
pause >nul
