"""Speech rate and pauses, computed from word timestamps only.

These are timing facts, not quality judgments. Works with any recognizer
that returns objects with .word, .start and .end.
"""


def compute_speech_metrics(words: list, pause_threshold_seconds: float = 0.3) -> dict:
    if not words:
        return {
            "word_count": 0,
            "speaking_duration_seconds": 0.0,
            "words_per_second": 0.0,
            "pause_threshold_seconds": pause_threshold_seconds,
            "pauses": [],
            "longest_pause_seconds": 0.0,
        }

    # Speaking time = first word start to last word end (silence at the edges excluded).
    speaking_duration = words[-1].end - words[0].start
    words_per_second = len(words) / speaking_duration if speaking_duration > 0 else 0.0

    pauses = []
    for previous, current in zip(words, words[1:]):
        gap = current.start - previous.end
        if gap >= pause_threshold_seconds:
            pauses.append(
                {
                    "after_word": previous.word,
                    "before_word": current.word,
                    "gap_seconds": round(gap, 2),
                }
            )

    return {
        "word_count": len(words),
        "speaking_duration_seconds": round(speaking_duration, 2),
        "words_per_second": round(words_per_second, 2),
        "pause_threshold_seconds": pause_threshold_seconds,
        "pauses": pauses,
        "longest_pause_seconds": max((p["gap_seconds"] for p in pauses), default=0.0),
    }