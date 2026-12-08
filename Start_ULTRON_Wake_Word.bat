@echo off
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Run SETUP.bat first.
    exit /b 1
)
".venv\Scripts\python.exe" -E -s ULTRON_SETUP.py --check
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -E -s wake_service.py
exit /b %errorlevel%
