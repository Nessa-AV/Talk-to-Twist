from config import Config
from db.database import connect
from db.seed import EXERCISES, seed


def test_seed_associates_existing_numbered_audio_without_changing_ids(tmp_path, monkeypatch):
    reference_dir = tmp_path / "reference"
    monkeypatch.setattr(Config, "DATABASE_PATH", tmp_path / "seed.db")
    monkeypatch.setattr(Config, "REFERENCE_AUDIO_DIR", reference_dir)

    seed()
    db = connect(Config.DATABASE_PATH)
    try:
        before = {
            row["text"]: row["id"]
            for row in db.execute("SELECT id, text FROM exercises")
        }
    finally:
        db.close()

    reference_dir.mkdir(parents=True, exist_ok=True)
    for exercise in EXERCISES:
        (reference_dir / exercise["audio_path"]).write_bytes(b"mp3")
    seed()

    db = connect(Config.DATABASE_PATH)
    try:
        after = {
            row["text"]: (row["id"], row["audio_path"])
            for row in db.execute("SELECT id, text, audio_path FROM exercises")
        }
    finally:
        db.close()

    assert len(after) == 11
    for exercise in EXERCISES:
        exercise_id, audio_path = after[exercise["text"]]
        assert exercise_id == before[exercise["text"]]
        assert audio_path == exercise["audio_path"]
