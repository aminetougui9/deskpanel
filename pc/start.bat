@echo off
cd /d "%~dp0"
title DeskPanel
if exist ".venv\ready3" goto run
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/
  echo Then run this file again.
  pause
  exit /b 1
)
echo Setting things up, this can take a few minutes...
%PY% -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto fail
echo ok> ".venv\ready3"
:run
rem pythonw runs DeskPanel without a window. Its messages go to deskpanel.log.
start "" ".venv\Scripts\pythonw.exe" server.py
exit /b
:fail
echo Setup did not finish. Check your internet connection and run this again.
pause
exit /b 1
