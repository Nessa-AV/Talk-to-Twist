"""Provider-neutral data types and interfaces.

Two DIFFERENT jobs, two interfaces, never mixed:
  * SpeechRecognizer:     audio -> words (+ timestamps, confidence)   e.g. Vosk
  * PronunciationAssessor: audio + target text -> pronunciation score e.g. Azure (future)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class RecognizedWord:
    word: str
    start: float       # seconds from start of audio
    end: float
    confidence: float  # recognizer's confidence in THIS word


@dataclass(frozen=True)
class RecognitionResult:
    engine: str
    words: list  # list[RecognizedWord]

    @property
    def transcript(self) -> str:
        return " ".join(w.word for w in self.words)

    @property
    def average_confidence(self) -> float:
        if not self.words:
            return 0.0
        return sum(w.confidence for w in self.words) / len(self.words)

    @property
    def min_confidence(self) -> float:
        return min((w.confidence for w in self.words), default=0.0)


class RecognizerUnavailableError(RuntimeError):
    """The recognition engine can't run (e.g. model folder missing)."""


class SpeechRecognizer(ABC):
    engine_name: str

    @abstractmethod
    def is_ready(self) -> bool:
        """True if the engine can run right now."""

    @abstractmethod
    def recognize(self, wav_path: Path) -> RecognitionResult:
        """Input: 16 kHz mono 16-bit WAV."""


@dataclass(frozen=True)
class PronunciationAssessment:
    provider: str
    overall_score: Optional[float]
    details: dict


class PronunciationAssessor(ABC):
    """Future real pronunciation scoring (phoneme-level). Not used in the MVP."""

    provider_name: str

    @abstractmethod
    def is_available(self) -> bool:
        """False when the provider isn't configured/enabled."""

    @abstractmethod
    def assess(self, wav_path: Path, reference_text: str, locale: str = "en-US") -> PronunciationAssessment:
        ...