@echo off
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe py -3 -m venv backend\.venv
if errorlevel 1 goto fail
backend\.venv\Scripts\python.exe start.py
if errorlevel 1 goto fail
exit /b 0
:fail
pause
exit /b 1
