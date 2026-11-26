@echo off
rem Komur Video uygulamasini baslatir ve tarayicida acar.
cd /d "%~dp0"
python -m app.server
pause
