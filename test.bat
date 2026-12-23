@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo NOVA Stocks is not installed. Run install.bat first.
  pause
  exit /b 1
)
echo Running unit and GUI end-to-end tests...
".venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" -v
set TEST_RESULT=%ERRORLEVEL%
echo.
if not "%TEST_RESULT%"=="0" echo Some tests failed. Review the output above.
if "%TEST_RESULT%"=="0" echo All tests passed.
pause
exit /b %TEST_RESULT%
