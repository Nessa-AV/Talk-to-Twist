"""Generate review-only Piper MP3s for seeded exercises that lack audio.

Run from backend/: python generate_reference_audio.py --model en_US-lessac-medium
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from config import Config
from db.database import connect, init_db
from db.exercise_repo import set_audio_path_if_missing
from db.seed import EXERCISES


def generate_review_audio(model: str, data_dir: Path, ffmpeg: str) -> None:
    reference_dir = Config.REFERENCE_AUDIO_DIR
    pending_dir = reference_dir / "review_pending"
    pending_dir.mkdir(parents=True, exist_ok=True)

    init_db(Config.DATABASE_PATH)
    db = connect(Config.DATABASE_PATH)
    try:
        rows = {
            row["text"]: row
            for row in db.execute("SELECT id, text, audio_path FROM exercises")
        }
        missing = [item["text"] for item in EXERCISES if item["text"] not in rows]
        if missing:
            raise RuntimeError(
                "Seed the exercise database first with `python -m db.seed`."
            )

        for exercise in EXERCISES:
            row = rows.get(exercise["text"])

            filename = row["audio_path"] or exercise["audio_path"]
            if Path(filename).name != filename or not filename.lower().endswith(".mp3"):
                raise ValueError(f"Unsafe audio filename stored for exercise {row['id']}.")

            destination = reference_dir / filename
            if destination.is_file():
                set_audio_path_if_missing(db, row["id"], filename)
                print(f"Already present; kept existing MP3 for exercise {row['id']}.")
                continue

            review_file = pending_dir / filename
            if review_file.exists():
                print(f"Review already pending for exercise {row['id']}: {review_file}")
                continue

            with tempfile.TemporaryDirectory(prefix="piper_") as temp_dir:
                wav_path = Path(temp_dir) / "generated.wav"
                mp3_path = Path(temp_dir) / "generated.mp3"
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "piper_tts",
                        "-m",
                        model,
                        "--data-dir",
                        str(data_dir),
                        "-f",
                        str(wav_path),
                        "--",
                        exercise["text"],
                    ],
                    check=True,
                )
                subprocess.run(
                    [
                        ffmpeg,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-n",
                        "-i",
                        str(wav_path),
                        "-codec:a",
                        "libmp3lame",
                        "-q:a",
                        "2",
                        str(mp3_path),
                    ],
                    check=True,
                )
                try:
                    with review_file.open("xb") as output_file, mp3_path.open("rb") as input_file:
                        shutil.copyfileobj(input_file, output_file)
                except FileExistsError:
                    print(f"Review already pending for exercise {row['id']}: {review_file}")
                    continue
                except OSError:
                    review_file.unlink(missing_ok=True)
                    raise
            print(
                f"Generated review-only audio for exercise {row['id']}: {review_file}. "
                "Listen and review it before moving it into the reference folder."
            )
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Downloaded Piper voice name.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("models/piper"),
        help="Directory containing the manually downloaded Piper voice.",
    )
    parser.add_argument("--ffmpeg", default=Config.FFMPEG_BIN)
    args = parser.parse_args()
    generate_review_audio(args.model, args.data_dir, args.ffmpeg)


if __name__ == "__main__":
    main()
