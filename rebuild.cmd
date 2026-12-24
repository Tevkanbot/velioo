@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONHASHSEED=0
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 exit /b 1
)
set "PATH=%CD%\.venv\Scripts;%PATH%"
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" build.py
exit /b %errorlevel%
