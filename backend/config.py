"""Central configuration. Every value can be overridden from backend/.env."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MB = 1024 * 1024


def _path(name: str, default: str) -> Path:
    """Read a path from the environment; relative paths are relative to backend/."""
    path = Path(os.getenv(name, default))
    return path if path.is_absolute() else BASE_DIR / path


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes")


PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:3000").strip().rstrip("/")
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()


def _allowed_origins() -> set:
    extra = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
    return {PUBLIC_BASE_URL, *extra}


class Config:
    APP_ENV = APP_ENV

    # --- Storage -----------------------------------------------------------
    DATABASE_PATH = _path("DATABASE_PATH", "twist.db")
    REFERENCE_AUDIO_DIR = _path("REFERENCE_AUDIO_DIR", "storage/reference")
    VOSK_MODEL_PATH = _path("VOSK_MODEL_PATH", "models/vosk-model-small-en-us-0.15")
    FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")

    # --- Admin API (empty token = admin API disabled) ----------------------
    ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()

    # --- Accounts / sessions -----------------------------------------------
    SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
    PUBLIC_BASE_URL = PUBLIC_BASE_URL
    ALLOWED_ORIGINS = _allowed_origins()
    COOKIE_SECURE = _bool("COOKIE_SECURE", False) or APP_ENV == "production"
    SESSION_DAYS = _int("SESSION_DAYS", 30)
    TRUSTED_PROXY_HOPS = _int("TRUSTED_PROXY_HOPS", 0)
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()

    # --- Upload limits -----------------------------------------------------
    MAX_REFERENCE_MP3_BYTES = _int("MAX_REFERENCE_MP3_MB", 10) * MB
    MAX_USER_AUDIO_BYTES = _int("MAX_USER_AUDIO_MB", 10) * MB
    MIN_USER_AUDIO_SECONDS = _float("MIN_USER_AUDIO_SECONDS", 0.8)
    MAX_USER_AUDIO_SECONDS = _float("MAX_USER_AUDIO_SECONDS", 30)

    # --- Analysis thresholds (starting points: tune them with your own mic) -
    MIN_RECOGNITION_CONFIDENCE = _float("MIN_RECOGNITION_CONFIDENCE", 0.5)
    MIN_TEXT_SIMILARITY = _float("MIN_TEXT_SIMILARITY", 35)
    MIN_WORD_CONFIDENCE = _float("MIN_WORD_CONFIDENCE", 0.5)
    MAX_CONFUSABLES_PER_WORD = _int("MAX_CONFUSABLES_PER_WORD", 4)
    GUIDED_INFLATION_MIN_SIMILARITY = _float("GUIDED_INFLATION_MIN_SIMILARITY", 70)
    GUIDED_INFLATION_MAX_FREE_SIMILARITY = _float("GUIDED_INFLATION_MAX_FREE_SIMILARITY", 35)
    GUIDED_INFLATION_MAX_CONFIDENCE = _float("GUIDED_INFLATION_MAX_CONFIDENCE", 0.6)
    PAUSE_THRESHOLD_SECONDS = _float("PAUSE_THRESHOLD_SECONDS", 0.3)

    # Hard cap enforced by Flask before our own, more precise checks run.
    MAX_CONTENT_LENGTH = max(MAX_REFERENCE_MP3_BYTES, MAX_USER_AUDIO_BYTES) + MB