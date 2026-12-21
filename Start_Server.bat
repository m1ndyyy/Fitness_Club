@echo off
setlocal
set "BACKEND_DIR=%~dp0backend"
set "PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Python environment not found.
    echo Install the dependencies from backend\requirements-desktop.txt first.
    pause
    exit /b 1
)

pushd "%BACKEND_DIR%"
"%PYTHON%" setup_local.py
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" goto finished
"%PYTHON%" api_server.py
set "EXIT_CODE=%ERRORLEVEL%"

:finished
popd

if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
