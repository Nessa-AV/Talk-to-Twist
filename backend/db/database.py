"""PostgreSQL (Neon) connection with the same small interface sqlite3 had."""
import os
import sqlite3

import psycopg
from flask import g
from psycopg.rows import dict_row


class Database:
    def __init__(self, url: str):
        self._conn = psycopg.connect(
            url, autocommit=True, row_factory=dict_row, prepare_threshold=None
        )
        self._transactions = []

    def _run(self, method: str, sql: str, params):
        cursor = self._conn.cursor()
        try:
            # The repos use ? placeholders; psycopg expects %s.
            getattr(cursor, method)(sql.replace("?", "%s"), params)
        except psycopg.IntegrityError as error:
            # Existing "except sqlite3.IntegrityError" blocks keep working.
            raise sqlite3.IntegrityError(str(error)) from error
        return cursor

    def execute(self, sql: str, params=()):
        return self._run("execute", sql, params)

    def executemany(self, sql: str, rows):
        return self._run("executemany", sql, rows)

    def __enter__(self):
        transaction = self._conn.transaction()
        transaction.__enter__()
        self._transactions.append(transaction)
        return self

    def __exit__(self, exc_type, exc, traceback):
        return self._transactions.pop().__exit__(exc_type, exc, traceback)

    def commit(self):
        pass  # autocommit is on; "with db:" handles transactions

    def close(self):
        self._conn.close()


def connect(_db_path=None) -> Database:
    """The argument is ignored; it stays so seed.py and other callers still work."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        # Names only, never values, so no password ends up in the logs.
        seen = [repr(name) for name in os.environ if "DATA" in name.upper()]
        raise RuntimeError(f"DATABASE_URL is not set. Similar names seen: {seen}")
    return Database(url)


def init_db(_db_path=None) -> None:
    """Tables were created in Neon; fail at startup if they are not reachable."""
    db = connect()
    try:
        db.execute("SELECT 1 FROM exercises LIMIT 1")
    finally:
        db.close()


def get_db() -> Database:
    """One connection per request, stored on Flask's `g` object."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_error=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app) -> None:
    init_db()
    app.teardown_appcontext(close_db)
