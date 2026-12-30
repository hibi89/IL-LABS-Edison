@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "EXTRA="
if exist "records\plan.json" set "EXTRA=--model-dir records"
python -B lab.py run %EXTRA% --open
if errorlevel 1 pause
