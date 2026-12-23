@echo off
setlocal
cd /d "%~dp0"
echo [NOVA Stocks] Creating virtual environment...
py -3 -m venv .venv
if errorlevel 1 goto :error
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :error
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo.
echo Installation completed. Run run.bat.
pause
exit /b 0
:error
echo Installation failed. Install Python 3.10+ and ensure the py launcher is available.
pause
exit /b 1
