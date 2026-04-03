@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

echo ============================================
echo   Haier Search Fund - Deploy
echo ============================================
echo.

set "ROOT=C:\Deployement\haier-search-fund"

echo [1/6] Create directories ...
if not exist "%ROOT%\data\server_files" mkdir "%ROOT%\data\server_files"
if not exist "%ROOT%\logs" mkdir "%ROOT%\logs"

echo [2/6] Git pull ...
cd /d "%ROOT%"
git pull origin master
if errorlevel 1 (
    echo [WARN] Git pull failed, using local code
)

echo [3/6] Setup Python venv ...
if not exist "%ROOT%\.venv\Scripts\python.exe" (
    echo [INFO] Creating Python venv ...
    cd /d "%ROOT%"
    python -m venv .venv
)

echo [INFO] Installing Python dependencies ...
cd /d "%ROOT%"
.venv\Scripts\pip.exe install -r apps\server\requirements.txt -q
.venv\Scripts\pip.exe install "fastapi[standard]" -q

echo [4/6] Build frontend ...
cd /d "%ROOT%\apps\admin"
call npm install --silent
call npm run build

echo [5/6] Check .env ...
if not exist "%ROOT%\.env" (
    echo [WARN] .env not found, creating from template ...
    copy /Y "%ROOT%\deploy\windows\.env.production" "%ROOT%\.env"
    echo [IMPORTANT] Please edit %ROOT%\.env with correct values!
)

echo [6/6] Restart server ...
for /f "tokens=2" %%a in ('tasklist /fi "imagename eq python.exe" /fo list ^| findstr "PID"') do (
    wmic process where "ProcessId=%%a" get CommandLine 2>nul | findstr "uvicorn.*5100" >nul
    if not errorlevel 1 (
        echo [INFO] Stopping old process PID: %%a
        taskkill /pid %%a /f >nul 2>&1
    )
)

cd /d "%ROOT%"
start "HaierServer" /min cmd /c ".venv\Scripts\python.exe -m uvicorn apps.server.main:app --host 0.0.0.0 --port 5100 --workers 4 --log-level info > %ROOT%\logs\server.log 2>&1"

echo.
echo ============================================
echo   Deploy completed!
echo ============================================
echo.
echo   Server API:  http://localhost:5100/
echo   API Docs:    http://localhost:5100/docs
echo   Admin:       http://localhost:5200/admin/
echo.
echo   Notes:
echo   1. Edit %ROOT%\.env on first deploy
echo   2. Include nginx-admin.conf in your Nginx config
echo   3. Reload Nginx: nginx -s reload
echo.
pause
