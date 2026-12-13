@echo off
powershell -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0update-range.ps1" %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
