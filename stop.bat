@echo off
setlocal EnableExtensions
title LitReader - Stop Services
cd /d "%~dp0"

echo ============================================================
echo   LitReader QA - stopping backend (8001) and frontend (5174)
echo ============================================================
echo.

call :kill_port 8001
call :kill_port 5174

echo.
echo Done.
ping -n 3 127.0.0.1 >nul
exit /b 0

:kill_port
powershell -NoProfile -Command "$p=(Get-NetTCPConnection -State Listen -LocalPort %1 -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique; if($p){ foreach($id in $p){ taskkill /PID $id /T /F | Out-Null; Write-Host ('  [closed] port %1  (pid ' + $id + ')') } } else { Write-Host '  [skip]   port %1  not in use' }"
exit /b 0
