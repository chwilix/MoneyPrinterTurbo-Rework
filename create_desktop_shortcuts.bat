@echo off
chcp 65001 >nul
title Masaustu Kisayollari Olustur
cd /d "%~dp0"

echo Masaustune Backlot Studio ve Codex Bridge kisayollari ekleniyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $d = [Environment]::GetFolderPath('Desktop'); $s1 = $ws.CreateShortcut((Join-Path $d 'Backlot Studio.lnk')); $s1.TargetPath = (Join-Path (Get-Location) 'backlot.bat'); $s1.WorkingDirectory = (Get-Location); $s1.Save(); $s2 = $ws.CreateShortcut((Join-Path $d 'Codex Bridge.lnk')); $s2.TargetPath = (Join-Path (Get-Location) 'codex_bridge.bat'); $s2.WorkingDirectory = (Get-Location); $s2.Save()"
echo Tamamlandi! Kisayollar masaustune basariyla eklendi.
pause
