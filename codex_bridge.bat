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

if exist "%~dp0tools\node" set "PATH=%~dp0tools\node;%PATH%"
if exist "%~dp0tools\git\cmd" set "PATH=%~dp0tools\git\cmd;%PATH%"
if exist "%~dp0tools\uv" set "PATH=%~dp0tools\uv;%PATH%"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -u codex_bridge.py
    goto :check_exit
)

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
