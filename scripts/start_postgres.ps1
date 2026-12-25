$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
python (Join-Path $PSScriptRoot 'pg_control.py') start
