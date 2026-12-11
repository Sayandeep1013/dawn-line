@echo off
rem Double-click to run Dawn Line. Starts a tiny local web server and opens your browser.
rem Close this window to stop the server.
cd /d "%~dp0site"
set "PY=D:\python\python.exe"
if not exist "%PY%" set "PY=python"
echo.
echo   Dawn Line is running at  http://localhost:8000
echo   Close this window to stop it.
echo.
start "" cmd /c "timeout /t 2 >nul & start "" http://localhost:8000"
"%PY%" -m http.server 8000 --bind 127.0.0.1
if errorlevel 1 (
  echo.
  echo   Could not start. Is port 8000 already in use, or is Python missing?
  pause
)
