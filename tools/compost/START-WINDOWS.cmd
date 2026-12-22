@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
py -3 -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
  py -3 launch.py
  goto end
)
python -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
  python launch.py
  goto end
)
echo Install Python 3.11 or newer from python.org with Tcl/Tk enabled, then reopen this launcher.
:end
if errorlevel 1 pause
