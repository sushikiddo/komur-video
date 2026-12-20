@echo off
rem Komur Video uygulamasini baslatir ve tarayicida acar.
cd /d "%~dp0"
curl.exe --noproxy "*" -fsS --max-time 3 http://127.0.0.1:8765/api/local-voice >nul 2>nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:8765/"
    exit /b 0
)
python -m app.server
pause
