@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
where ffmpeg.exe >nul 2>nul
if errorlevel 1 (
  echo FFmpeg is required. Install a full build and add it to PATH first.
  goto failed
)
where uv.exe >nul 2>nul
if errorlevel 1 goto python
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 .venv
  if errorlevel 1 goto failed
)
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
if errorlevel 1 goto failed
goto weights
:python
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m ensurepip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:weights
".venv\Scripts\python.exe" dj.py setup
if errorlevel 1 goto failed
".venv\Scripts\python.exe" dj.py doctor
if errorlevel 1 goto failed
echo Ready. Open studio.cmd or put your audio in inbox and run make.cmd.
if /i not "%~1"=="--quiet" pause
exit /b 0
:failed
echo Setup did not complete. Check the message above and README.md.
if /i not "%~1"=="--quiet" pause
exit /b 1
