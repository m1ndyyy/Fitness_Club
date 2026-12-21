@echo off
setlocal
set "BACKEND_DIR=%~dp0backend"
set "APP_EXE=%BACKEND_DIR%\dist\FORMA-Desktop\FORMA-Desktop.exe"
set "PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"
if exist "%PYTHON%" goto use_python
if exist "%APP_EXE%" goto use_exe
echo Python environment and desktop build not found.
echo Follow the setup instructions in backend\README.md first.
pause
exit /b 1

:use_python
pushd "%BACKEND_DIR%"
"%PYTHON%" client_app.py
set "EXIT_CODE=%ERRORLEVEL%"
popd
goto finished

:use_exe
start "" "%APP_EXE%"
exit /b 0

:finished
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
