"""Run PostgreSQL temporarily, apply security migration, and execute full pytest suite."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
PG = ROOT / ".pgsql" / "pgsql" / "bin" / "postgres.exe"
DATA = ROOT / ".pgsql" / "data"


def main():
    proc = subprocess.Popen(
        [str(PG), "-D", str(DATA)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait until pg_isready reports PostgreSQL is accepting connections
        pg_isready = ROOT / ".pgsql" / "pgsql" / "bin" / "pg_isready.exe"
        for _ in range(30):
            r = subprocess.run([str(pg_isready), "-h", "127.0.0.1", "-p", "5432"], capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(1)
        print("[verify] Running migrate_security.py ...")
        subprocess.run([str(PY), str(ROOT / "backend" / "db" / "migrate_security.py")], check=True)
        print("[verify] Running pytest suites ...")
        subprocess.run(
            [
                str(PY), "-m", "pytest",
                "tests/test_crypto.py",
                "tests/test_security_integration.py",
                "tests/test_workflow.py",
                "-v",
            ],
            cwd=str(ROOT / "backend"),
            check=True,
        )
        print("[verify] ALL TESTS PASSED!")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
