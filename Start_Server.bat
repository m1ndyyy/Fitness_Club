@echo off
setlocal
set "BACKEND_DIR=%~dp0backend"
set "CONTROL_EXE=%BACKEND_DIR%\dist\FORMA-Server-Control-Next\FORMA-Server-Control-Next.exe"

if exist "%CONTROL_EXE%" (
    start "" "%CONTROL_EXE%"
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
powershell -NoProfile -Command "Start-Process -FilePath '%PYTHON%' -ArgumentList 'server_control.py' -WorkingDirectory '%BACKEND_DIR%' -Verb RunAs"
set "EXIT_CODE=%ERRORLEVEL%"
popd

if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
