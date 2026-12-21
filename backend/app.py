"""Flask application factory: wires config, database, services and routes together."""
import logging
import shutil

from flask import Flask, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix

import errors
from config import Config
from db import database
from routes import account, admin, analysis, auth, exercises
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from services.oauth_clients import init_oauth
from services.providers.vosk_provider import VoskRecognizer
from services.validation.text_validator import RapidFuzzTextValidator
from extensions import limiter


def gunicorn "app:create_app(config_object=Config)":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = Flask(__name__)
    app.config.from_object(config_object)
    if app.config["APP_ENV"] == "production":
        if not app.config["SECRET_KEY"]:
            raise RuntimeError("SECRET_KEY must be configured in production.")
        app.config["DEBUG"] = False
        app.config["COOKIE_SECURE"] = True
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = (
        app.config["SESSION_COOKIE_SECURE"] or app.config["COOKIE_SECURE"]
    )
    trusted_proxy_hops = app.config["TRUSTED_PROXY_HOPS"]
    if trusted_proxy_hops < 0:
        raise ValueError("TRUSTED_PROXY_HOPS cannot be negative.")
    if trusted_proxy_hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=trusted_proxy_hops)
    limiter.init_app(app)

    app.config["REFERENCE_AUDIO_DIR"].mkdir(parents=True, exist_ok=True)
    database.init_app(app)
    errors.register_error_handlers(app)
    init_oauth(app)

    # Services are created once and looked up by routes via app.extensions.
    # Swapping an engine later means changing only these lines.
    app.extensions["recognizer"] = VoskRecognizer(app.config["VOSK_MODEL_PATH"])
    app.extensions["text_validator"] = RapidFuzzTextValidator()
    app.extensions["pronunciation_assessor"] = None  # future: AzureSpeechAssessor()

    app.register_blueprint(exercises.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(analysis.bp)
    app.register_blueprint(account.bp)
    app.register_blueprint(auth.bp)

    @app.get("/api/health")
    def health():
        """Quick self-check so setup problems are easy to spot."""
        return jsonify(
            {
                "status": "ok",
                "vosk_model_found": app.extensions["recognizer"].is_ready(),
                "ffmpeg_found": shutil.which(app.config["FFMPEG_BIN"]) is not None,
                "admin_enabled": bool(app.config["ADMIN_TOKEN"]),
            }
        )

    return app


if __name__ == "__main__":
    create_app().run(debug=False, port=5001)
