def connect(_db_path=None) -> Database:
    """The argument is ignored; it stays so seed.py and other callers still work."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        # Names only, never values, so no password ends up in the logs.
        seen = [repr(name) for name in os.environ if "DATA" in name.upper()]
        raise RuntimeError(f"DATABASE_URL is not set. Similar names seen: {seen}")
    return Database(url)
