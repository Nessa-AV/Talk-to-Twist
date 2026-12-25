"""Saving and reading a user's practice progress (numbers and words, never audio)."""
from db import user_repo
from db.timeutil import iso_utc, utc_now


def _round(value, digits: int = 1):
    return None if value is None else round(value, digits)


def save_attempt(db, user_id: int, exercise_id: int, result: dict) -> int:
    """Store one usable (status == 'ok') analysis result."""
    match = result["text_match"]
    metrics = result["speech_metrics"]
    with db:
        attempt_id = db.execute(
            "INSERT INTO attempts (user_id, exercise_id, similarity, word_match_ratio, "
            "words_per_second, pause_count, recognition_confidence) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (
                user_id,
                exercise_id,
                match["similarity"],
                match["word_match_ratio"],
                metrics["words_per_second"],
                len(metrics["pauses"]),
                result["recognition"]["average_confidence"],
            ),
        ).fetchone()["id"]
        rows = [(attempt_id, word, "missing", None) for word in match["missing_words"]]
        rows += [
            (attempt_id, item["expected"], "substituted", item["recognized"])
            for item in match["substituted_words"]
        ]
        db.executemany(
            "INSERT INTO attempt_words (attempt_id, expected_word, issue, recognized_word) "
            "VALUES (?, ?, ?, ?)",
            rows,
        )
    return attempt_id


def get_progress(db, user_id: int) -> dict:
    totals = db.execute(
        "SELECT COUNT(*) AS attempts, AVG(similarity) AS avg_similarity, MAX(created_at) AS last_at "
        "FROM attempts WHERE user_id = ?",
        (user_id,),
    ).fetchone()

    exercises = db.execute(
        "SELECT a.exercise_id, e.text, COUNT(*) AS attempts, AVG(a.similarity) AS avg_similarity, "
        "MAX(a.similarity) AS best_similarity, MAX(a.created_at) AS last_at "
        "FROM attempts a JOIN exercises e ON e.id = a.exercise_id "
        "WHERE a.user_id = ? GROUP BY a.exercise_id, e.text ORDER BY last_at DESC",
        (user_id,),
    ).fetchall()

    words = db.execute(
        "SELECT aw.expected_word AS word, COUNT(*) AS times, "
        "COUNT(*) FILTER (WHERE aw.issue = 'missing') AS missing, "
        "COUNT(*) FILTER (WHERE aw.issue = 'substituted') AS substituted "
        "FROM attempt_words aw JOIN attempts a ON a.id = aw.attempt_id "
        "WHERE a.user_id = ? GROUP BY aw.expected_word ORDER BY times DESC, word LIMIT 10",
        (user_id,),
    ).fetchall()

    phonemes = db.execute(
        "SELECT p.symbol, COUNT(*) AS attempts, AVG(a.similarity) AS avg_similarity "
        "FROM attempts a "
        "JOIN exercise_phonemes ep ON ep.exercise_id = a.exercise_id "
        "JOIN phonemes p ON p.id = ep.phoneme_id "
        "WHERE a.user_id = ? GROUP BY p.symbol ORDER BY avg_similarity ASC",
        (user_id,),
    ).fetchall()

    recent = db.execute(
        "SELECT a.id, a.exercise_id, e.text, a.created_at, a.similarity, a.words_per_second "
        "FROM attempts a JOIN exercises e ON e.id = a.exercise_id "
        "WHERE a.user_id = ? ORDER BY a.created_at DESC, a.id DESC LIMIT 20",
        (user_id,),
    ).fetchall()

    return {
        "totals": {
            "attempts": totals["attempts"],
            "average_similarity": _round(totals["avg_similarity"]),
            "last_attempt_at": iso_utc(totals["last_at"]),
        },
        "exercises": [
            {
                "exercise_id": r["exercise_id"],
                "text": r["text"],
                "attempts": r["attempts"],
                "average_similarity": _round(r["avg_similarity"]),
                "best_similarity": _round(r["best_similarity"]),
                "last_attempt_at": iso_utc(r["last_at"]),
            }
            for r in exercises
        ],
        "problem_words": [
            {
                "word": r["word"],
                "times": r["times"],
                "missing": r["missing"],
                "substituted": r["substituted"],
            }
            for r in words
        ],
        "phonemes": [
            {
                "symbol": r["symbol"],
                "attempts": r["attempts"],
                "average_similarity": _round(r["avg_similarity"]),
            }
            for r in phonemes
        ],
        "recent": [
            {
                "id": r["id"],
                "exercise_id": r["exercise_id"],
                "text": r["text"],
                "created_at": iso_utc(r["created_at"]),
                "similarity": _round(r["similarity"]),
                "words_per_second": _round(r["words_per_second"], 2),
            }
            for r in recent
        ],
    }


def delete_progress(db, user_id: int) -> None:
    with db:
        db.execute("DELETE FROM attempts WHERE user_id = ?", (user_id,))  # words cascade


def export_user_data(db, user_row) -> dict:
    """Everything we store about the user, for the 'Download my data' button."""
    attempts = db.execute(
        "SELECT a.id, a.exercise_id, e.text AS exercise_text, a.created_at, a.similarity, "
        "a.word_match_ratio, a.words_per_second, a.pause_count, a.recognition_confidence "
        "FROM attempts a JOIN exercises e ON e.id = a.exercise_id "
        "WHERE a.user_id = ? ORDER BY a.id",
        (user_row["id"],),
    ).fetchall()
    issues = db.execute(
        "SELECT aw.attempt_id, aw.expected_word, aw.issue, aw.recognized_word "
        "FROM attempt_words aw JOIN attempts a ON a.id = aw.attempt_id "
        "WHERE a.user_id = ? ORDER BY aw.id",
        (user_row["id"],),
    ).fetchall()

    by_attempt = {}
    for row in issues:
        by_attempt.setdefault(row["attempt_id"], []).append(
            {
                "expected_word": row["expected_word"],
                "issue": row["issue"],
                "recognized_word": row["recognized_word"],
            }
        )

    return {
        "exported_at": iso_utc(utc_now()),
        "account": user_repo.to_public(db, user_row),
        "attempts": [
            {
                "id": a["id"],
                "exercise_id": a["exercise_id"],
                "exercise_text": a["exercise_text"],
                "created_at": iso_utc(a["created_at"]),
                "text_match_similarity": a["similarity"],
                "word_match_ratio": a["word_match_ratio"],
                "words_per_second": a["words_per_second"],
                "pause_count": a["pause_count"],
                "recognition_confidence": a["recognition_confidence"],
                "word_issues": by_attempt.get(a["id"], []),
            }
            for a in attempts
        ],
    }
