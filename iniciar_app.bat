@echo off
setlocal

cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo No encuentro el entorno virtual. Ejecuta primero:
  echo python -m venv .venv
  echo .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)

start "" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
