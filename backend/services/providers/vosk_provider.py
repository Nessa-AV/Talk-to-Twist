"""Vosk speech recognition (offline). Produces words, timestamps and confidence.

It does NOT judge pronunciation. It only reports which words it heard.
"""
import json
import logging
import threading
import wave
from pathlib import Path

from rapidfuzz import fuzz, process
from vosk import KaldiRecognizer, Model, SetLogLevel

from errors import ApiError
from services.providers.base import (
    RecognitionResult,
    RecognizedWord,
    RecognizerUnavailableError,
    SpeechRecognizer,
)
from services.validation.text_validator import normalize_text

logger = logging.getLogger(__name__)
SetLogLevel(-1)  # silence Vosk's very chatty logging


class VoskRecognizer(SpeechRecognizer):
    engine_name = "vosk"

    def __init__(self, model_path: Path):
        self._model_path = Path(model_path)
        self._confusables_path = Path(__file__).resolve().parents[2] / "data" / "confusables.json"
        self._model = None
        self._lock = threading.Lock()
        self._vocabulary = None

    def is_ready(self) -> bool:
        return self._model_path.is_dir()

    def _get_model(self) -> Model:
        """Load the model lazily on first use (takes a few seconds), then reuse it."""
        with self._lock:
            if self._model is None:
                if not self.is_ready():
                    raise RecognizerUnavailableError(
                        f"Vosk model folder not found: {self._model_path}"
                    )
                logger.info("Loading Vosk model from %s", self._model_path)
                self._model = Model(str(self._model_path))
            return self._model

    def recognize(self, wav_path: Path) -> RecognitionResult:
        return RecognitionResult(engine=self.engine_name, words=self._recognize_words(wav_path))

    def recognize_guided_and_free(
        self,
        wav_path: Path,
        expected_text: str,
        max_confusables_per_word: int = 4,
    ) -> tuple:
        """Run target-guided decoding first, then unrestricted decoding on the same WAV."""
        expected_words = list(dict.fromkeys(normalize_text(expected_text).split()))
        grammar_words = self._guided_vocabulary(expected_words, max_confusables_per_word)
        guided = RecognitionResult(
            engine=self.engine_name,
            words=self._recognize_words(wav_path, grammar_words),
        )
        free = RecognitionResult(
            engine=self.engine_name,
            words=self._recognize_words(wav_path),
        )
        return guided, free

    def _get_vocabulary(self):
        if self._vocabulary is not None:
            return self._vocabulary
        words_file = self._model_path / "graph" / "words.txt"
        if not words_file.is_file():
            logger.warning(
                "Vosk vocabulary file is missing at %s; spelling neighbours and "
                "vocabulary membership filtering are unavailable.",
                words_file,
            )
            self._vocabulary = set()
            return self._vocabulary
        with words_file.open(encoding="utf-8") as words:
            self._vocabulary = {
                normalized
                for line in words
                if (fields := line.split())
                and (normalized := normalize_text(fields[0]))
                and len(normalized.split()) == 1
            }
        return self._vocabulary

    def _guided_vocabulary(self, expected_words: list, max_confusables_per_word: int) -> list:
        vocabulary = self._get_vocabulary()
        has_vocabulary_file = bool(vocabulary)
        available_words = vocabulary if has_vocabulary_file else None
        configured = self._load_confusables()
        grammar_words = set()

        for expected in expected_words:
            if available_words is None or expected in vocabulary:
                grammar_words.add(expected)

            choices = []
            configured_words = configured.get(expected, [])
            if isinstance(configured_words, list):
                choices.extend(configured_words)
            else:
                logger.warning("Ignoring non-list confusables for %r in %s", expected, self._confusables_path)

            if has_vocabulary_file and max_confusables_per_word > 0:
                configured_candidates = []
                for word in choices:
                    normalized = normalize_text(word) if isinstance(word, str) else ""
                    if (
                        normalized
                        and len(normalized.split()) == 1
                        and normalized != expected
                        and normalized in vocabulary
                        and normalized not in configured_candidates
                    ):
                        configured_candidates.append(normalized)
                spelling_candidates = [
                    word
                    for word, _score, _index in process.extract(
                        expected,
                        [word for word in vocabulary if word != expected],
                        scorer=fuzz.ratio,
                        limit=max_confusables_per_word,
                    )
                ]
                choices = configured_candidates + spelling_candidates
            elif max_confusables_per_word <= 0:
                choices = []

            confusable_count = 0
            for word in choices:
                normalized = normalize_text(word) if isinstance(word, str) else ""
                if (
                    not normalized
                    or len(normalized.split()) != 1
                    or normalized == expected
                    or (available_words is not None and normalized not in vocabulary)
                    or normalized in grammar_words
                ):
                    continue
                grammar_words.add(normalized)
                confusable_count += 1
                if confusable_count >= max_confusables_per_word:
                    break

        grammar_words.add("[unk]")
        return sorted(grammar_words)

    def _load_confusables(self) -> dict:
        if not self._confusables_path.is_file():
            return {}
        try:
            with self._confusables_path.open(encoding="utf-8") as source:
                data = json.load(source)
        except (OSError, json.JSONDecodeError) as exc:
            raise ApiError(
                500,
                "invalid_confusables_file",
                f"Could not read confusables file {self._confusables_path}: {exc}",
            ) from exc
        if not isinstance(data, dict):
            raise ApiError(500, "invalid_confusables_file", "The confusables file must contain a JSON object.")
        return {
            normalized: words
            for key, words in data.items()
            if isinstance(key, str)
            and (normalized := normalize_text(key))
            and len(normalized.split()) == 1
        }

    def _recognize_words(self, wav_path: Path, grammar_words: list = None) -> list:
        model = self._get_model()
        words = []

        with wave.open(str(wav_path), "rb") as wav_file:
            if (
                wav_file.getnchannels() != 1
                or wav_file.getsampwidth() != 2
                or wav_file.getframerate() != 16000
                or wav_file.getcomptype() != "NONE"
            ):
                raise ApiError(400, "invalid_audio", "Audio must be 16 kHz mono 16-bit WAV.")

            # A KaldiRecognizer holds per-request state: create one per request.
            if grammar_words is None:
                recognizer = KaldiRecognizer(model, wav_file.getframerate())
            else:
                try:
                    recognizer = KaldiRecognizer(
                        model,
                        wav_file.getframerate(),
                        json.dumps(grammar_words),
                    )
                except Exception as exc:
                    logger.exception("Vosk rejected the guided recognition grammar.")
                    raise ApiError(
                        503,
                        "recognition_grammar_unsupported",
                        f"Vosk rejected the guided recognition grammar: {exc}",
                    ) from exc
            recognizer.SetWords(True)  # include per-word timestamps and confidence

            while True:
                chunk = wav_file.readframes(4000)
                if not chunk:
                    break
                if recognizer.AcceptWaveform(chunk):  # True = a phrase just finished
                    words.extend(self._parse(recognizer.Result()))
            words.extend(self._parse(recognizer.FinalResult()))

        return words

    @staticmethod
    def _parse(raw_json: str) -> list:
        """Vosk returns JSON like {"result": [{"word","start","end","conf"}, ...]}."""
        data = json.loads(raw_json)
        return [
            RecognizedWord(
                word=item["word"],
                start=float(item["start"]),
                end=float(item["end"]),
                confidence=float(item["conf"]),
            )
            for item in data.get("result", [])
            if item.get("word", "").lower() != "[unk]"
        ]