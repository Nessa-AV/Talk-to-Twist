"""Text validation: compares the EXPECTED text with the RECOGNIZED text.

IMPORTANT: this is NOT a speech-recognition model and NOT a pronunciation
assessment. It never sees audio. It only compares two strings, and that is
a rough proxy at best: Vosk may "autocorrect" a mispronounced word into the
right one, and noise may break a correctly spoken word.

This module does not import Vosk. Any engine that produces a transcript works.
"""
import difflib
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass

from rapidfuzz import fuzz

_NON_WORD = re.compile(r"[^a-z0-9'\s]")


def normalize_text(text: str) -> str:
    """Lowercase, remove punctuation, unify apostrophes, collapse spaces."""
    text = text.lower().replace("\u2019", "'").replace("-", " ")
    text = _NON_WORD.sub(" ", text)
    words = [w.strip("'") for w in text.split()]
    return " ".join(w for w in words if w)


@dataclass(frozen=True)
class TextValidationResult:
    validator: str
    similarity: float        # 0-100 string similarity (RapidFuzz)
    word_match_ratio: float  # 0-1 share of expected words found in order
    expected_words: list
    recognized_words: list
    missing_words: list      # expected but not recognized
    substituted_words: list  # [{"expected": ..., "recognized": ...}]
    extra_words: list        # recognized but not expected

    def to_dict(self) -> dict:
        return asdict(self)


class TextValidator(ABC):
    name: str

    @abstractmethod
    def validate(self, expected: str, recognized: str) -> TextValidationResult:
        ...


class RapidFuzzTextValidator(TextValidator):
    """RapidFuzz gives the similarity score; difflib aligns the words."""

    name = "rapidfuzz"

    def validate(self, expected: str, recognized: str) -> TextValidationResult:
        expected_words = normalize_text(expected).split()
        recognized_words = normalize_text(recognized).split()

        similarity = (
            fuzz.ratio(" ".join(expected_words), " ".join(recognized_words))
            if expected_words
            else 0.0
        )

        missing, substituted, extra = [], [], []
        matched = 0
        matcher = difflib.SequenceMatcher(a=expected_words, b=recognized_words, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                matched += i2 - i1
            elif tag == "delete":
                missing.extend(expected_words[i1:i2])
            elif tag == "insert":
                extra.extend(recognized_words[j1:j2])
            elif tag == "replace":
                paired = min(i2 - i1, j2 - j1)
                for k in range(paired):
                    substituted.append(
                        {"expected": expected_words[i1 + k], "recognized": recognized_words[j1 + k]}
                    )
                missing.extend(expected_words[i1 + paired:i2])
                extra.extend(recognized_words[j1 + paired:j2])

        return TextValidationResult(
            validator=self.name,
            similarity=round(similarity, 1),
            word_match_ratio=round(matched / len(expected_words), 3) if expected_words else 0.0,
            expected_words=expected_words,
            recognized_words=recognized_words,
            missing_words=missing,
            substituted_words=substituted,
            extra_words=extra,
        )