@echo off
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [ERROR] Python venv not found at "%PY%". Run Start Fairy.cmd once first.
    pause
    exit /b 1
)
set PYTHONUTF8=1
if "%~1"=="" (
    "%PY%" "%ROOT%tools\train_cycle.py" --saturate --cooldown 5
) else (
    "%PY%" "%ROOT%tools\train_cycle.py" %*
)
set "TRAIN_EXIT=%ERRORLEVEL%"
pause
exit /b %TRAIN_EXIT%
