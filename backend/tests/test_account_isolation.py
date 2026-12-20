from io import BytesIO
import wave

from app import create_app
from config import Config
from db import exercise_repo
from db.database import connect
from routes import analysis as analysis_routes
from services.providers.base import RecognitionResult, RecognizedWord


def _app(tmp_path):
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
            "MIN_USER_AUDIO_SECONDS": 0.1,
            "MIN_RECOGNITION_CONFIDENCE": 0.5,
            "MIN_TEXT_SIMILARITY": 35,
        },
    )
    return create_app(test_config)


def test_two_accounts_cannot_read_or_change_each_others_data(tmp_path, monkeypatch):
    app = _app(tmp_path)

    class TestRecognizer:
        def is_ready(self):
            return True

        def recognize(self, wav_path):
            with wave.open(str(wav_path), "rb") as wav_file:
                assert wav_file.getframerate() == 16000
                assert wav_file.getnchannels() == 1
                assert wav_file.getsampwidth() == 2
            return RecognitionResult(
                engine="test",
                words=[
                    RecognizedWord("hello", 0.1, 0.25, 0.99),
                    RecognizedWord("world", 0.3, 0.5, 0.99),
                    RecognizedWord("again", 0.55, 0.8, 0.99),
                ],
            )

    def convert_upload_to_wav(source, destination, ffmpeg_bin):
        assert source.stat().st_size > 0
        assert source.suffix == ".webm"
        assert ffmpeg_bin
        with wave.open(str(destination), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(b"\0\0" * 16000)

    app.extensions["recognizer"] = TestRecognizer()
    monkeypatch.setattr(analysis_routes.audio, "convert_to_wav", convert_upload_to_wav)

    db = connect(app.config["DATABASE_PATH"])
    try:
        alice_exercise_id = exercise_repo.create_exercise(db, {"text": "hello world"})
        bob_exercise_id = exercise_repo.create_exercise(db, {"text": "hello world again"})
    finally:
        db.close()

    alice_client = app.test_client()
    bob_client = app.test_client()
    alice_password = "alice-test-password"
    bob_password = "bob-test-password"
    alice = alice_client.post(
        "/api/auth/register",
        json={"email": "alice@example.test", "password": alice_password, "display_name": "Alice"},
    ).get_json()["user"]
    bob = bob_client.post(
        "/api/auth/register",
        json={"email": "bob@example.test", "password": bob_password, "display_name": "Bob"},
    ).get_json()["user"]

    def submit_recording(client, exercise_id):
        return client.post(
            "/api/analyze",
            data={
                "exercise_id": str(exercise_id),
                "audio": (BytesIO(b"test browser recording"), "recording.webm", "audio/webm"),
            },
            content_type="multipart/form-data",
        )

    alice_result = submit_recording(alice_client, alice_exercise_id)
    bob_result = submit_recording(bob_client, bob_exercise_id)
    assert alice_result.status_code == 200
    assert alice_result.get_json()["attempt_saved"] is True
    assert bob_result.status_code == 200
    assert bob_result.get_json()["attempt_saved"] is True

    alice_id = alice["id"]
    bob_id = bob["id"]
    assert alice_client.get(f"/api/me?user_id={bob_id}").get_json()["user"]["id"] == alice_id
    assert bob_client.get(f"/api/me?user_id={alice_id}").get_json()["user"]["id"] == bob_id
    alice_progress = alice_client.get(f"/api/me/progress?user_id={bob_id}").get_json()
    bob_progress = bob_client.get(f"/api/me/progress?user_id={alice_id}").get_json()
    assert [item["text"] for item in alice_progress["exercises"]] == ["hello world"]
    assert [item["text"] for item in bob_progress["exercises"]] == ["hello world again"]

    alice_export = alice_client.get(f"/api/me/export?user_id={bob_id}").get_json()
    assert alice_export["account"]["id"] == alice_id
    assert [item["exercise_text"] for item in alice_export["attempts"]] == ["hello world"]

    updated = alice_client.patch(
        f"/api/me?user_id={bob_id}",
        json={"user_id": bob_id, "display_name": "Alice Updated"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["user"]["id"] == alice_id
    assert bob_client.get("/api/me").get_json()["user"]["display_name"] == "Bob"

    switched = alice_client.post("/api/auth/logout")
    assert switched.status_code == 200
    assert alice_client.get("/api/me").get_json()["user"] is None
    login = alice_client.post(
        "/api/auth/login",
        json={"email": "bob@example.test", "password": bob_password},
    )
    assert login.status_code == 200
    assert alice_client.get("/api/me").get_json()["user"]["id"] == bob_id
    switched_progress = alice_client.get("/api/me/progress").get_json()
    assert [item["text"] for item in switched_progress["exercises"]] == ["hello world again"]

    cleared = bob_client.delete(
        f"/api/me/progress?user_id={alice_id}&attempt_id=1",
        json={"user_id": alice_id},
    )
    assert cleared.status_code == 200
    assert bob_client.get("/api/me/progress").get_json()["totals"]["attempts"] == 0

    deleted = bob_client.delete(
        f"/api/me?user_id={alice_id}",
        json={"confirmation": "DELETE", "password": bob_password, "user_id": alice_id},
    )
    assert deleted.status_code == 200
    assert bob_client.get("/api/me").get_json()["user"] is None

    alice_relogin = app.test_client()
    assert alice_relogin.post(
        "/api/auth/login",
        json={"email": "alice@example.test", "password": alice_password},
    ).status_code == 200
    assert alice_relogin.get("/api/me").get_json()["user"]["display_name"] == "Alice Updated"
    surviving_export = alice_relogin.get("/api/me/export").get_json()
    assert surviving_export["account"]["id"] == alice_id
    assert [item["exercise_text"] for item in surviving_export["attempts"]] == ["hello world"]
