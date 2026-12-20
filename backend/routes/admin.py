"""Admin endpoints: manage exercises and reference MP3s without touching code.

Every request must carry:  Authorization: Bearer <ADMIN_TOKEN>
Regular users never log in; this is only for you.
"""
import hmac

from flask import Blueprint, current_app, jsonify, request

from db import exercise_repo
from db.database import get_db
from errors import ApiError
from extensions import limiter
from services import reference_audio

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.before_request
@limiter.limit("10 per minute")
def require_admin_token():
    if request.method == "OPTIONS":  # CORS preflight (added in Stage 6)
        return None
    token = current_app.config["ADMIN_TOKEN"]
    if not token:
        raise ApiError(503, "admin_disabled", "Admin API is disabled. Set ADMIN_TOKEN in .env.")
    header = request.headers.get("Authorization", "")
    supplied = header[len("Bearer "):] if header.startswith("Bearer ") else ""
    # compare_digest avoids leaking information through comparison timing
    if not hmac.compare_digest(supplied.encode("utf-8"), token.encode("utf-8")):
        raise ApiError(401, "unauthorized", "Missing or invalid admin token.")
    return None


def _invalid(message: str) -> ApiError:
    return ApiError(400, "invalid_exercise", message)


def _json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Send a JSON object as the request body.")
    return data


def _parse_exercise(data: dict, *, partial: bool) -> dict:
    """Validate and clean the fields a client may send."""
    clean = {}

    if not partial or "text" in data:
        text = data.get("text")
        if not isinstance(text, str) or not text.strip():
            raise _invalid("'text' must be a non-empty string.")
        if len(text) > 500:
            raise _invalid("'text' must be at most 500 characters.")
        clean["text"] = text.strip()

    if "ipa" in data:
        ipa = data["ipa"]
        if not isinstance(ipa, str) or len(ipa) > 1000:
            raise _invalid("'ipa' must be a string of at most 1000 characters.")
        clean["ipa"] = ipa.strip()

    if "difficulty" in data:
        difficulty = data["difficulty"]
        if isinstance(difficulty, bool) or not isinstance(difficulty, int) or not 1 <= difficulty <= 5:
            raise _invalid("'difficulty' must be an integer from 1 to 5.")
        clean["difficulty"] = difficulty

    if "description" in data:
        description = data["description"]
        if description is not None and (not isinstance(description, str) or len(description) > 1000):
            raise _invalid("'description' must be null or a string of at most 1000 characters.")
        clean["description"] = description.strip() if description else None

    if "target_phonemes" in data:
        phonemes = data["target_phonemes"]
        valid = (
            isinstance(phonemes, list)
            and len(phonemes) <= 10
            and all(isinstance(s, str) and 0 < len(s.strip()) <= 16 for s in phonemes)
        )
        if not valid:
            raise _invalid("'target_phonemes' must be a list of up to 10 short strings.")
        clean["target_phonemes"] = [s.strip() for s in phonemes]

    return clean


@bp.post("/exercises")
def create_exercise():
    data = _parse_exercise(_json_body(), partial=False)
    db = get_db()
    exercise_id = exercise_repo.create_exercise(db, data)
    return jsonify(exercise_repo.get_exercise(db, exercise_id)), 201


@bp.route("/exercises/<int:exercise_id>", methods=["PUT", "PATCH"])
def update_exercise(exercise_id):
    """Updates only the fields you send."""
    data = _parse_exercise(_json_body(), partial=True)
    db = get_db()
    if not exercise_repo.update_exercise(db, exercise_id, data):
        raise ApiError(404, "exercise_not_found", "Exercise not found.")
    return jsonify(exercise_repo.get_exercise(db, exercise_id))


@bp.delete("/exercises/<int:exercise_id>")
def delete_exercise(exercise_id):
    db = get_db()
    found, audio_path = exercise_repo.delete_exercise(db, exercise_id)
    if not found:
        raise ApiError(404, "exercise_not_found", "Exercise not found.")
    # DB first, file second: if file deletion fails you keep a harmless
    # orphan file instead of a DB row pointing at a missing MP3.
    reference_audio.delete_reference_file(audio_path)
    return jsonify({"deleted": exercise_id})


@bp.put("/exercises/<int:exercise_id>/audio")
def upload_reference_audio(exercise_id):
    """multipart/form-data with the MP3 in the 'audio' field. Replaces any old MP3."""
    db = get_db()
    if exercise_repo.get_exercise(db, exercise_id) is None:
        raise ApiError(404, "exercise_not_found", "Exercise not found.")

    new_filename = reference_audio.save_reference_mp3(request.files.get("audio"), exercise_id)
    try:
        old_filename = exercise_repo.set_audio_path(db, exercise_id, new_filename)
    except Exception:
        reference_audio.delete_reference_file(new_filename)  # don't leave an orphan
        raise
    reference_audio.delete_reference_file(old_filename)
    return jsonify(exercise_repo.get_exercise(db, exercise_id))