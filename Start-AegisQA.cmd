@echo off
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer is required and must be on PATH.
  pause
  exit /b 1
)
python "%~dp0Start-AegisQA.py"
if errorlevel 1 (pause & exit /b 1)
if not "%1"=="check" start "" "http://localhost:60638/#project-1"
