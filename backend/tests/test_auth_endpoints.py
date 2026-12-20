from app import create_app
from config import Config
from db import exercise_repo
from db.database import connect
from routes import auth as auth_routes


def _app(tmp_path, trusted_proxy_hops=0):
    test_config = type(
        "TestConfig",
        (Config,),
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE_PATH": tmp_path / "test.db",
            "REFERENCE_AUDIO_DIR": tmp_path / "reference",
            "PUBLIC_BASE_URL": "http://localhost:3000",
            "ALLOWED_ORIGINS": {"http://localhost:3000"},
            "COOKIE_SECURE": False,
            "TRUSTED_PROXY_HOPS": trusted_proxy_hops,
            "GOOGLE_CLIENT_ID": "",
            "GOOGLE_CLIENT_SECRET": "",
        },
    )
    return create_app(test_config)


def test_email_registration_login_logout_and_session_round_trip(tmp_path):
    client = _app(tmp_path).test_client()

    registered = client.post(
        "/api/auth/register",
        json={
            "email": "Talker@example.com",
            "password": "a-strong-password",
            "display_name": "Talker",
        },
    )
    assert registered.status_code == 200
    user = registered.get_json()["user"]
    assert user["email"] == "talker@example.com"
    assert user["display_name"] == "Talker"
    assert user["has_password"] is True
    assert "ttt_session=" in registered.headers["Set-Cookie"]
    assert "HttpOnly" in registered.headers["Set-Cookie"]
    assert "SameSite=Lax" in registered.headers["Set-Cookie"]
    assert client.get("/api/me").get_json()["user"]["id"] == user["id"]

    assert client.post(
        "/api/auth/register",
        json={"email": "talker@example.com", "password": "a-strong-password"},
    ).status_code == 409
    assert client.post(
        "/api/auth/login",
        json={"email": "talker@example.com", "password": "wrong-password"},
    ).status_code == 401

    assert client.post("/api/auth/logout").get_json() == {"ok": True}
    assert client.get("/api/me").get_json()["user"] is None

    signed_in = client.post(
        "/api/auth/login",
        json={"email": "TALKER@example.com", "password": "a-strong-password"},
    )
    assert signed_in.status_code == 200
    assert client.get("/api/me").get_json()["user"]["id"] == user["id"]


def test_registration_accepts_eight_character_password(tmp_path):
    client = _app(tmp_path).test_client()

    response = client.post(
        "/api/auth/register",
        json={"email": "eight@example.com", "password": "passw0rd"},
    )
    assert response.status_code == 200

    rejected = client.post(
        "/api/auth/register",
        json={"email": "seven@example.com", "password": "passw0r"},
    )
    assert rejected.status_code == 400


def test_login_throttle_persists_lockout_and_resets_after_success(tmp_path, monkeypatch):
    app = _app(tmp_path)
    client = app.test_client()
    registered = client.post(
        "/api/auth/register",
        json={"email": "throttle@example.com", "password": "strong-password"},
    )
    assert registered.status_code == 200

    now = [1_800_000_000.0]
    monkeypatch.setattr("services.auth.time.time", lambda: now[0])
    for delay in (0, 1, 2, 4, 8):
        now[0] += delay
        response = client.post(
            "/api/auth/login",
            json={"email": "throttle@example.com", "password": "incorrect-password"},
        )
        assert response.status_code == 401

    restarted_client = _app(tmp_path).test_client()
    locked = restarted_client.post(
        "/api/auth/login",
        json={"email": "throttle@example.com", "password": "strong-password"},
    )
    assert locked.status_code == 429
    assert locked.get_json()["error"]["message"] == "Email or password is incorrect."

    now[0] += 15 * 60
    signed_in = restarted_client.post(
        "/api/auth/login",
        json={"email": "throttle@example.com", "password": "strong-password"},
    )
    assert signed_in.status_code == 200

    after_reset = restarted_client.post(
        "/api/auth/login",
        json={"email": "throttle@example.com", "password": "incorrect-password"},
    )
    assert after_reset.status_code == 401


def test_login_throttle_uses_configured_proxy_client_ip(tmp_path, monkeypatch):
    app = _app(tmp_path, trusted_proxy_hops=1)
    client = app.test_client()
    forwarded_for = "203.0.113.8"
    registered = client.post(
        "/api/auth/register",
        json={"email": "proxy-user@example.com", "password": "strong-password"},
        environ_overrides={
            "REMOTE_ADDR": "10.0.0.1",
            "HTTP_X_FORWARDED_FOR": forwarded_for,
        },
    )
    assert registered.status_code == 200

    now = [1_800_000_000.0]
    monkeypatch.setattr("services.auth.time.time", lambda: now[0])
    for index, delay in enumerate((0, 1, 2, 4, 8), start=1):
        now[0] += delay
        response = client.post(
            "/api/auth/login",
            json={"email": f"unknown-{index}@example.com", "password": "wrong-password"},
            environ_overrides={
                "REMOTE_ADDR": f"10.0.0.{index}",
                "HTTP_X_FORWARDED_FOR": forwarded_for,
            },
        )
        assert response.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"email": "proxy-user@example.com", "password": "strong-password"},
        environ_overrides={
            "REMOTE_ADDR": "10.0.0.6",
            "HTTP_X_FORWARDED_FOR": forwarded_for,
        },
    )
    assert locked.status_code == 429


def test_practice_detail_and_user_status_are_available_to_guests(tmp_path):
    app = _app(tmp_path)
    db = connect(app.config["DATABASE_PATH"])
    try:
        exercise_id = exercise_repo.create_exercise(
            db, {"text": "Fresh fish fry.", "target_phonemes": ["f"]}
        )
    finally:
        db.close()

    client = app.test_client()
    detail = client.get(f"/api/exercises/{exercise_id}")
    assert detail.status_code == 200
    assert detail.get_json()["id"] == exercise_id
    assert client.get("/api/me").get_json() == {"user": None}


def test_unconfigured_google_provider_is_reported_and_rejected(tmp_path):
    client = _app(tmp_path).test_client()

    assert client.get("/api/auth/providers").get_json() == {
        "email": True,
        "google": False,
    }
    assert client.get("/api/auth/google/login").status_code == 503
    assert client.get("/api/auth/facebook/login").status_code == 503


def test_google_callback_creates_and_reuses_the_provider_identity(tmp_path, monkeypatch):
    class FakeGoogleClient:
        def authorize_access_token(self):
            return {
                "userinfo": {
                    "sub": "google-user-123",
                    "email": "google@example.com",
                    "email_verified": True,
                    "name": "Google User",
                }
            }

    monkeypatch.setattr(
        auth_routes, "_client", lambda provider: FakeGoogleClient() if provider == "google" else None
    )
    client = _app(tmp_path).test_client()

    with client.session_transaction() as oauth_session:
        oauth_session["oauth_next"] = "/progress"
    cancelled = client.get("/api/auth/google/callback?error=access_denied")
    assert cancelled.headers["Location"] == "http://localhost:3000/progress?error=google_failed"

    with client.session_transaction() as oauth_session:
        oauth_session["oauth_next"] = "/progress"
    first = client.get("/api/auth/google/callback")
    assert first.status_code == 302
    assert first.headers["Location"] == "http://localhost:3000/progress"
    first_user = client.get("/api/me").get_json()["user"]
    assert first_user["email"] == "google@example.com"
    assert first_user["display_name"] == "Google User"
    assert first_user["providers"] == ["google"]

    with client.session_transaction() as oauth_session:
        oauth_session["oauth_next"] = "/account"
    second = client.get("/api/auth/google/callback")
    assert second.headers["Location"] == "http://localhost:3000/account"
    assert client.get("/api/me").get_json()["user"]["id"] == first_user["id"]


def test_google_claim_revokes_sessions_from_unverified_email_registration(tmp_path, monkeypatch):
    class FakeGoogleClient:
        def authorize_access_token(self):
            return {
                "userinfo": {
                    "sub": "google-verified-owner",
                    "email": "claimed@example.com",
                    "email_verified": True,
                    "name": "Verified Owner",
                }
            }

    monkeypatch.setattr(
        auth_routes, "_client", lambda provider: FakeGoogleClient() if provider == "google" else None
    )
    app = _app(tmp_path)
    previous_session = app.test_client()
    registered = previous_session.post(
        "/api/auth/register",
        json={
            "email": "claimed@example.com",
            "password": "unverified-password",
            "display_name": "Unverified Name",
        },
    )
    assert registered.status_code == 200
    original_user_id = registered.get_json()["user"]["id"]

    verified_session = app.test_client()
    claimed = verified_session.get("/api/auth/google/callback")
    assert claimed.status_code == 302
    user = verified_session.get("/api/me").get_json()["user"]
    assert user["id"] == original_user_id
    assert user["display_name"] == "Verified Owner"
    assert user["has_password"] is False
    assert user["providers"] == ["google"]
    assert previous_session.get("/api/me").get_json()["user"] is None


