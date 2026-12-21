"""SQLite connection handling (standard-library sqlite3, no ORM)."""
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path) -> sqlite3.Connection:
    """Open a connection. Also used by the seed script, outside Flask."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["text"]
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite ignores FKs unless enabled
    return conn


def init_db(db_path) -> None:
    """Create tables if they don't exist yet (safe to run on every start)."""
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    finally:
        conn.close()


def get_db() -> sqlite3.Connection:
    """One connection per request, stored on Flask's `g` object."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_error=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app) -> None:
    init_db(app.config["DATABASE_PATH"])
    app.teardown_appcontext(close_db)