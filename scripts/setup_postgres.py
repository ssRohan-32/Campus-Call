"""Extract and initialize portable PostgreSQL 17 inside .pgsql/ for CampusCall."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
PGSQL_DIR = ROOT_DIR / ".pgsql"
ZIP_PATH = PGSQL_DIR / "postgres-binaries.zip"
BIN_ROOT = PGSQL_DIR / "pgsql"
BIN_DIR = BIN_ROOT / "bin"
DATA_DIR = PGSQL_DIR / "data"
LOG_FILE = PGSQL_DIR / "postgres.log"


def load_env():
    load_dotenv(ROOT_DIR / ".env")
    load_dotenv(ROOT_DIR / "backend" / ".env", override=True)


def extract_binaries():
    if (BIN_DIR / "initdb.exe").exists():
        print(f"[pg-setup] Binaries already extracted at {BIN_DIR}")
        return
    if not ZIP_PATH.exists():
        raise FileNotFoundError(
            f"PostgreSQL archive not found at {ZIP_PATH}. "
            "Download postgresql-*-windows-x64-binaries.zip into .pgsql/postgres-binaries.zip first."
        )
    print(f"[pg-setup] Extracting {ZIP_PATH.name} into {PGSQL_DIR} ...")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(PGSQL_DIR)
    if not (BIN_DIR / "initdb.exe").exists():
        raise RuntimeError(f"Extraction finished but {BIN_DIR / 'initdb.exe'} was not found.")
    print("[pg-setup] Extraction complete.")


def init_cluster(pg_user: str, pg_password: str, pg_port: str):
    if (DATA_DIR / "PG_VERSION").exists():
        print(f"[pg-setup] Data directory already initialized at {DATA_DIR}")
        return
    print(f"[pg-setup] Initializing PostgreSQL cluster at {DATA_DIR} ...")
    PGSQL_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tmp:
        tmp.write(pg_password + "\n")
        pwfile = Path(tmp.name)
    try:
        cmd = [
            str(BIN_DIR / "initdb.exe"),
            "-D", str(DATA_DIR),
            "-U", "postgres",
            "--encoding=UTF8",
            "--locale=C",
            "--auth=scram-sha-256",
            f"--pwfile={pwfile}",
        ]
        subprocess.run(cmd, check=True)
    finally:
        pwfile.unlink(missing_ok=True)

    conf = DATA_DIR / "postgresql.conf"
    with conf.open("a", encoding="utf-8") as f:
        f.write("\n# CampusCall portable config\n")
        f.write("listen_addresses = '127.0.0.1'\n")
        f.write(f"port = {pg_port}\n")
        f.write("timezone = 'UTC'\n")
        f.write("max_connections = 50\n")
    print("[pg-setup] Cluster initialized and configured.")


def start_server():
    status = subprocess.run(
        [str(BIN_DIR / "pg_ctl.exe"), "-D", str(DATA_DIR), "status"],
        capture_output=True,
        text=True,
    )
    if status.returncode == 0:
        print("[pg-setup] PostgreSQL server is already running.")
        return
    print("[pg-setup] Starting PostgreSQL server ...")
    subprocess.run(
        [
            str(BIN_DIR / "pg_ctl.exe"),
            "-D", str(DATA_DIR),
            "-l", str(LOG_FILE),
            "-w",
            "start",
        ],
        check=True,
    )
    print("[pg-setup] PostgreSQL server started.")


def ensure_app_role_and_db(pg_user: str, pg_password: str, pg_db: str, pg_host: str, pg_port: str):
    env = os.environ.copy()
    env["PGPASSWORD"] = pg_password
    psql = str(BIN_DIR / "psql.exe")

    def run_sql(sql: str, dbname: str = "postgres"):
        return subprocess.run(
            [psql, "-h", pg_host, "-p", pg_port, "-U", "postgres", "-d", dbname, "-tAc", sql],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    safe_user = pg_user.replace('"', '""')
    safe_db = pg_db.replace('"', '""')
    safe_pw = pg_password.replace("'", "''")

    if pg_user != "postgres":
        role_exists = run_sql(f"SELECT 1 FROM pg_roles WHERE rolname = '{pg_user.replace(chr(39), chr(39)*2)}';")
        if role_exists != "1":
            run_sql(f'CREATE ROLE "{safe_user}" WITH LOGIN PASSWORD \'{safe_pw}\';')
            print(f"[pg-setup] Created role '{pg_user}'.")
        else:
            run_sql(f'ALTER ROLE "{safe_user}" WITH LOGIN PASSWORD \'{safe_pw}\';')
            print(f"[pg-setup] Role '{pg_user}' already exists (password synced).")

    db_exists = run_sql(f"SELECT 1 FROM pg_database WHERE datname = '{pg_db.replace(chr(39), chr(39)*2)}';")
    if db_exists != "1":
        run_sql(f'CREATE DATABASE "{safe_db}" OWNER "{safe_user}" ENCODING \'UTF8\';')
        print(f"[pg-setup] Created database '{pg_db}'.")
    else:
        print(f"[pg-setup] Database '{pg_db}' already exists.")


def main():
    # Allow running before python-dotenv is installed
    env_file = ROOT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

    pg_host = os.getenv("PGHOST", "127.0.0.1")
    pg_port = os.getenv("PGPORT", "5432")
    pg_db = os.getenv("PGDATABASE", "campuscall")
    pg_user = os.getenv("PGUSER", "campuscall")
    pg_password = os.getenv("PGPASSWORD", "campuscall_dev_pw")

    extract_binaries()
    init_cluster(pg_user, pg_password, pg_port)
    start_server()
    ensure_app_role_and_db(pg_user, pg_password, pg_db, pg_host, pg_port)

    # Optionally clean up large zip if requested
    if "--remove-zip" in sys.argv and ZIP_PATH.exists():
        ZIP_PATH.unlink()
        print("[pg-setup] Removed postgres-binaries.zip to save disk space.")

    print(f"[pg-setup] Ready! postgresql://{pg_user}:***@{pg_host}:{pg_port}/{pg_db}")


if __name__ == "__main__":
    main()
