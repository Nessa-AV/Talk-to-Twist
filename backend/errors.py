"""One JSON error shape for the whole API: {"error": {"code": ..., "message": ...}}."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Raise this anywhere to return a clean JSON error to the client."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _json_error(status: int, code: str, message: str):
    response = jsonify({"error": {"code": code, "message": message}})
    response.status_code = status
    return response


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        return _json_error(err.status, err.code, err.message)

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        # 404, 405, 413... raised by Flask/Werkzeug themselves.
        code = (err.name or "error").lower().replace(" ", "_")
        messages = {413: "Uploaded file is too large.", 429: "Too many requests. Please wait a minute and try again."}
        message = messages.get(err.code, err.description)
        return _json_error(err.code or 500, code, message)

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Unhandled error")
        return _json_error(500, "internal_error", "Something went wrong on the server.")