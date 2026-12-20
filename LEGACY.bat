@echo off
setlocal
cd /d "%~dp0"
set "SCRIPT=app.py"
set "ARG="
if /I "%~1"=="--check" (
 set "SCRIPT=cli.py"
 set "ARG=--check"
)
if /I "%~1"=="--test" set "SCRIPT=tests\test_core.py"
rem Reuse installed Python; never install or alter environments.
py -3.11 -c "import tkinter" >nul 2>nul
if not errorlevel 1 (
 py -3.11 "%~dp0%SCRIPT%" %ARG%
 goto :done
)
py -3 -c "import tkinter" >nul 2>nul
if not errorlevel 1 (
 py -3 "%~dp0%SCRIPT%" %ARG%
 goto :done
)
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
 "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "%~dp0%SCRIPT%" %ARG%
 goto :done
)
python -c "import tkinter" >nul 2>nul
if not errorlevel 1 (
 python "%~dp0%SCRIPT%" %ARG%
 goto :done
)
echo Python with tkinter was not found. Enter an existing python.exe path, NOT a folder:
set /p "PYEXE=Path: "
set "PYEXE=%PYEXE:"=%"
if not exist "%PYEXE%" (
 echo File not found. See README.md.
 pause
 exit /b 1
)
"%PYEXE%" "%~dp0%SCRIPT%" %ARG%
:done
if errorlevel 1 pause
