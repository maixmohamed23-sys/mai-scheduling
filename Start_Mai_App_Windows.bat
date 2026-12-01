@echo off
title Mai Scheduling Simulator
cd /d "%~dp0"
echo Starting Mai Scheduling Simulator...
set "PY="
rem Prefer Python 3.13 (the version the app was tested with), then 3.12, then any Python 3.
py -3.13 --version >nul 2>nul && set "PY=py -3.13"
if not defined PY py -3.12 --version >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY goto nopython
echo Using: %PY%
%PY% --version
if not exist ".venv\Scripts\python.exe" (
  echo First start: preparing the app. This takes a few minutes, only once.
  %PY% -m venv .venv || goto nopython
)
if not exist ".venv\installed.ok" (
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  echo ok> ".venv\installed.ok"
)
echo The app opens in your browser. Keep this window open while you use it; close it to stop the app.
".venv\Scripts\python.exe" -m streamlit run app.py
goto end
:nopython
echo.
echo Python 3.13 is needed. Install it from https://www.python.org/downloads/windows/
echo then double-click this file again.
pause
goto end
:fail
echo.
echo Installing the app failed. Check the internet connection and free disk space (about 1 GB), then try again.
echo If it fails again, delete the ".venv" folder here and send a screenshot of this window.
pause
:end
