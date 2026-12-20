import json
import wave

from services.providers import vosk_provider
from services.providers.base import RecognizedWord
from services.providers.vosk_provider import VoskRecognizer


def test_recognizer_uses_one_unconstrained_pass_and_preserves_word_data(tmp_path, monkeypatch):
    wav_path = tmp_path / "silence.wav"
    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(b"\0\0" * 8001)

    recognizer_calls = []
    consumed_chunks = []

    class FakeRecognizer:
        def __init__(self, _model, sample_rate, *args):
            recognizer_calls.append((sample_rate, args))

        def SetWords(self, enabled):
            assert enabled is True

        def AcceptWaveform(self, chunk):
            consumed_chunks.append(len(chunk))
            return len(consumed_chunks) == 1

        def Result(self):
            return json.dumps(
                {"result": [{"word": "the", "start": 0.1, "end": 0.2, "conf": 0.91}]}
            )

        def FinalResult(self):
            return json.dumps(
                {"result": [{"word": "science", "start": 0.3, "end": 0.6, "conf": 0.82}]}
            )

    monkeypatch.setattr(vosk_provider, "KaldiRecognizer", FakeRecognizer)
    recognizer = VoskRecognizer(tmp_path)
    monkeypatch.setattr(recognizer, "_get_model", lambda: object())

    result = recognizer.recognize(wav_path)

    assert recognizer_calls == [(16000, ())]
    assert consumed_chunks == [8000, 8000, 2]
    assert result.words == [
        RecognizedWord("the", 0.1, 0.2, 0.91),
        RecognizedWord("science", 0.3, 0.6, 0.82),
    ]


def test_guided_grammar_uses_expected_confusables_and_model_words(tmp_path):
    model_path = tmp_path / "model"
    graph_path = model_path / "graph"
    graph_path.mkdir(parents=True)
    (graph_path / "words.txt").write_text(
        "<eps> 0\nshe 1\nsells 2\nsee 3\nsea 4\nshells 5\n",
        encoding="utf-8",
    )
    confusables_path = tmp_path / "confusables.json"
    confusables_path.write_text('{"SHE": ["see", "not-in-model"]}', encoding="utf-8")
    recognizer = VoskRecognizer(model_path)
    recognizer._confusables_path = confusables_path

    grammar = recognizer._guided_vocabulary(["she", "sells", "seashells"], 1)

    assert "[unk]" in grammar
    assert "she" in grammar
    assert "sells" in grammar
    assert "seashells" not in grammar
    assert "see" in grammar
    assert "not-in-model" not in grammar
    assert set(grammar) - {"[unk]"} <= {"she", "sells", "see", "sea", "shells"}


def test_guided_and_free_passes_filter_unknown_token(tmp_path, monkeypatch):
    wav_path = tmp_path / "silence.wav"
    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(b"\0\0" * 8000)

    constructor_args = []

    class FakeRecognizer:
        def __init__(self, _model, sample_rate, *args):
            constructor_args.append((sample_rate, args))

        def SetWords(self, enabled):
            assert enabled is True

        def AcceptWaveform(self, _chunk):
            return False

        def Result(self):
            return json.dumps(
                {"result": [{"word": "[unk]", "start": 0.1, "end": 0.2, "conf": 0.4}]}
            )

        def FinalResult(self):
            return self.Result()

    monkeypatch.setattr(vosk_provider, "KaldiRecognizer", FakeRecognizer)
    recognizer = VoskRecognizer(tmp_path)
    monkeypatch.setattr(recognizer, "_get_model", lambda: object())

    guided, free = recognizer.recognize_guided_and_free(wav_path, "she sells", 4)

    assert len(constructor_args) == 2
    assert constructor_args[0][0] == constructor_args[1][0] == 16000
    assert json.loads(constructor_args[0][1][0]) == ["[unk]", "sells", "she"]
    assert constructor_args[1][1] == ()
    assert guided.words == []
    assert free.words == []
