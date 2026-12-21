$ErrorActionPreference = "Stop"

$backendDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $backendDirectory ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Python environment is missing. Create backend\.venv and install backend\requirements-desktop.txt first."
}

Push-Location $backendDirectory
try {
    & $python -m pip install -r requirements-desktop.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install desktop build dependencies."
    }

    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --windowed `
        --onedir `
        --name FORMA-Desktop `
        --add-data "app\static;app\static" `
        --collect-all webview `
        --collect-all pythonnet `
        --collect-all clr_loader `
        --collect-all keyring `
        --distpath dist `
        --workpath build\pyinstaller-desktop `
        client_app.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to build FORMA."
    }

    $executable = Join-Path $backendDirectory "dist\FORMA-Desktop\FORMA-Desktop.exe"
    if (-not (Test-Path $executable)) {
        throw "Build completed without producing $executable."
    }

    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --windowed `
        --onedir `
        --name FORMA-API `
        --add-data "app\static;app\static" `
        --hidden-import sqlalchemy.dialects.mssql.pyodbc `
        --hidden-import pyodbc `
        --distpath dist `
        --workpath build\pyinstaller-api `
        api_server.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to build the FORMA API."
    }

    $apiExecutable = Join-Path $backendDirectory "dist\FORMA-API\FORMA-API.exe"
    if (-not (Test-Path $apiExecutable)) {
        throw "Build completed without producing $apiExecutable."
    }

    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --windowed `
        --onedir `
        --name FORMA-Server-Control-Next `
        --uac-admin `
        --distpath dist `
        --workpath build\pyinstaller-server-control `
        server_control.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to build the FORMA server controls."
    }

    $controller = Join-Path $backendDirectory "dist\FORMA-Server-Control-Next\FORMA-Server-Control-Next.exe"
    if (-not (Test-Path $controller)) {
        throw "Build completed without producing $controller."
    }

    $desktopPath = [Environment]::GetFolderPath("Desktop")
    $shortcutPath = Join-Path $desktopPath "FORMA Fitness Club.lnk"
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $executable
    $shortcut.WorkingDirectory = Split-Path -Parent $executable
    $shortcut.Description = "FORMA Fitness Club desktop client"
    $shortcut.Save()

    $serverShortcutPath = Join-Path $desktopPath "FORMA Server Control.lnk"
    $serverShortcut = $shell.CreateShortcut($serverShortcutPath)
    $serverShortcut.TargetPath = $controller
    $serverShortcut.WorkingDirectory = Split-Path -Parent $controller
    $serverShortcut.Description = "Start and stop the FORMA database and API"
    $serverShortcut.Save()

    Write-Output "Application created: $executable"
    Write-Output "API server created: $apiExecutable"
    Write-Output "Desktop shortcut created: $shortcutPath"
    Write-Output "Server controls created: $controller"
    Write-Output "Server control shortcut created: $serverShortcutPath"
}
finally {
    Pop-Location
}
