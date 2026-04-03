@echo off
chcp 65001 >nul 2>&1
title Haier Search Fund - Server

echo ============================================
echo   Haier Search Fund - Start Server
echo   Port: 5100
echo ============================================

set "ROOT=C:\Deployement\haier-search-fund"

cd /d "%ROOT%"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found, run deploy.bat first
    pause
    exit /b 1
)

if not exist "%ROOT%\.env" (
    echo [ERROR] .env not found, please create %ROOT%\.env
    pause
    exit /b 1
)

echo [INFO] Starting FastAPI server on port 5100 ...
echo [INFO] Press Ctrl+C to stop
echo.

.venv\Scripts\python.exe -m uvicorn apps.server.main:app ^
    --host 0.0.0.0 ^
    --port 5100 ^
    --reload ^
    --reload-dir apps\server ^
    --log-level info ^
    --access-log
