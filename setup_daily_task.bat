@echo off
title Setup Daily Automatic Execution for Minkabu Analyzer
cd /d "%~dp0"

set "TASK_NAME=MinkabuAnalyzerDaily"
set "SCRIPT_PATH=%~dp0run_analyzer_auto.bat"

echo ===================================================
echo   Registering Daily Automatic Execution Task
echo ===================================================
echo Task Name: %TASK_NAME%
echo Script Path: %SCRIPT_PATH%
echo.

schtasks /create /tn "%TASK_NAME%" /tr "\"%SCRIPT_PATH%\"" /sc daily /st 08:00 /f

if %ERRORLEVEL% equ 0 (
    echo.
    echo ===================================================
    echo   Task registered successfully! 
    echo   It will run daily at 08:00 AM.
    echo ===================================================
) else (
    echo.
    echo ===================================================
    echo   Failed to register task. 
    echo   Please run this batch file as Administrator.
    echo   (Right-click -^> Run as Administrator)
    echo ===================================================
)
pause
