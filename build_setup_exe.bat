@echo off
chcp 65001 >nul
title MoneyPrinterTurboMax - Setup.exe Derleyici

cd /d "%~dp0"

echo ======================================================================
echo       MoneyPrinterTurboMax - Akilli Setup.exe Derleme Araci
echo ======================================================================
echo.

set "CSC="
if exist "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe" (
    set "CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
) else if exist "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" (
    set "CSC=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
)

if not defined CSC (
    echo [HATA] Windows .NET Framework CSC derleyicisi bulunamadi.
    pause
    exit /b 1
)

echo [OK] Derleyici bulundu: %CSC%
echo.

set "OUTPUT_EXE=%~dp0MoneyPrinterTurboMax_Setup.exe"
set "SOURCE_CS=%~dp0installer\SetupWizard.cs"
set "ICON_PARAM="

if exist "%~dp0installer\app.ico" (
    set "ICON_PARAM=/win32icon:%~dp0installer\app.ico"
)

echo Derleme baslatiliyor...
echo Kaynak : %SOURCE_CS%
echo Hedef  : %OUTPUT_EXE%
echo Tip    : Windows GUI Uygulamasi (Pencereli Sihirbaz)
echo.

set "RES_PARAM="
if exist "%~dp0installer\setup_bootstrap.ps1" (
    set "RES_PARAM=/resource:%~dp0installer\setup_bootstrap.ps1,setup_bootstrap.ps1"
)

if defined ICON_PARAM (
    "%CSC%" /target:winexe /optimize+ /platform:anycpu /r:System.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll %RES_PARAM% %ICON_PARAM% /out:"%OUTPUT_EXE%" "%SOURCE_CS%"
) else (
    "%CSC%" /target:winexe /optimize+ /platform:anycpu /r:System.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll %RES_PARAM% /out:"%OUTPUT_EXE%" "%SOURCE_CS%"
)

if errorlevel 1 (
    echo.
    echo ======================================================================
    echo [HATA] Derleme basarisiz oldu. Lutfen hata mesajlarini kontrol edin.
    echo ======================================================================
    pause
    exit /b 1
)

echo.
echo ======================================================================
echo  [TEBRIKLER] Setup.exe basariyla derlendi.
echo  Dosya Konumu: %OUTPUT_EXE%
echo.
echo  Bu dosya tek basina calisir; yeni bir kullaniciya sadece bu .exe
echo  dosyasini gondermeniz yeterlidir. Calistirildiginda Python, Node.js,
echo  ve GitHub uzerindeki en guncel surumu otomatik kurar.
echo ======================================================================
echo.
