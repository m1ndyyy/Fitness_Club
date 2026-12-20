@echo off
setlocal
set "BACKEND_DIR=%~dp0backend"
set "APP_EXE=%BACKEND_DIR%\dist\FORMA-Desktop\FORMA-Desktop.exe"

if exist "%APP_EXE%" (
    start "" "%APP_EXE%"
    exit /b 0
)

set "PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Python environment not found.
    echo Follow the setup instructions in backend\README.md first.
    pause
    exit /b 1
)

pushd "%BACKEND_DIR%"
"%PYTHON%" client_app.py
set "EXIT_CODE=%ERRORLEVEL%"
popd

if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
