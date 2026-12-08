@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run SETUP.bat first.
    exit /b 1
)
".venv\Scripts\python.exe" ULTRON_SETUP.py --check
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" wake_service.py
exit /b %errorlevel%
