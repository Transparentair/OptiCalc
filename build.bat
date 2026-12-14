@echo off
cd /d "%~dp0"
call bootstrap.bat || (pause & exit /b 1)
.venv\Scripts\python.exe -m pytest -q || (pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller -y --clean OptiCalc.spec || (pause & exit /b 1)
echo dist\OptiCalc\OptiCalc.exe
