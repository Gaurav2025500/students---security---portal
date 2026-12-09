@echo off
REM Double-click this file. First run sets everything up (a few minutes); next runs start in seconds.
cd /d "%~dp0"

if exist .venv\Scripts\python.exe goto run

set PY=
py -3.10 --version >nul 2>&1 && set PY=py -3.10
if not defined PY py -3.11 --version >nul 2>&1 && set PY=py -3.11
if not defined PY py -3.12 --version >nul 2>&1 && set PY=py -3.12
if not defined PY (
  echo.
  echo Python 3.10, 3.11 or 3.12 was not found. Install Python 3.10 from python.org
  echo and tick "Add python.exe to PATH", then run this file again.
  echo (Python 3.13 / 3.14 are too new for the face libraries.)
  pause
  exit /b 1
)
echo Using %PY%
echo Creating Python environment, please wait...
%PY% -m venv .venv
if errorlevel 1 ( echo Could not create the environment. & pause & exit /b 1 )
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 ( echo Install failed. Check your internet and run this file again. & rmdir /s /q .venv & pause & exit /b 1 )
goto start

:run
call .venv\Scripts\activate.bat

:start
echo.
python --version
python backend\run.py
pause
