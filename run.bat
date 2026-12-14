@echo off
cd /d "%~dp0"
if exist dist\OptiCalc\OptiCalc.exe (
 start "" "dist\OptiCalc\OptiCalc.exe"
 exit /b
)
call bootstrap.bat || (pause & exit /b 1)
.venv\Scripts\python.exe main.py
if errorlevel 1 pause
