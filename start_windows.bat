@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>&1
  if %errorlevel% equ 0 (py -3 -m venv .venv) else (python -m venv .venv)
)
if not exist ".venv\Scripts\python.exe" (
  echo [Exhibit OS] Python virtual environment could not be created.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import fastapi, shapely, ezdxf, jsonschema" >nul 2>&1
if errorlevel 1 (
  echo [Exhibit OS] Installing dependencies into local .venv...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (pause & exit /b 1)
)
echo [Exhibit OS] Running at http://127.0.0.1:8765/general
echo [Exhibit OS] Stop with Ctrl+C.
".venv\Scripts\python.exe" app.py
pause
