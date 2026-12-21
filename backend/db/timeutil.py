"""Small helpers so every timestamp in the database has the same format (UTC)."""
from datetime import datetime, timedelta, timezone

_FORMAT = "%Y-%m-%d %H:%M:%S"  # same as SQLite's CURRENT_TIMESTAMP


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime(_FORMAT)


def utc_in_days(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime(_FORMAT)


def iso_utc(value):
    """'2026-12-02 10:00:00' -> '2026-12-02T10:00:00Z' (parsed safely by every browser)."""
    return value.replace(" ", "T") + "Z" if value else None