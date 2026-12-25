$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot

# 1. Start portable PostgreSQL if installed locally
$PgCtl = Join-Path $RootDir '.pgsql\pgsql\bin\pg_ctl.exe'
if (Test-Path -LiteralPath $PgCtl) {
    python (Join-Path $PSScriptRoot 'pg_control.py') start
}

# 2. Launch Flask backend and Vite frontend cleanly using python launcher
$Launcher = @"
import os, subprocess
from pathlib import Path
root = Path(r'$RootDir')
venv_py = root / 'backend' / '.venv' / 'Scripts' / 'python.exe'
py = str(venv_py) if venv_py.exists() else 'python'
subprocess.Popen(['cmd.exe', '/k', f'cd /d "{root / "backend"}" && "{py}" run.py'], creationflags=subprocess.CREATE_NEW_CONSOLE)
subprocess.Popen(['cmd.exe', '/k', f'cd /d "{root / "frontend"}" && npm run dev'], creationflags=subprocess.CREATE_NEW_CONSOLE)
print('Launched Flask API (http://127.0.0.1:5000) and Vite frontend (http://localhost:5173).')
"@

python -c $Launcher
