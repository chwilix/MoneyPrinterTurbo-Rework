@echo off
chcp 65001 >nul
title Masaustu Kisayollari Olustur
cd /d "%~dp0"

echo Masaustune kisayollar ekleniyor: Kanal Studyosu, Fooocus AI, Codex Bridge, Backlot Studio...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$d = [Environment]::GetFolderPath('Desktop'); " ^
  "$loc = (Get-Location).Path; " ^
  "$s1 = $ws.CreateShortcut((Join-Path $d 'Kanal Studyosu.lnk')); $s1.TargetPath = (Join-Path $loc 'studio_ai.bat'); $s1.WorkingDirectory = $loc; $s1.Save(); " ^
  "$s2 = $ws.CreateShortcut((Join-Path $d 'Fooocus AI.lnk')); $s2.TargetPath = (Join-Path $loc 'fooocus_ai.bat'); $s2.WorkingDirectory = $loc; $s2.Save(); " ^
  "$s3 = $ws.CreateShortcut((Join-Path $d 'Codex Bridge.lnk')); $s3.TargetPath = (Join-Path $loc 'codex_bridge.bat'); $s3.WorkingDirectory = $loc; $s3.Save(); " ^
  "$s4 = $ws.CreateShortcut((Join-Path $d 'Backlot Studio.lnk')); $s4.TargetPath = (Join-Path $loc 'backlot.bat'); $s4.WorkingDirectory = $loc; $s4.Save();"

echo.
echo ======================================================================
echo  [OK] 4 adet masaustu kisayolu basariyla olusturuldu:
echo       1. Kanal Studyosu
echo       2. Fooocus AI
echo       3. Codex Bridge
echo       4. Backlot Studio
echo ======================================================================
echo.
pause
