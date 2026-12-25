"""All SQL for users, sign-in identities and login sessions."""
from db.timeutil import iso_utc, utc_in_days, utc_now


def create_user(db, email, display_name, password_hash=None, email_verified=False) -> int:
    with db:
        row = db.execute(
            "INSERT INTO users (email, email_verified, display_name, password_hash) "
            "VALUES (?, ?, ?, ?) RETURNING id",
            (email, int(email_verified), display_name, password_hash),
        ).fetchone()
    return row["id"]


def get_user(db, user_id: int):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_user_by_email(db, email: str):
    return db.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()


def get_identity(db, provider: str, provider_user_id: str):
    return db.execute(
        "SELECT * FROM auth_identities WHERE provider = ? AND provider_user_id = ?",
        (provider, provider_user_id),
    ).fetchone()


def add_identity(db, user_id: int, provider: str, provider_user_id: str) -> None:
    with db:
        db.execute(
            "INSERT INTO auth_identities (user_id, provider, provider_user_id) VALUES (?, ?, ?)",
            (user_id, provider, provider_user_id),
        )


def list_providers(db, user_id: int) -> list:
    rows = db.execute(
        "SELECT provider FROM auth_identities WHERE user_id = ? ORDER BY provider", (user_id,)
    ).fetchall()
    return [row["provider"] for row in rows]


def set_display_name(db, user_id: int, display_name: str) -> None:
    with db:
        db.execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name, user_id))


def touch_login(db, user_id: int) -> None:
    with db:
        db.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now(), user_id))


def claim_unverified_account(
    db, user_id: int, provider: str, provider_user_id: str, display_name: str
) -> None:
    """The real owner proved the email (Google). Mark it verified and drop any password,
    because it may have been set by someone who did NOT own that email. Revoke
    existing sessions and link the verified identity in the same transaction."""
    with db:
        db.execute(
            "UPDATE users SET email_verified = 1, password_hash = NULL, display_name = ? "
            "WHERE id = ?",
            (display_name, user_id),
        )
        db.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))
        db.execute(
            "INSERT INTO auth_identities (user_id, provider, provider_user_id) VALUES (?, ?, ?)",
            (user_id, provider, provider_user_id),
        )


# ---- sessions ---------------------------------------------------------------

def create_session(db, token_hash: str, user_id: int, days: int) -> None:
    with db:
        db.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (utc_now(),))  # tidy up
        db.execute(
            "INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, user_id, utc_in_days(days)),
        )


def get_user_by_session(db, token_hash: str):
    return db.execute(
        "SELECT u.* FROM auth_sessions s JOIN users u ON u.id = s.user_id "
        "WHERE s.token_hash = ? AND s.expires_at > ?",
        (token_hash, utc_now()),
    ).fetchone()


def delete_session(db, token_hash: str) -> None:
    with db:
        db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))


# ---- deletion & output ------------------------------------------------------

def delete_user(db, user_id: int) -> None:
    """Deletes the user and, through ON DELETE CASCADE, their identities,
    sessions, attempts and attempt words."""
    with db:
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))


def to_public(db, row) -> dict:
    """The only user shape that ever leaves the server (never the password hash)."""
    return {
        "id": row["id"],
        "email": row["email"],
        "email_verified": bool(row["email_verified"]),
        "display_name": row["display_name"],
        "has_password": row["password_hash"] is not None,
        "providers": list_providers(db, row["id"]),
        "created_at": iso_utc(row["created_at"]),
    }
