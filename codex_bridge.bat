@echo off
chcp 65001 >nul
title MoneyPrinterTurbo - Codex Koprusu (Port 8765)
cd /d "%~dp0"

echo ======================================================================
echo    MoneyPrinterTurbo - OpenAI Codex Koprusu (Port 8765)
echo ======================================================================
echo.
echo  * ChatGPT Plus (Codex CLI) uzerinden senaryo ve metin uretimi aktif.
echo  * Adres: http://127.0.0.1:8765
echo.
echo Kapatmak icin bu pencereyi kapatabilir veya Ctrl + C yapabilirsiniz.
echo ======================================================================
echo.

echo [BILGI] Codex Koprusu baslatiliyor (Port 8765)...
echo.

where uv >nul 2>nul
if %errorlevel% equ 0 goto :run_uv

python -u codex_bridge.py
goto :check_exit

:run_uv
uv run python -u codex_bridge.py
goto :check_exit

:check_exit
if %errorlevel% neq 0 goto :has_error
goto :eof

:has_error
echo.
echo ======================================================================
echo [HATA] Kopru durdu veya bir hata ile karsilasildi! (Kod: %errorlevel%)
echo Pencereyi kapatmak icin herhangi bir tusa basin...
echo ======================================================================
pause >nul
