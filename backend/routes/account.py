"""The signed-in user's own data: profile, export, progress, deletion."""
from flask import Blueprint, jsonify, request

from db import progress_repo, user_repo
from db.database import get_db
from errors import ApiError
from services import auth as auth_service

bp = Blueprint("account", __name__, url_prefix="/api/me")


@bp.get("")
def get_me():
    """Always 200: {"user": null} for guests, so the frontend can just ask."""
    user = auth_service.current_user()
    return jsonify({"user": user_repo.to_public(get_db(), user) if user else None})


@bp.patch("")
@auth_service.login_required
def update_me():
    auth_service.check_origin()
    user = auth_service.current_user()
    data = auth_service.json_body()
    name = auth_service.clean_display_name(data.get("display_name"), "")
    if not name:
        raise ApiError(400, "invalid_name", "Display name can’t be empty.")
    db = get_db()
    user_repo.set_display_name(db, user["id"], name)
    return jsonify({"user": user_repo.to_public(db, user_repo.get_user(db, user["id"]))})


@bp.get("/export")
@auth_service.login_required
def export_data():
    """'Download my data': everything stored about the user, as JSON."""
    user = auth_service.current_user()
    response = jsonify(progress_repo.export_user_data(get_db(), user))
    response.headers["Content-Disposition"] = 'attachment; filename="talktotwist-data.json"'
    return response


@bp.get("/progress")
@auth_service.login_required
def get_progress():
    user = auth_service.current_user()
    return jsonify(progress_repo.get_progress(get_db(), user["id"]))


@bp.delete("/progress")
@auth_service.login_required
def reset_progress():
    auth_service.check_origin()
    user = auth_service.current_user()
    progress_repo.delete_progress(get_db(), user["id"])
    return jsonify({"ok": True})


@bp.delete("")
@auth_service.login_required
def delete_account():
    """Permanently deletes the account and everything linked to it."""
    auth_service.check_origin()
    user = auth_service.current_user()
    data = request.get_json(silent=True) or {}

    if data.get("confirmation") != "DELETE":
        raise ApiError(400, "confirmation_required", "Type DELETE to confirm.")
    if user["password_hash"]:  # re-check the password so a stolen session can't wipe the account
        password = data.get("password")
        if not isinstance(password, str) or not auth_service.verify_password(
            user["password_hash"], password
        ):
            raise ApiError(403, "wrong_password", "Incorrect password.")

    user_repo.delete_user(get_db(), user["id"])  # cascades to sessions, identities, attempts
    response = jsonify({"deleted": True})
    return auth_service.clear_session_cookie(response)
