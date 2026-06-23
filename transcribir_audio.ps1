param(
    [Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)]
    [string[]] $AudioArgs
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $ScriptDir ".venv\Scripts\python.exe"
$Transcriptor = Join-Path $ScriptDir "transcribir.py"

& $Python $Transcriptor @AudioArgs
exit $LASTEXITCODE
