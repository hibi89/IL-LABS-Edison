@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
python -B desk.py --open
if errorlevel 1 pause
