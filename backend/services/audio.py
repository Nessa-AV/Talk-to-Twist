"""Handling of the USER's recording: validate, convert for Vosk, measure.

These files are temporary. The route puts them in a temp folder that is
deleted automatically (see routes/analysis.py).
"""
import os
import subprocess
import wave
from pathlib import Path

from errors import ApiError

ALLOWED_EXTENSIONS = {".webm", ".ogg", ".wav", ".m4a", ".mp4"}

# Browsers sometimes upload a Blob with no useful file name; fall back to MIME type.
MIMETYPE_TO_EXTENSION = {
    "audio/webm": ".webm",
    "video/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mp4": ".mp4",
    "video/mp4": ".mp4",
    "audio/x-m4a": ".m4a",
}


def _stream_size(stream) -> int:
    position = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(position)
    return size


def save_upload(file_storage, dest_dir: Path, max_bytes: int) -> Path:
    """Validate the upload and save it into dest_dir under a fixed, safe name."""
    if file_storage is None:
        raise ApiError(400, "missing_file", "Send the recording in the 'audio' form field.")

    suffix = Path(file_storage.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        suffix = MIMETYPE_TO_EXTENSION.get((file_storage.mimetype or "").lower())
    if suffix is None:
        raise ApiError(400, "unsupported_audio_type", "Unsupported audio type. Use WebM, OGG, WAV, MP4 or M4A.")

    size = _stream_size(file_storage.stream)
    if size == 0:
        raise ApiError(400, "empty_audio", "The recording is empty.")
    if size > max_bytes:
        raise ApiError(413, "audio_too_large", f"The recording is larger than {max_bytes // (1024 * 1024)} MB.")

    destination = dest_dir / f"upload{suffix}"  # never use the client's file name
    file_storage.save(destination)
    return destination


def convert_to_wav(source: Path, destination: Path, ffmpeg_bin: str = "ffmpeg") -> None:
    """Convert anything ffmpeg can read to 16 kHz, mono, 16-bit PCM WAV (what Vosk needs)."""
    command = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(source),
        "-vn",                 # ignore any video track
        "-c:a", "pcm_s16le",   # Vosk requires signed 16-bit PCM
        "-ac", "1",            # mono
        "-ar", "16000",        # 16 kHz
        "-sample_fmt", "s16",  # 16-bit samples
        str(destination),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        raise ApiError(503, "ffmpeg_missing", "ffmpeg is not installed or not on PATH.")
    except subprocess.TimeoutExpired:
        raise ApiError(400, "audio_conversion_failed", "Converting the recording took too long.")

    if completed.returncode != 0 or not destination.exists():
        raise ApiError(400, "invalid_audio", "The recording could not be read as audio.")


def wav_duration_seconds(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wav_file:
        return wav_file.getnframes() / float(wav_file.getframerate())