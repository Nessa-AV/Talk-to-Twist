"""POST /api/analyze: the user's recording goes in, structured metrics come out."""
import tempfile
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

from db import exercise_repo, progress_repo
from db.database import get_db
from errors import ApiError
from services import analyzer, audio
from services import auth as auth_service
from extensions import limiter
from services.providers.base import RecognizerUnavailableError

bp = Blueprint("analysis", __name__, url_prefix="/api")


@bp.post("/analyze")
@limiter.limit("20 per minute; 300 per day")  # analysis is CPU-heavy
def analyze_recording():
    """multipart/form-data: 'exercise_id' (number) + 'audio' (file)."""
    auth_service.check_origin()
    cfg = current_app.config

    exercise_id = request.form.get("exercise_id", type=int)
    if exercise_id is None:
        raise ApiError(400, "missing_exercise_id", "Send 'exercise_id' as a form field.")
    exercise = exercise_repo.get_exercise(get_db(), exercise_id)
    if exercise is None:
        raise ApiError(404, "exercise_not_found", "Exercise not found.")

    recognizer = current_app.extensions["recognizer"]
    if not recognizer.is_ready():
        raise ApiError(503, "recognizer_unavailable", "Speech model not found. Check VOSK_MODEL_PATH.")

    settings = analyzer.AnalysisSettings(
        min_confidence=cfg["MIN_RECOGNITION_CONFIDENCE"],
        min_similarity=cfg["MIN_TEXT_SIMILARITY"],
        pause_threshold_seconds=cfg["PAUSE_THRESHOLD_SECONDS"],
        min_word_confidence=cfg["MIN_WORD_CONFIDENCE"],
        max_confusables_per_word=cfg["MAX_CONFUSABLES_PER_WORD"],
        guided_inflation_min_similarity=cfg["GUIDED_INFLATION_MIN_SIMILARITY"],
        guided_inflation_max_free_similarity=cfg["GUIDED_INFLATION_MAX_FREE_SIMILARITY"],
        guided_inflation_max_confidence=cfg["GUIDED_INFLATION_MAX_CONFIDENCE"],
    )

    # PRIVACY: everything below happens inside a temporary folder that is
    # deleted automatically when the `with` block ends, even after an error.
    with tempfile.TemporaryDirectory(prefix="twist_") as tmp_name:
        tmp_dir = Path(tmp_name)
        source = audio.save_upload(request.files.get("audio"), tmp_dir, cfg["MAX_USER_AUDIO_BYTES"])
        wav_path = tmp_dir / "converted.wav"
        audio.convert_to_wav(source, wav_path, cfg["FFMPEG_BIN"])

        duration = audio.wav_duration_seconds(wav_path)
        if duration < cfg["MIN_USER_AUDIO_SECONDS"]:
            raise ApiError(400, "audio_too_short", "The recording is too short. Record the whole tongue twister.")
        if duration > cfg["MAX_USER_AUDIO_SECONDS"]:
            raise ApiError(400, "audio_too_long", f"The recording is longer than {cfg['MAX_USER_AUDIO_SECONDS']:.0f} seconds.")

        try:
            result = analyzer.analyze_recording(
                expected_text=exercise["text"],
                wav_path=wav_path,
                recording_duration=duration,
                recognizer=recognizer,
                validator=current_app.extensions["text_validator"],
                settings=settings,
                assessor=current_app.extensions["pronunciation_assessor"],
            )
        except RecognizerUnavailableError as exc:
            raise ApiError(503, "recognizer_unavailable", str(exc)) from exc

    # Guests can practice freely; signed-in users also get usable attempts saved.
    # Only numbers and words are stored: the audio is already gone.
    user = auth_service.current_user()
    saved = False
    if user is not None and result["status"] == "ok":
        progress_repo.save_attempt(get_db(), user["id"], exercise_id, result)
        saved = True

    result["exercise_id"] = exercise_id
    result["attempt_saved"] = saved
    return jsonify(result)