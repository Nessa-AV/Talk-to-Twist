import array
import math
import shutil
import wave

import pytest

from services.audio import convert_to_wav

FFMPEG_BIN = shutil.which("ffmpeg")


@pytest.mark.skipif(FFMPEG_BIN is None, reason="ffmpeg is required for audio conversion")
def test_convert_to_wav_resamples_to_mono_16khz_pcm(tmp_path):
    source = tmp_path / "source.wav"
    converted = tmp_path / "converted.wav"
    sample_rate = 48000
    samples = array.array("h")
    for frame in range(sample_rate):
        sample = int(12000 * math.sin(2 * math.pi * 440 * frame / sample_rate))
        samples.extend((sample, sample))

    with wave.open(str(source), "wb") as wav_file:
        wav_file.setnchannels(2)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(samples.tobytes())

    convert_to_wav(source, converted, FFMPEG_BIN)

    with wave.open(str(converted), "rb") as wav_file:
        assert wav_file.getframerate() == 16000
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getcomptype() == "NONE"
        assert wav_file.getnframes() == 16000
