@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_web_ui.ps1"
if errorlevel 1 (
    echo.
    echo Web UI startup failed. See the message above.
    pause
    exit /b 1
)
