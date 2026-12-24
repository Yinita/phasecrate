@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" (
  call setup.cmd --quiet
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" serve.py
if errorlevel 1 pause
