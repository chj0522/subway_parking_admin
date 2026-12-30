param([string]$ProjectRef="hbvzouvjissprfzsiqtw")
$ErrorActionPreference="Stop"
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$uv=Join-Path $env:USERPROFILE '.local/bin/uv.exe'
if(-not (Test-Path -LiteralPath $uv)){throw 'uv.exe not found'}
& $uv run --python 3.13 python scripts/run_forecasts.py --project-ref $ProjectRef --publish
exit $LASTEXITCODE
