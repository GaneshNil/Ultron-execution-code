@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run SETUP.bat first.
    exit /b 1
)
".venv\Scripts\python.exe" main.py
exit /b %errorlevel%
