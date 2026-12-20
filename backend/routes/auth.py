"""Email/password and Google authentication endpoints."""
import sqlite3
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from authlib.integrations.base_client.errors import OAuthError
from flask import Blueprint, current_app, jsonify, redirect, request, session
from requests import RequestException

from db import user_repo
from db.database import get_db
from errors import ApiError
from services import auth as auth_service
from services.oauth_clients import get_google_client

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_OAUTH_CLIENTS = {"google": get_google_client}


def _client(provider):
    factory = _OAUTH_CLIENTS.get(provider)
    if not factory or not current_app.config.get("SECRET_KEY"):
        return None
    if provider == "google" and not (
        current_app.config["GOOGLE_CLIENT_ID"] and current_app.config["GOOGLE_CLIENT_SECRET"]
    ):
        return None
    return factory()


def _frontend_redirect(next_path, error=None):
    target = urlsplit(auth_service.safe_next_path(next_path))
    query = [(key, value) for key, value in parse_qsl(target.query) if key != "error"]
    if error:
        query.append(("error", error))
    path = urlunsplit(("", "", target.path, urlencode(query), target.fragment))
    return redirect(f"{current_app.config['PUBLIC_BASE_URL']}{path}")


def _profile_google(client):
    token = client.authorize_access_token()
    profile = token.get("userinfo")
    if not isinstance(profile, dict):
        return None

    email = profile.get("email")
    provider_id = profile.get("sub")
    if not isinstance(email, str) or not isinstance(provider_id, str):
        return None
    if profile.get("email_verified") is not True:
        raise ApiError(403, "google_email_unverified", "Verify your Google email address to continue.")
    return {
        "id": provider_id,
        "email": auth_service.clean_email(email),
        "email_verified": True,
        "display_name": auth_service.clean_display_name(profile.get("name"), email.split("@")[0]),
    }


def _user_for_identity(provider, profile):
    db = get_db()
    identity = user_repo.get_identity(db, provider, profile["id"])
    if identity:
        return user_repo.get_user(db, identity["user_id"])

    user = user_repo.get_user_by_email(db, profile["email"])
    if user:
        if not user["email_verified"] and profile["email_verified"]:
            try:
                user_repo.claim_unverified_account(
                    db,
                    user["id"],
                    provider,
                    profile["id"],
                    profile["display_name"],
                )
            except sqlite3.IntegrityError as exc:
                raise ApiError(409, "account_conflict", "This account changed during sign-in. Please try again.") from exc
            return user_repo.get_user(db, user["id"])
        elif not user["email_verified"]:
            raise ApiError(409, "email_unverified", "Verify this email address before linking it.")
    else:
        try:
            user_id = user_repo.create_user(
                db,
                profile["email"],
                profile["display_name"],
                email_verified=profile["email_verified"],
            )
        except sqlite3.IntegrityError as exc:
            raise ApiError(409, "account_conflict", "This account changed during sign-in. Please try again.") from exc
        user = user_repo.get_user(db, user_id)

    try:
        user_repo.add_identity(db, user["id"], provider, profile["id"])
    except sqlite3.IntegrityError as exc:
        raise ApiError(409, "account_conflict", "This account changed during sign-in. Please try again.") from exc
    return user_repo.get_user(db, user["id"])


@bp.get("/providers")
def providers():
    return jsonify(
        {
            "email": True,
            "google": _client("google") is not None,
        }
    )


@bp.post("/register")
def register():
    auth_service.check_origin()
    data = auth_service.json_body()
    email = auth_service.clean_email(data.get("email"))
    password = auth_service.clean_password(data.get("password"), email)
    display_name = auth_service.clean_display_name(data.get("display_name"), email.split("@")[0])

    db = get_db()
    if user_repo.get_user_by_email(db, email):
        raise ApiError(409, "email_registered", "An account with this email already exists.")
    try:
        user_id = user_repo.create_user(
            db,
            email,
            display_name,
            password_hash=auth_service.hash_password(password),
        )
    except sqlite3.IntegrityError as exc:
        raise ApiError(409, "email_registered", "An account with this email already exists.") from exc

    response = jsonify({"user": user_repo.to_public(db, user_repo.get_user(db, user_id))})
    return auth_service.start_session(response, user_id)


@bp.post("/login")
def login():
    auth_service.check_origin()
    data = auth_service.json_body()
    email = auth_service.clean_email(data.get("email"))
    password = data.get("password")
    if not isinstance(password, str):
        password = ""

    if not auth_service.reserve_login_attempt(email):
        raise ApiError(429, "invalid_credentials", "Email or password is incorrect.")

    db = get_db()
    user = user_repo.get_user_by_email(db, email)
    password_hash = user["password_hash"] if user else None
    if password_hash is None:
        auth_service.burn_password_check(password)
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
    if not auth_service.verify_password(password_hash, password):
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")

    auth_service.reset_login_attempts(email)
    response = jsonify({"user": user_repo.to_public(db, user)})
    return auth_service.start_session(response, user["id"])


@bp.post("/logout")
def logout():
    auth_service.check_origin()
    response = jsonify({"ok": True})
    return auth_service.end_session(response)


@bp.get("/<provider>/login")
def oauth_login(provider):
    client = _client(provider)
    if client is None:
        raise ApiError(503, "provider_unavailable", f"{provider.title()} sign-in is not configured.")

    next_path = auth_service.safe_next_path(request.args.get("next"))
    session["oauth_next"] = next_path
    callback = f"{current_app.config['PUBLIC_BASE_URL']}/api/auth/{provider}/callback"
    return client.authorize_redirect(callback)


@bp.get("/<provider>/callback")
def oauth_callback(provider):
    client = _client(provider)
    if client is None:
        raise ApiError(503, "provider_unavailable", f"{provider.title()} sign-in is not configured.")

    next_path = auth_service.safe_next_path(session.pop("oauth_next", "/"))
    if request.args.get("error"):
        return _frontend_redirect(next_path, f"{provider}_failed")

    try:
        profile = _profile_google(client)
    except ApiError as exc:
        error = "google_email_unverified" if exc.code == "google_email_unverified" else f"{provider}_failed"
        return _frontend_redirect(next_path, error)
    except (OAuthError, RequestException, ValueError):
        return _frontend_redirect(next_path, f"{provider}_failed")

    if profile is None:
        return _frontend_redirect(next_path, f"{provider}_failed")

    try:
        user = _user_for_identity(provider, profile)
    except ApiError:
        return _frontend_redirect(next_path, f"{provider}_failed")
    response = _frontend_redirect(next_path)
    return auth_service.start_session(response, user["id"])
