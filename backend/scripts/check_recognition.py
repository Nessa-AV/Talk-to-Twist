"""Exercise guided/free Vosk recognition against the local reference recordings.

Run from backend/: python -m scripts.check_recognition
"""
import random
import sqlite3
import struct
import tempfile
import wave
from pathlib import Path

from config import Config
from services.analyzer import AnalysisSettings, analyze_recording
from services.audio import convert_to_wav, wav_duration_seconds
from services.providers.base import RecognitionResult, RecognizedWord
from services.providers.vosk_provider import VoskRecognizer
from services.validation.text_validator import RapidFuzzTextValidator


def _settings() -> AnalysisSettings:
    return AnalysisSettings(
        min_confidence=Config.MIN_RECOGNITION_CONFIDENCE,
        min_similarity=Config.MIN_TEXT_SIMILARITY,
        pause_threshold_seconds=Config.PAUSE_THRESHOLD_SECONDS,
        min_word_confidence=Config.MIN_WORD_CONFIDENCE,
        max_confusables_per_word=Config.MAX_CONFUSABLES_PER_WORD,
        guided_inflation_min_similarity=Config.GUIDED_INFLATION_MIN_SIMILARITY,
        guided_inflation_max_free_similarity=Config.GUIDED_INFLATION_MAX_FREE_SIMILARITY,
        guided_inflation_max_confidence=Config.GUIDED_INFLATION_MAX_CONFIDENCE,
    )


def _load_exercises() -> list:
    connection = sqlite3.connect(Config.DATABASE_PATH)
    try:
        rows = connection.execute(
            "SELECT id, text, audio_path FROM exercises WHERE audio_path IS NOT NULL ORDER BY id"
        ).fetchall()
    finally:
        connection.close()

    exercises = []
    for exercise_id, text, audio_path in rows:
        filename = Path(audio_path)
        if filename.name != audio_path or filename.suffix.lower() != ".mp3":
            raise RuntimeError(f"Exercise {exercise_id} has an unsafe reference audio filename.")
        reference = Config.REFERENCE_AUDIO_DIR / filename
        if not reference.is_file():
            raise RuntimeError(f"Reference audio is missing for exercise {exercise_id}: {reference}")
        exercises.append({"id": exercise_id, "text": text, "audio": reference})
    if not exercises:
        raise RuntimeError("No exercises with reference MP3s were found in the configured database.")
    return exercises


def _write_noise(path: Path, silent: bool) -> None:
    randomizer = random.Random(731)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        samples = [0] * 48000 if silent else [randomizer.randint(-16, 16) for _ in range(48000)]
        wav_file.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def _result_row(label: str, expected_text: str, wav_path: Path, duration: float, recognizer, validator, settings):
    result = analyze_recording(
        expected_text=expected_text,
        wav_path=wav_path,
        recording_duration=duration,
        recognizer=recognizer,
        validator=validator,
        settings=settings,
    )
    text_match = result["text_match"]
    free_words = result["recognition"].get("free_transcript", "")
    free_match = validator.validate(expected_text, free_words) if free_words else None
    return {
        "case": label,
        "pass_a": text_match["similarity"] if text_match else None,
        "pass_b": free_match.similarity if free_match else None,
        "confidence": result["recognition"]["average_confidence"],
        "min_word_confidence": result["recognition"]["min_word_confidence"],
        "status": result["status"],
        "result": result,
    }


def _show(rows: list) -> None:
    print(
        f"{'Exercise':<13} {'Case':<18} {'Pass A':>8} {'Pass B':>8} "
        f"{'Avg conf':>9} {'Min word':>9} {'Status':<14}"
    )
    print("-" * 88)
    for row in rows:
        fmt = lambda value: "-" if value is None else f"{value:.1f}"
        print(
            f"{row['exercise']:<13} {row['case']:<18} {fmt(row['pass_a']):>8} "
            f"{fmt(row['pass_b']):>8} {row['confidence']:>9.3f} "
            f"{row['min_word_confidence']:>9.3f} {row['status']:<14}"
        )


class _ConfusableRecognition:
    def __init__(self, word: str):
        self.word = word

    def recognize_guided_and_free(self, _wav_path, _expected_text, _max_confusables):
        guided = RecognitionResult(
            engine="vosk",
            words=[RecognizedWord(self.word, 0.1, 0.4, 0.99)],
        )
        return guided, RecognitionResult(engine="vosk", words=[])


def main() -> None:
    exercises = _load_exercises()
    recognizer = VoskRecognizer(Config.VOSK_MODEL_PATH)
    if not recognizer.is_ready():
        raise RuntimeError(f"Vosk model folder not found: {Config.VOSK_MODEL_PATH}")
    validator = RapidFuzzTextValidator()
    settings = _settings()
    rows = []
    failures = []

    with tempfile.TemporaryDirectory(prefix="twist_check_") as temporary_directory:
        temp_dir = Path(temporary_directory)
        for index, exercise in enumerate(exercises):
            wav_path = temp_dir / f"reference_{exercise['id']}.wav"
            convert_to_wav(exercise["audio"], wav_path, Config.FFMPEG_BIN)
            duration = wav_duration_seconds(wav_path)

            own = _result_row(
                f"own:{exercise['id']}",
                exercise["text"],
                wav_path,
                duration,
                recognizer,
                validator,
                settings,
            )
            own["exercise"] = str(exercise["id"])
            rows.append(own)
            if own["pass_a"] is None or own["pass_a"] < 70:
                failures.append(f"Exercise {exercise['id']} own-reference Pass A similarity was below 70.")

            alternatives = [item for item in exercises if item["id"] != exercise["id"]]
            other = min(
                alternatives,
                key=lambda item: validator.validate(item["text"], exercise["text"]).similarity,
            )
            cross = _result_row(
                f"cross:{other['id']}",
                other["text"],
                wav_path,
                duration,
                recognizer,
                validator,
                settings,
            )
            cross["exercise"] = str(exercise["id"])
            rows.append(cross)
            if cross["pass_a"] is not None and cross["pass_a"] >= Config.MIN_TEXT_SIMILARITY:
                failures.append(
                    f"Exercise {exercise['id']} cross-reference Pass A was not below "
                    f"MIN_TEXT_SIMILARITY={Config.MIN_TEXT_SIMILARITY}."
                )

        for label, silent in (("silence", True), ("low-noise", False)):
            wav_path = temp_dir / f"{label}.wav"
            _write_noise(wav_path, silent)
            result = _result_row(
                label,
                exercises[0]["text"],
                wav_path,
                3.0,
                recognizer,
                validator,
                settings,
            )
            result["exercise"] = "-"
            rows.append(result)
            reasons = result["result"]["retry_reasons"]
            if result["status"] != "retry_required":
                failures.append(f"{label} unexpectedly received a score.")
            if not {"no_speech_recognized", "low_recognition_confidence"}.intersection(reasons):
                failures.append(f"{label} was not classified as a speech-recognition retry.")

    confusables = recognizer._load_confusables()
    confusable_entries = [
        (word, values[0])
        for word, values in confusables.items()
        if isinstance(values, list) and values and isinstance(values[0], str)
    ]
    if confusable_entries:
        expected, candidate = confusable_entries[0]
        simulated = analyze_recording(
            expected_text=expected,
            wav_path=exercises[0]["audio"],
            recording_duration=1.0,
            recognizer=_ConfusableRecognition(candidate),
            validator=validator,
            settings=settings,
        )
        substitutions = simulated["text_match"]["substituted_words"]
        rows.append(
            {
                "exercise": "-",
                "case": "confusable",
                "pass_a": simulated["text_match"]["similarity"],
                "pass_b": None,
                "confidence": simulated["recognition"]["average_confidence"],
                "min_word_confidence": simulated["recognition"]["min_word_confidence"],
                "status": "substituted" if substitutions else simulated["status"],
            }
        )
        if not any(
            item["expected"] == expected and item["recognized"] == candidate
            for item in substitutions
        ):
            failures.append("The configured confusable was not reported as a substitution.")

    _show(rows)
    if failures:
        raise SystemExit("\n".join(failures))
    print(
        "Thresholds: MIN_WORD_CONFIDENCE={}, GUIDED_INFLATION_MIN_SIMILARITY={}, "
        "GUIDED_INFLATION_MAX_FREE_SIMILARITY={}, GUIDED_INFLATION_MAX_CONFIDENCE={}".format(
            settings.min_word_confidence,
            settings.guided_inflation_min_similarity,
            settings.guided_inflation_max_free_similarity,
            settings.guided_inflation_max_confidence,
        )
    )
    if not confusable_entries:
        print("Confusable substitution: skipped because confusables.json has no entries.")


if __name__ == "__main__":
    main()
