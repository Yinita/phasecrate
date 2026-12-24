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
if "%~1"=="" (
  if "%PHASECRATE_BATCH%"=="1" (
    ".venv\Scripts\python.exe" dj.py batch
  ) else (
    ".venv\Scripts\python.exe" dj.py batch --listen
  )
) else (
  ".venv\Scripts\python.exe" dj.py batch %*
)
set "result=%errorlevel%"
if not "%PHASECRATE_BATCH%"=="1" pause
exit /b %result%
