import subprocess

from config import Config
from db.database import connect
from db.seed import EXERCISES, seed
from generate_reference_audio import generate_review_audio


def test_generated_audio_is_staged_until_manually_approved(tmp_path, monkeypatch):
    reference_dir = tmp_path / "reference"
    monkeypatch.setattr(Config, "DATABASE_PATH", tmp_path / "generation.db")
    monkeypatch.setattr(Config, "REFERENCE_AUDIO_DIR", reference_dir)
    seed()

    calls = []

    def fake_run(command, check):
        calls.append(command)
        if "piper_tts" in command:
            output_path = command[command.index("-f") + 1]
            with open(output_path, "wb") as output_file:
                output_file.write(b"generated wav")
        else:
            with open(command[-1], "wb") as output_file:
                output_file.write(b"generated mp3")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("generate_reference_audio.subprocess.run", fake_run)
    generate_review_audio("test-voice", tmp_path / "voices", "ffmpeg")

    pending_dir = reference_dir / "review_pending"
    assert all((pending_dir / item["audio_path"]).is_file() for item in EXERCISES)
    assert not any((reference_dir / item["audio_path"]).exists() for item in EXERCISES)
    assert len(calls) == len(EXERCISES) * 2

    reviewed_file = pending_dir / EXERCISES[0]["audio_path"]
    reviewed_file.replace(reference_dir / reviewed_file.name)
    generate_review_audio("test-voice", tmp_path / "voices", "ffmpeg")

    db = connect(Config.DATABASE_PATH)
    try:
        audio_path = db.execute(
            "SELECT audio_path FROM exercises WHERE text = ?",
            (EXERCISES[0]["text"],),
        ).fetchone()["audio_path"]
    finally:
        db.close()
    assert audio_path == EXERCISES[0]["audio_path"]
    assert len(calls) == len(EXERCISES) * 2
