@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_fairy.ps1" %*
set "FAIRY_EXIT=%ERRORLEVEL%"
if not "%FAIRY_EXIT%"=="0" if /i not "%~1"=="-Check" pause
exit /b %FAIRY_EXIT%
