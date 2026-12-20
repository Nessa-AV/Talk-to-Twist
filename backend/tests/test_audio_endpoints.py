from app import create_app
from config import Config
from db import exercise_repo
from db.database import connect
from db.seed import EXERCISES


def _app(tmp_path):
    test_config = type(
        "TestConfig",
        (Config,),
        {
            "TESTING": True,
            "DATABASE_PATH": tmp_path / "test.db",
            "REFERENCE_AUDIO_DIR": tmp_path / "reference",
            "ADMIN_TOKEN": "test-token",
        },
    )
    return create_app(test_config)


def test_numbered_reference_audio_is_resolved_by_exercise_id_and_hidden(tmp_path):
    app = _app(tmp_path)
    reference_dir = app.config["REFERENCE_AUDIO_DIR"]
    db = connect(app.config["DATABASE_PATH"])
    expected = {}
    try:
        for number, exercise in enumerate(EXERCISES, start=1):
            filename = exercise["audio_path"]
            payload = f"mp3 for exercise {number}".encode()
            exercise_id = exercise_repo.create_exercise(
                db,
                {
                    "text": exercise["text"],
                    "difficulty": exercise["difficulty"],
                    "description": exercise["description"],
                    "target_phonemes": exercise["target_phonemes"],
                    "audio_path": filename,
                },
            )
            (reference_dir / filename).write_bytes(payload)
            expected[exercise_id] = payload
    finally:
        db.close()

    client = app.test_client()
    exercise_list = client.get("/api/exercises").get_json()["exercises"]
    assert len(exercise_list) == 11
    assert all("audio_path" not in item and "number" not in item for item in exercise_list)
    for exercise_id, payload in expected.items():
        response = client.get(f"/api/exercises/{exercise_id}/audio")
        assert response.status_code == 200
        assert response.data == payload


def test_admin_auth_and_analyze_rate_limits_are_enforced(tmp_path):
    app = _app(tmp_path)
    client = app.test_client()

    assert client.post("/api/admin/exercises").status_code == 401
    for _ in range(9):
        assert client.post("/api/admin/exercises").status_code == 401
    assert client.post("/api/admin/exercises").status_code == 429
    for _ in range(20):
        assert client.post("/api/analyze").status_code == 400
    limited = client.post("/api/analyze")
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] in {"too_many_requests", "rate_limit_exceeded"}


def test_flask_cookie_security_defaults_are_set(tmp_path):
    app = _app(tmp_path)
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    production_config = type(
        "ProductionTestConfig",
        (Config,),
        {
            "TESTING": True,
            "DATABASE_PATH": tmp_path / "production.db",
            "REFERENCE_AUDIO_DIR": tmp_path / "production-reference",
            "SESSION_COOKIE_SECURE": True,
        },
    )
    production_app = create_app(production_config)
    assert production_app.config["SESSION_COOKIE_SECURE"] is True


def test_production_configuration_requires_secret_and_forces_secure_cookies(tmp_path):
    insecure_config = type(
        "ProductionConfig",
        (Config,),
        {
            "APP_ENV": "production",
            "SECRET_KEY": "release-test-secret",
            "DATABASE_PATH": tmp_path / "production.db",
            "REFERENCE_AUDIO_DIR": tmp_path / "production-reference",
            "COOKIE_SECURE": False,
            "DEBUG": True,
        },
    )
    production_app = create_app(insecure_config)
    assert production_app.debug is False
    assert production_app.config["COOKIE_SECURE"] is True
    assert production_app.config["SESSION_COOKIE_SECURE"] is True

    missing_secret_config = type(
        "ProductionConfigWithoutSecret",
        (insecure_config,),
        {"SECRET_KEY": ""},
    )
    try:
        create_app(missing_secret_config)
    except RuntimeError as error:
        assert str(error) == "SECRET_KEY must be configured in production."
    else:
        raise AssertionError("Production startup must fail when SECRET_KEY is missing.")
