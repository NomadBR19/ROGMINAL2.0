@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 goto python
py -3 tools\launch.py %*
goto done
:python
where python >nul 2>nul
if errorlevel 1 goto missing
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 goto missing
python tools\launch.py %*
:done
set "result=%ERRORLEVEL%"
if not "%result%"=="0" pause
exit /b %result%
:missing
echo Python 3.11 ou plus recent est necessaire : https://www.python.org/downloads/windows/
pause
exit /b 1
