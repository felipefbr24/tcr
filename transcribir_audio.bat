@echo off
setlocal

if "%~1"=="" (
  echo Uso: transcribir_audio.bat "ruta\audio.mp3"
  exit /b 1
)

call "%~dp0.venv\Scripts\activate.bat"
python "%~dp0transcribir.py" %*
