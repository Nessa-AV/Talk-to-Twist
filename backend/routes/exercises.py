"""Public, read-only endpoints. No login needed (guest-first)."""
from flask import Blueprint, current_app, jsonify, request, send_from_directory

from db import exercise_repo
from db.database import get_db
from errors import ApiError

bp = Blueprint("exercises", __name__, url_prefix="/api/exercises")


@bp.get("")
def list_exercises():
    """GET /api/exercises?phoneme=ʃ&difficulty=2  (both filters optional)"""
    difficulty = request.args.get("difficulty")
    if difficulty is not None:
        try:
            difficulty = int(difficulty)
        except ValueError:
            raise ApiError(400, "invalid_filter", "'difficulty' must be a number from 1 to 5.")
    phoneme = request.args.get("phoneme") or None
    exercises = exercise_repo.list_exercises(get_db(), phoneme=phoneme, difficulty=difficulty)
    return jsonify({"exercises": exercises})


@bp.get("/<int:exercise_id>")
def get_exercise(exercise_id):
    exercise = exercise_repo.get_exercise(get_db(), exercise_id)
    if exercise is None:
        raise ApiError(404, "exercise_not_found", "Exercise not found.")
    return jsonify(exercise)


@bp.get("/<int:exercise_id>/audio")
def exercise_audio(exercise_id):
    """Stream the reference MP3. Every user gets the same file.

    send_from_directory supports Range requests, so <audio> can seek.
    """
    filename = exercise_repo.get_audio_path(get_db(), exercise_id)
    if not filename:
        raise ApiError(404, "audio_not_found", "This exercise has no reference audio yet.")
    return send_from_directory(
        current_app.config["REFERENCE_AUDIO_DIR"], filename, mimetype="audio/mpeg"
    )