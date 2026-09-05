@echo off
chcp 65001 >nul
title Masaustu Kisayollari Olustur
cd /d "%~dp0"

echo Masaustune kisayollar ekleniyor: Kanal Studyosu, Fooocus AI, Codex Bridge, Backlot Studio, Docker...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$d = [Environment]::GetFolderPath('Desktop'); " ^
  "$loc = (Get-Location).Path; " ^
  "$s1 = $ws.CreateShortcut((Join-Path $d 'Kanal Studyosu.lnk')); $s1.TargetPath = (Join-Path $loc 'studio_ai.bat'); $s1.WorkingDirectory = $loc; $s1.Save(); " ^
  "$s2 = $ws.CreateShortcut((Join-Path $d 'Fooocus AI.lnk')); $s2.TargetPath = (Join-Path $loc 'fooocus_ai.bat'); $s2.WorkingDirectory = $loc; $s2.Save(); " ^
  "$s3 = $ws.CreateShortcut((Join-Path $d 'Codex Bridge.lnk')); $s3.TargetPath = (Join-Path $loc 'codex_bridge.bat'); $s3.WorkingDirectory = $loc; $s3.Save(); " ^
  "$s4 = $ws.CreateShortcut((Join-Path $d 'Backlot Studio.lnk')); $s4.TargetPath = (Join-Path $loc 'backlot.bat'); $s4.WorkingDirectory = $loc; $s4.Save(); " ^
  "$s5 = $ws.CreateShortcut((Join-Path $d 'Docker Baslat (Tum Sistem).lnk')); $s5.TargetPath = (Join-Path $loc 'docker_start.bat'); $s5.WorkingDirectory = $loc; $s5.Save(); " ^
  "$s6 = $ws.CreateShortcut((Join-Path $d 'Docker Durdur.lnk')); $s6.TargetPath = (Join-Path $loc 'docker_stop.bat'); $s6.WorkingDirectory = $loc; $s6.Save();"

echo.
echo ======================================================================
echo  [OK] Masaustu kisayollari basariyla olusturuldu:
echo       1. Kanal Studyosu
echo       2. Fooocus AI
echo       3. Codex Bridge
echo       4. Backlot Studio
echo       5. Docker Baslat (Tum Sistem)
echo       6. Docker Durdur
echo ======================================================================
echo.
pause
