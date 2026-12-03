@echo off
rem One-click launcher. The real logic lives in start.ps1 (robust, self-checking),
rem because cmd batch parsing is fragile with long scripts and non-ASCII paths.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
