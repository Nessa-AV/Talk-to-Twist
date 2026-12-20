"""Placeholder for a FUTURE Microsoft Azure Speech pronunciation assessor.

Deliberately inactive:
  * no Azure SDK import
  * no credentials or environment variables
  * no network calls, no paid requests
It exists only so the architecture has a clearly marked integration point.
To enable it later: implement assess(), return True from is_available() when
credentials exist, and pass an instance in app.py (app.extensions["pronunciation_assessor"]).
"""
from pathlib import Path

from services.providers.base import PronunciationAssessment, PronunciationAssessor


class AzureSpeechAssessor(PronunciationAssessor):
    provider_name = "azure"

    def is_available(self) -> bool:
        return False

    def assess(self, wav_path: Path, reference_text: str, locale: str = "en-US") -> PronunciationAssessment:
        raise NotImplementedError("Azure Speech is not integrated yet.")