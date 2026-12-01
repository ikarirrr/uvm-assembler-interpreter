# Run all project tests on Windows PowerShell.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m unittest discover -s tests -v
exit $LASTEXITCODE
