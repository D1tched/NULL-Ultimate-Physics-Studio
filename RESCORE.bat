@echo off
setlocal
cd /d "%~dp0"
py -3.11 -c "import sys" >nul 2>nul
if not errorlevel 1 (
 py -3.11 "%~dp0rescore.py" %*
 goto :done
)
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
 py -3 "%~dp0rescore.py" %*
 goto :done
)
python "%~dp0rescore.py" %*
:done
pause
