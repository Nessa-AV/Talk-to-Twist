"""Load your tongue twisters into the database.

Run from the backend/ folder:   python -m db.seed
Safe to run repeatedly: existing exercises and audio paths are preserved.
Place numbered MP3 files in storage/reference before seeding to associate them.
"""
from config import Config
from db import exercise_repo
from db.database import connect, init_db

EXERCISES = [
    {
        "text": "She sells seashells by the seashore, and the shells she sells are seashells, I am sure.",
        "audio_path": "1.mp3",
        "difficulty": 3,
        "description": "Alternate between the /s/ and /ʃ/ sounds.",
        "target_phonemes": ["s", "ʃ"],
    },
    {
        "text": "Peter Piper picked a peck of pickled peppers. A peck of pickled peppers Peter Piper picked. If Peter Piper picked a peck of pickled peppers, where's the peck of pickled peppers Peter Piper picked?",
        "audio_path": "2.mp3",
        "difficulty": 4,
        "description": "Repeat the /p/ sound clearly without dropping consonants.",
        "target_phonemes": ["p"],
    },
    {
        "text": "Can you imagine an imaginary menagerie manager imagining managing an imaginary menagerie.",
        "audio_path": "3.mp3",
        "difficulty": 3 ,
        "description": "Repeat nasal /m/ and /n/ consonants alongside shifting vowels and /dʒ/ sounds across rapid alliteration.",
        "target_phonemes": ["m", "n", "dʒ"],
    },
    {
        "text": "Four funny friends flew from France for a fantastic family holiday.",
        "audio_path": "4.mp3",
        "difficulty": 2,
        "description": "Repeat the /f/ and /l/ sounds clearly while keeping pace across repeated clauses.",
        "target_phonemes": ["f", "l"],
    },
    {
        "text": "A truly adventurous traveller travels through treacherous terrain to discover extraordinary destinations.",
        "audio_path": "5.mp3",
        "difficulty": 3,
        "description": "Navigate the /t/ and /r/ sounds through challenging phonetic terrain.",
        "target_phonemes": ["t", "r"],
    },
    {
        "text": "Three thoughtful thinkers thought thoroughly though thirty theoretical theories.",
        "audio_path": "6.mp3",
        "difficulty": 2,
        "description": "Repeat the /θ/ and /ð/ sounds clearly.",
        "target_phonemes": ["θ", "ð"],
    },
    {
        "text": "A fat black cat run after a fat black rat, but the fat black rat ran away from the fat black cat.",
        "audio_path": "7.mp3",
        "difficulty": 3,
        "description": "Repeat /æ/ vowels and crisp /k/, /t/, and /b/ stops while keeping pace across repeated clauses.",
        "target_phonemes": ["æ", "k", "t", "b"],
    },
    {
        "text": "The guide gave the guests gorgeous glimpses of grand historical gardens.",
        "audio_path": "8.mp3",
        "difficulty": 3,
        "description": "Repeat the /g/ and /dʒ/ sounds clearly.",
        "target_phonemes": ["g", "dʒ"],
    },
    {
        "text": "Extraordinary explorers exchanged exhilarating experiences during the exhausting expedition across inaccessible islands.",
        "audio_path": "9.mp3",
        "difficulty": 3,
        "description": "Navigate multi-syllable words with shifting stress and /ɪ/, /ɛ/, and /æ/ vowels while keeping clean articulation across clusters.",
        "target_phonemes": ["ɪ", "ɛ", "æ"],
    },
    {
        "text": "Busy bakers bake beautiful batches of buttery brown bread.",
        "audio_path": "10.mp3",
        "difficulty": 3,
        "description": "Repeat voiced /b/ stops and /r/ glides across rapid alliteration while shifting between /ɪ/, /eɪ/, /ʌ/, and /ɛ/ vowels.",
        "target_phonemes": ["b", "r", "ɛ"],
    },
    {
        "text": "The sleepless student studied science seeking the secret of sound sleep.",
        "audio_path": "11.mp3",
        "difficulty": 3,
        "description": "Repeat the /s/ and /l/ sounds clearly while maintaining rhythm and articulation.",
        "target_phonemes": ["s", "l"],
    },
]


def seed() -> None:
    init_db(Config.DATABASE_PATH)
    db = connect(Config.DATABASE_PATH)
    try:
        existing = {
            row["text"]: row
            for row in db.execute("SELECT id, text, audio_path FROM exercises")
        }
        added = 0
        associated = 0
        for exercise in EXERCISES:
            audio_path = exercise["audio_path"]
            audio_exists = (Config.REFERENCE_AUDIO_DIR / audio_path).is_file()
            row = existing.get(exercise["text"])
            if row:
                if (
                    audio_exists
                    and row["audio_path"] is None
                    and exercise_repo.set_audio_path_if_missing(db, row["id"], audio_path)
                ):
                    associated += 1
                continue
            data = dict(exercise)
            if not audio_exists:
                data["audio_path"] = None
            exercise_repo.create_exercise(db, data)
            added += 1
        print(
            f"Seed finished: {added} added, {len(EXERCISES) - added} already present, "
            f"{associated} audio paths associated."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()