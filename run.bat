@echo off
cd /d "%~dp0"
set /p VERSION=<VERSION
if exist dist\OptiCalc\OptiCalc.exe (
 start "" dist\OptiCalc\OptiCalc.exe
 exit /b
)
if exist "dist\v%VERSION%\OptiCalc\OptiCalc.exe" (
 start "" "dist\v%VERSION%\OptiCalc\OptiCalc.exe"
 exit /b
)
call bootstrap.bat || (pause & exit /b 1)
.venv\Scripts\python.exe main.py
if errorlevel 1 pause
