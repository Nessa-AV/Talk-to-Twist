from pathlib import Path

from services.analyzer import AnalysisSettings, analyze_recording
from services.providers.base import RecognitionResult, RecognizedWord
from services.validation.text_validator import RapidFuzzTextValidator


class GuidedWithLowConfidenceExtra:
    def recognize_guided_and_free(self, _wav_path, _expected_text, _max_confusables):
        return (
            RecognitionResult(
                engine="vosk",
                words=[
                    RecognizedWord("she", 0.1, 0.2, 0.9),
                    RecognizedWord("banana", 0.3, 0.5, 0.1),
                ],
            ),
            RecognitionResult(
                engine="vosk",
                words=[RecognizedWord("banana", 0.1, 0.5, 0.9)],
            ),
        )


class LowSimilarityRecognizer:
    def recognize(self, _wav_path):
        return RecognitionResult(
            engine="vosk",
            words=[RecognizedWord("banana", 0.1, 0.3, 0.99)],
        )


def test_low_text_similarity_requires_retry():
    result = analyze_recording(
        expected_text="she sells",
        wav_path=Path("unused.wav"),
        recording_duration=1.0,
        recognizer=LowSimilarityRecognizer(),
        validator=RapidFuzzTextValidator(),
        settings=AnalysisSettings(0.5, 35, 0.3),
    )

    assert result["status"] == "retry_required"
    assert result["retry_reasons"] == ["low_text_similarity"]
    assert result["recognition"]["transcript"] == "banana"


def test_guided_scoring_ignores_low_confidence_words_and_guards_against_inflation():
    result = analyze_recording(
        expected_text="she",
        wav_path=Path("unused.wav"),
        recording_duration=1.0,
        recognizer=GuidedWithLowConfidenceExtra(),
        validator=RapidFuzzTextValidator(),
        settings=AnalysisSettings(
            min_confidence=0.1,
            min_similarity=0,
            pause_threshold_seconds=0.3,
            min_word_confidence=0.5,
            guided_inflation_min_similarity=70,
            guided_inflation_max_free_similarity=20,
            guided_inflation_max_confidence=0.6,
        ),
    )

    assert result["text_match"]["recognized_words"] == ["she"]
    assert result["recognition"]["transcript"] == "she banana"
    assert result["recognition"]["free_transcript"] == "banana"
    assert result["recognition"]["mode"] == "guided+free"
    assert result["status"] == "retry_required"
    assert result["retry_reasons"] == ["low_recognition_confidence"]
