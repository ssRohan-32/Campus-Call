from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_pool: ConnectionPool | None = None


def init_pool(database_url: str):
    global _pool
    if _pool is not None:
        return _pool
    _pool = ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=15,
        timeout=10,
        kwargs={
            "row_factory": dict_row,
            "autocommit": False,
            "connect_timeout": 5,
        },
        open=True,
    )
    return _pool


def close_pool():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def get_pool() -> ConnectionPool:
    if _pool is None:
        raise RuntimeError("Database connection pool is not initialized.")
    return _pool


@contextmanager
def get_conn():
    with get_pool().connection() as conn:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def fetch_one(sql: str, params=None, conn=None):
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()
    with get_conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()


def fetch_all(sql: str, params=None, conn=None):
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()
    with get_conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()


def execute(sql: str, params=None, conn=None):
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.rowcount
    with get_conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.rowcount


def execute_returning(sql: str, params=None, conn=None):
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()
    with get_conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()


def health_check() -> bool:
    try:
        row = fetch_one("SELECT 1 AS ok")
        return bool(row and row["ok"] == 1)
    except psycopg.Error:
        return False
