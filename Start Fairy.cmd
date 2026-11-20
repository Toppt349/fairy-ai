@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Set up Fairy AI first. See README.md.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m fairy
