@echo off
setlocal
chcp 65001 >nul
title AI Auto Retouch

cd /d "%~dp0backend"

rem ---- locate Python (prefer the verified local Python312) ----
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo [ERROR] Python not found. Please install Python 3.10+ first.
    pause
    exit /b 1
)

echo.
echo  AI Auto Retouch - starting server...
echo  URL: http://localhost:8000
echo  Browser will open automatically in a few seconds.
echo  To stop the server: press Ctrl+C
echo.

rem ---- open browser after a short delay (server needs ~2s to boot) ----
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8000'"

"%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000

echo.
echo Server stopped.
pause
