@echo off
REM Production startup script for Smart Life Planner (Windows)
REM Usage: start_production.bat

setlocal enabledelayedexpansion

REM Configuration - adjust these for your deployment
if "%SMART_PLANNER_SECRET%"=="" (
    REM Generate a random secret if not set
    powershell -Command "[System.Web.Security.Membership]::GeneratePassword(64, 0)" > tmp_secret.txt 2>nul
    set /p SMART_PLANNER_SECRET=<tmp_secret.txt
    del tmp_secret.txt
)

if "%SMART_PLANNER_HTTPS%"=="" set SMART_PLANNER_HTTPS=1
if "%SMART_PLANNER_INSTANCE%"=="" set SMART_PLANNER_INSTANCE=%CD%\instance

REM Create instance directory
if not exist "%SMART_PLANNER_INSTANCE%" mkdir "%SMART_PLANNER_INSTANCE%"
if not exist "%SMART_PLANNER_INSTANCE%\users" mkdir "%SMART_PLANNER_INSTANCE%\users"

REM Generate secret key if not exists
if not exist "%SMART_PLANNER_INSTANCE%\secret_key" (
    echo %SMART_PLANNER_SECRET% > "%SMART_PLANNER_INSTANCE%\secret_key"
)

REM Run with gunicorn
gunicorn ^
    --workers 4 ^
    --worker-class sync ^
    --bind 0.0.0.0:8080 ^
    --timeout 120 ^
    --keep-alive 5 ^
    --max-requests 1000 ^
    --max-requests-jitter 100 ^
    --access-logfile - ^
    --error-logfile - ^
    --log-level info ^
    "web.app:create_app()"