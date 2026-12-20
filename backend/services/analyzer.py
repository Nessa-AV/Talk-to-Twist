"""Orchestrates one analysis and builds the JSON response.

Four SEPARATE concepts, kept in separate keys on purpose:
  recognition                what the engine heard + how sure it was
  text_match                 how close that text is to the target (string comparison)
  speech_metrics             timing: speech rate and pauses
  pronunciation_assessment   real pronunciation scoring (future provider; off for now)
"""
from dataclasses import dataclass
from pathlib import Path

from services.providers.base import PronunciationAssessor, RecognitionResult, SpeechRecognizer
from services.speech_metrics import compute_speech_metrics
from services.validation.text_validator import TextValidationResult, TextValidator

RETRY_MESSAGE = (
    "We couldn't recognize your speech reliably. This does not mean your "
    "pronunciation was wrong. Try again closer to the microphone in a quiet place."
)
OK_MESSAGE = (
    "Speech recognized. 'Text match' compares the words the engine heard with "
    "the tongue twister. It is not a phonetic accuracy score."
)


@dataclass(frozen=True)
class AnalysisSettings:
    min_confidence: float
    min_similarity: float
    pause_threshold_seconds: float
    min_word_confidence: float = 0.5
    max_confusables_per_word: int = 4
    guided_inflation_min_similarity: float = 70
    guided_inflation_max_free_similarity: float = 35
    guided_inflation_max_confidence: float = 0.6


def _retry_reasons(recognition: RecognitionResult, text_match, settings: AnalysisSettings) -> list:
    """Why the result can't be trusted. Empty list = the result is usable."""
    if not recognition.words:
        return ["no_speech_recognized"]
    reasons = []
    if recognition.average_confidence < settings.min_confidence:
        reasons.append("low_recognition_confidence")
    if text_match.similarity < settings.min_similarity:
        reasons.append("low_text_similarity")
    return reasons


def _run_assessor(assessor, wav_path: Path, expected_text: str, locale: str) -> dict:
    if assessor is None or not assessor.is_available():
        return {"available": False, "provider": None, "overall_score": None, "details": None}
    assessment = assessor.assess(wav_path, expected_text, locale)
    return {
        "available": True,
        "provider": assessment.provider,
        "overall_score": assessment.overall_score,
        "details": assessment.details,
    }


def analyze_recording(
    *,
    expected_text: str,
    wav_path: Path,
    recording_duration: float,
    recognizer: SpeechRecognizer,
    validator: TextValidator,
    settings: AnalysisSettings,
    assessor: PronunciationAssessor = None,
    locale: str = "en-US",
) -> dict:
    guided_method = getattr(recognizer, "recognize_guided_and_free", None)
    free_recognition = None
    if callable(guided_method):
        recognition, free_recognition = guided_method(
            wav_path,
            expected_text,
            settings.max_confusables_per_word,
        )
    else:
        recognition = recognizer.recognize(wav_path)
    has_speech = bool(recognition.words)
    scoring_words = [
        word for word in recognition.words
        if word.word.lower() != "[unk]" and word.confidence >= settings.min_word_confidence
    ]

    # With no recognized words, text_match/speech_metrics would be misleading
    # ("every word missing"), so they are null in that case.
    text_match: TextValidationResult = (
        validator.validate(expected_text, " ".join(word.word for word in scoring_words))
        if has_speech
        else None
    )
    metrics = (
        compute_speech_metrics(
            [word for word in recognition.words if word.word.lower() != "[unk]"],
            settings.pause_threshold_seconds,
        )
        if has_speech
        else None
    )

    reasons = _retry_reasons(recognition, text_match, settings)
    free_text_match = (
        validator.validate(expected_text, free_recognition.transcript)
        if free_recognition and free_recognition.words
        else None
    )
    if (
        text_match
        and free_recognition
        and text_match.similarity >= settings.guided_inflation_min_similarity
        and (free_text_match is None or free_text_match.similarity <= settings.guided_inflation_max_free_similarity)
        and recognition.average_confidence < settings.guided_inflation_max_confidence
        and "low_recognition_confidence" not in reasons
    ):
        reasons.append("low_recognition_confidence")

    recognition_output = {
        "engine": recognition.engine,
        "transcript": recognition.transcript,
        "average_confidence": round(recognition.average_confidence, 3),
        "min_word_confidence": round(recognition.min_confidence, 3),
        "words": [
            {
                "word": w.word,
                "start": round(w.start, 2),
                "end": round(w.end, 2),
                "confidence": round(w.confidence, 3),
            }
            for w in recognition.words
        ],
    }
    if free_recognition:
        recognition_output["free_transcript"] = free_recognition.transcript
        recognition_output["mode"] = "guided+free"

    return {
        "status": "retry_required" if reasons else "ok",
        "retry_reasons": reasons,
        "message": RETRY_MESSAGE if reasons else OK_MESSAGE,
        "recording_duration_seconds": round(recording_duration, 2),
        "recognition": recognition_output,
        "text_match": text_match.to_dict() if text_match else None,
        "speech_metrics": metrics,
        "pronunciation_assessment": _run_assessor(assessor, wav_path, expected_text, locale),
    }