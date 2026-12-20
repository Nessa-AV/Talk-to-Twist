"""Authentication helpers: input checks, password hashing, server-side sessions, CSRF guard."""
import hashlib
import hmac
import re
import secrets
import time
from functools import wraps
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import current_app, g, request

from db import user_repo
from db.database import get_db
from errors import ApiError

SESSION_COOKIE = "ttt_session"
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_SECONDS = 15 * 60

_hasher = PasswordHasher()
# Used so a login for an unknown email takes about as long as a real one.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---- input checks -------------------------------------------------------------

def json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Send a JSON object as the request body.")
    return data


def clean_email(value) -> str:
    email = value.strip().lower() if isinstance(value, str) else ""
    if len(email) > 254 or not _EMAIL_RE.match(email):
        raise ApiError(400, "invalid_email", "Enter a valid email address.")
    return email


def clean_password(value, email: str) -> str:
    if not isinstance(value, str) or not 8 <= len(value) <= 128:
        raise ApiError(400, "invalid_password", "Password must be 8 to 128 characters.")
    if value.lower() == email:
        raise ApiError(400, "weak_password", "Password can’t be the same as your email.")
    return value


def clean_display_name(value, fallback: str) -> str:
    name = " ".join(value.split()) if isinstance(value, str) else ""
    return name[:50] or fallback[:50]


def safe_next_path(raw, default: str = "/") -> str:
    """Only allow a local path like /account. Blocks open redirects such as //evil.com."""
    if (
        not isinstance(raw, str)
        or not raw.startswith("/")
        or raw.startswith("//")
        or len(raw) > 200
        or "\\" in raw
        or any(ord(char) < 32 for char in raw)
    ):
        return default
    parsed = urlparse(raw)
    return default if parsed.scheme or parsed.netloc else raw


# ---- passwords ----------------------------------------------------------------

def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def burn_password_check(password: str) -> None:
    verify_password(_DUMMY_HASH, password)


def _login_bucket_hash(bucket_type: str, value: str) -> str:
    key = current_app.config["SECRET_KEY"].encode("utf-8")
    message = f"{bucket_type}:{value}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _login_buckets(email: str) -> tuple:
    remote_address = request.remote_addr or "unknown"
    return (
        ("account", _login_bucket_hash("account", email)),
        ("ip", _login_bucket_hash("ip", remote_address)),
    )


def reserve_login_attempt(email: str) -> bool:
    """Persistently reserve an attempt, enforcing account and source-IP cooldowns."""
    db = get_db()
    now = time.time()
    buckets = _login_buckets(email)
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("DELETE FROM login_attempts WHERE updated_at < ?", (now - 86400,))
        rows = [
            db.execute(
                "SELECT failure_count, next_attempt_at, locked_until "
                "FROM login_attempts WHERE bucket_type = ? AND bucket_hash = ?",
                bucket,
            ).fetchone()
            for bucket in buckets
        ]
        if any(
            row
            and (
                (row["locked_until"] is not None and row["locked_until"] > now)
                or row["next_attempt_at"] > now
            )
            for row in rows
        ):
            db.rollback()
            return False

        for bucket, row in zip(buckets, rows):
            failure_count = row["failure_count"] if row else 0
            if row and row["locked_until"] is not None and row["locked_until"] <= now:
                failure_count = 0
            failure_count = min(failure_count + 1, LOGIN_MAX_FAILURES)
            locked_until = now + LOGIN_LOCK_SECONDS if failure_count == LOGIN_MAX_FAILURES else None
            delay = min(2 ** (failure_count - 2), 8) if failure_count > 1 else 0
            next_attempt_at = locked_until or now + delay
            db.execute(
                """
                INSERT INTO login_attempts
                    (bucket_type, bucket_hash, failure_count, next_attempt_at, locked_until, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(bucket_type, bucket_hash) DO UPDATE SET
                    failure_count = excluded.failure_count,
                    next_attempt_at = excluded.next_attempt_at,
                    locked_until = excluded.locked_until,
                    updated_at = excluded.updated_at
                """,
                (*bucket, failure_count, next_attempt_at, locked_until, now),
            )
        db.commit()
    finally:
        if db.in_transaction:
            db.rollback()
    return True


def reset_login_attempts(email: str) -> None:
    db = get_db()
    buckets = _login_buckets(email)
    db.execute(
        """
        DELETE FROM login_attempts
        WHERE (bucket_type = ? AND bucket_hash = ?)
           OR (bucket_type = ? AND bucket_hash = ?)
        """,
        (*buckets[0], *buckets[1]),
    )


# ---- sessions -----------------------------------------------------------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def start_session(response, user_id: int):
    """Create a session in the DB and set the cookie on `response`."""
    cfg = current_app.config
    token = secrets.token_urlsafe(32)
    db = get_db()
    user_repo.create_session(db, _token_hash(token), user_id, cfg["SESSION_DAYS"])
    user_repo.touch_login(db, user_id)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=cfg["SESSION_DAYS"] * 86400,
        httponly=True,  # JavaScript can't read it
        secure=cfg["COOKIE_SECURE"],  # HTTPS only in production
        samesite="Lax",
        path="/",
    )
    return response


def clear_session_cookie(response):
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=current_app.config["COOKIE_SECURE"],
        httponly=True,
        samesite="Lax",
    )
    return response


def end_session(response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        user_repo.delete_session(get_db(), _token_hash(token))
    return clear_session_cookie(response)


def current_user():
    """The signed-in user row, or None (guests). Cached for the request."""
    if "current_user" not in g:
        token = request.cookies.get(SESSION_COOKIE)
        g.current_user = (
            user_repo.get_user_by_session(get_db(), _token_hash(token)) if token else None
        )
    return g.current_user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            raise ApiError(401, "not_signed_in", "Please sign in to continue.")
        return view(*args, **kwargs)

    return wrapper


# ---- CSRF guard ---------------------------------------------------------------

def check_origin() -> None:
    """Browsers always send Origin on cross-site writes. If it isn't ours, refuse.
    (curl and servers send no Origin; those requests aren't affected.)"""
    origin = request.headers.get("Origin")
    if origin and origin.rstrip("/") not in current_app.config["ALLOWED_ORIGINS"]:
        raise ApiError(403, "bad_origin", "Request blocked: unexpected origin.")