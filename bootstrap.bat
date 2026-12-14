@echo off
if not exist .venv\Scripts\python.exe (
 py -3.13 -m venv .venv || python -m venv .venv || exit /b 1
)
.venv\Scripts\python.exe -c "import sys;assert sys.version_info[:2]==(3,13) and sys.maxsize>2**32" || exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt
