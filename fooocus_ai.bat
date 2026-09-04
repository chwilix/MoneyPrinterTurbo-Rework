@echo off
chcp 65001 >nul
title Fooocus AI (NVIDIA RTX 4050)
cd /d "%~dp0"
cls

echo ======================================================================
echo    Fooocus AI Motoru - NVIDIA GeForce RTX 4050
echo ======================================================================
echo.
echo  [OK] Model       : Juggernaut XL v8 (Fotogercekci & Sinematik)
echo  [OK] Ekran Karti : NVIDIA RTX 4050 (6GB VRAM)
echo  [OK] Web Adresi  : http://127.0.0.1:7865
echo.
echo  * Bu pencere yerel yapay zeka gorsel motorunuzun calistigini gosterir.
echo  * Pencere acik oldugu surece MoneyPrinterTurbo gorselleri ekran kartinizla uretir.
echo  * Pencereyi simge durumuna kucultup calismaya devam edebilirsiniz.
echo.
echo ======================================================================
echo.

if exist "%~dp0Fooocus\python_embeded\python.exe" (
    cd /d "%~dp0Fooocus"
    .\python_embeded\python.exe -s Fooocus\entry_with_update.py --listen 127.0.0.1 --port 7865
    goto :end
)

if exist "%~dp0..\Fooocus\python_embeded\python.exe" (
    cd /d "%~dp0..\Fooocus"
    .\python_embeded\python.exe -s Fooocus\entry_with_update.py --listen 127.0.0.1 --port 7865
    goto :end
)

if exist "%USERPROFILE%\Desktop\Fooocus\python_embeded\python.exe" (
    cd /d "%USERPROFILE%\Desktop\Fooocus"
    .\python_embeded\python.exe -s Fooocus\entry_with_update.py --listen 127.0.0.1 --port 7865
    goto :end
)

if exist "C:\Users\chwili\Desktop\Fooocus\python_embeded\python.exe" (
    cd /d "C:\Users\chwili\Desktop\Fooocus"
    .\python_embeded\python.exe -s Fooocus\entry_with_update.py --listen 127.0.0.1 --port 7865
    goto :end
)

echo.
echo [HATA] Fooocus kurulum dizini bulunamadi!
echo Lutfen Fooocus klasorunu MoneyPrinterTurbo dizinine veya Masaustune yerlestirin.
echo.
pause

:end
