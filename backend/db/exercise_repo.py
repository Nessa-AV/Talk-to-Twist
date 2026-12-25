"""All SQL for exercises lives here, so routes never contain SQL.

Every query uses ? placeholders. Never build SQL by pasting user input
into the string: that is how SQL injection happens.
"""
from db.timeutil import utc_now

_SELECT = """
SELECT e.id, e.text, e.ipa, e.difficulty, e.audio_path, e.description,
       e.created_at, e.updated_at,
       STRING_AGG(p.symbol, '|') AS phonemes
FROM exercises e
LEFT JOIN exercise_phonemes ep ON ep.exercise_id = e.id
LEFT JOIN phonemes p           ON p.id = ep.phoneme_id
"""

# Only these columns may be changed through update_exercise().
_UPDATABLE_COLUMNS = ("text", "ipa", "difficulty", "description")


def _to_dict(row) -> dict:
    """Turn a DB row into the public JSON shape (no server file paths)."""
    has_audio = bool(row["audio_path"])
    return {
        "id": row["id"],
        "text": row["text"],
        "ipa": row["ipa"],
        "difficulty": row["difficulty"],
        "description": row["description"],
        "target_phonemes": sorted(row["phonemes"].split("|")) if row["phonemes"] else [],
        "has_audio": has_audio,
        "audio_url": f"/api/exercises/{row['id']}/audio" if has_audio else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_exercises(db, phoneme=None, difficulty=None) -> list:
    where, params = [], []
    if phoneme:
        # A subquery keeps ALL phonemes of a matching exercise in the result.
        where.append(
            "e.id IN (SELECT ep.exercise_id FROM exercise_phonemes ep "
            "JOIN phonemes p ON p.id = ep.phoneme_id WHERE p.symbol = ?)"
        )
        params.append(phoneme)
    if difficulty is not None:
        where.append("e.difficulty = ?")
        params.append(difficulty)

    sql = _SELECT
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " GROUP BY e.id ORDER BY e.difficulty, e.id"
    return [_to_dict(row) for row in db.execute(sql, params).fetchall()]


def get_exercise(db, exercise_id: int):
    row = db.execute(_SELECT + " WHERE e.id = ? GROUP BY e.id", (exercise_id,)).fetchone()
    return _to_dict(row) if row else None


def get_audio_path(db, exercise_id: int):
    row = db.execute("SELECT audio_path FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    return row["audio_path"] if row else None


def _set_phonemes(db, exercise_id: int, symbols: list) -> None:
    """Replace the exercise's phoneme links (caller manages the transaction)."""
    db.execute("DELETE FROM exercise_phonemes WHERE exercise_id = ?", (exercise_id,))
    for symbol in dict.fromkeys(symbols):  # de-duplicate, keep order
        db.execute("INSERT INTO phonemes (symbol) VALUES (?) ON CONFLICT DO NOTHING", (symbol,))
        phoneme_id = db.execute(
            "SELECT id FROM phonemes WHERE symbol = ?", (symbol,)
        ).fetchone()["id"]
        db.execute(
            "INSERT INTO exercise_phonemes (exercise_id, phoneme_id) VALUES (?, ?) "
            "ON CONFLICT DO NOTHING",
            (exercise_id, phoneme_id),
        )


def create_exercise(db, data: dict) -> int:
    with db:  # one transaction: commits on success, rolls back on error
        exercise_id = db.execute(
            "INSERT INTO exercises (text, ipa, difficulty, audio_path, description) "
            "VALUES (?, ?, ?, ?, ?) RETURNING id",
            (
                data["text"],
                data.get("ipa", ""),
                data.get("difficulty", 1),
                data.get("audio_path"),
                data.get("description"),
            ),
        ).fetchone()["id"]
        _set_phonemes(db, exercise_id, data.get("target_phonemes", []))
    return exercise_id


def update_exercise(db, exercise_id: int, data: dict) -> bool:
    """Update only the fields present in `data`. Returns False if not found."""
    # Column names come from our own whitelist, never from the client.
    columns = [c for c in _UPDATABLE_COLUMNS if c in data]
    assignments = "".join(f"{c} = ?, " for c in columns)
    sql = f"UPDATE exercises SET {assignments}updated_at = ? WHERE id = ?"
    values = [data[c] for c in columns] + [utc_now(), exercise_id]

    with db:
        cursor = db.execute(sql, values)
        if cursor.rowcount == 0:
            return False
        if "target_phonemes" in data:
            _set_phonemes(db, exercise_id, data["target_phonemes"])
    return True


def delete_exercise(db, exercise_id: int):
    """Delete the row. Returns (found, audio_path) so the caller can delete the file."""
    audio_path = get_audio_path(db, exercise_id)
    with db:
        cursor = db.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))
    return cursor.rowcount > 0, audio_path  # phoneme links go via ON DELETE CASCADE


def set_audio_path(db, exercise_id: int, new_path: str):
    """Point the exercise at a new MP3. Returns the previous path (or None)."""
    old_path = get_audio_path(db, exercise_id)
    with db:
        db.execute(
            "UPDATE exercises SET audio_path = ?, updated_at = ? WHERE id = ?",
            (new_path, utc_now(), exercise_id),
        )
    return old_path


def set_audio_path_if_missing(db, exercise_id: int, filename: str) -> bool:
    """Associate a permanent MP3 without replacing an existing reference."""
    with db:
        cursor = db.execute(
            "UPDATE exercises SET audio_path = ?, updated_at = ? "
            "WHERE id = ? AND audio_path IS NULL",
            (filename, utc_now(), exercise_id),
        )
    return cursor.rowcount > 0
