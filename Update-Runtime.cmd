@echo off
powershell -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0update-runtime.ps1" %*
pause
