"""Initialize the CampusCall PostgreSQL schema and optionally load seed data."""
from __future__ import annotations

import sys
from pathlib import Path
import psycopg

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import Config  # noqa: E402
from db.seed import seed_database  # noqa: E402

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


def apply_schema(database_url: str):
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with psycopg.connect(database_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
    print("[init-db] Schema applied successfully.")


def main():
    no_seed = "--no-seed" in sys.argv
    reset = "--reset" in sys.argv
    db_url = Config.DATABASE_URL

    if reset:
        with psycopg.connect(db_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
        print("[init-db] Existing public schema cleared (--reset).")

    apply_schema(db_url)
    if not no_seed:
        seed_database(db_url)
    print("[init-db] Done.")


if __name__ == "__main__":
    main()
