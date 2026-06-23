$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $ScriptDir ".venv\Scripts\pythonw.exe"
$App = Join-Path $ScriptDir "app.py"

if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "No encuentro el entorno virtual. Ejecuta primero:"
    Write-Host "python -m venv .venv"
    Write-Host ".\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    exit 1
}

Start-Process -FilePath $Python -ArgumentList "`"$App`"" -WindowStyle Hidden
