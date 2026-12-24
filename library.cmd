@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" (
  call setup.cmd --quiet
  if errorlevel 1 goto failed
)
if not exist "private\library.json" (
  if "%~1"=="" (
    echo Drag a music folder onto library.cmd to index it once.
    goto failed
  )
  ".venv\Scripts\python.exe" dj.py library --index "%~1" --page
  if errorlevel 1 goto failed
) else (
  ".venv\Scripts\python.exe" dj.py library --refresh --page
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" serve.py --library
if not errorlevel 1 exit /b 0
:failed
pause
exit /b 1
