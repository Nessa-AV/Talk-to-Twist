-- Tongue-twister exercises. audio_path is the MP3 file name inside
-- REFERENCE_AUDIO_DIR (never an absolute path).
CREATE TABLE IF NOT EXISTS exercises (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    text        TEXT    NOT NULL,
    ipa         TEXT    NOT NULL DEFAULT '',
    difficulty  INTEGER NOT NULL DEFAULT 1 CHECK (difficulty BETWEEN 1 AND 5),
    audio_path  TEXT,
    description TEXT,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Target phonemes, e.g. 's' and 'ʃ'. One row per distinct symbol.
CREATE TABLE IF NOT EXISTS phonemes (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL UNIQUE
);

-- Many-to-many link: one exercise can target several phonemes and
-- one phoneme appears in many exercises.
CREATE TABLE IF NOT EXISTS exercise_phonemes (
    exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    phoneme_id  INTEGER NOT NULL REFERENCES phonemes(id)  ON DELETE CASCADE,
    PRIMARY KEY (exercise_id, phoneme_id)
);

CREATE INDEX IF NOT EXISTS idx_exercise_phonemes_phoneme
    ON exercise_phonemes(phoneme_id);

-- ===================== Accounts =====================

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    email          TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    email_verified INTEGER NOT NULL DEFAULT 0,
    display_name   TEXT    NOT NULL,
    password_hash  TEXT,                       -- NULL for Google-only accounts
    created_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at  TEXT
);

-- One row per "way to sign in" linked to a user (e.g. provider = 'google').
CREATE TABLE IF NOT EXISTS auth_identities (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider         TEXT    NOT NULL,
    provider_user_id TEXT    NOT NULL,
    created_at       TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider, provider_user_id)
);

-- Server-side sessions. Only a SHA-256 hash of the cookie token is stored.
CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id);

-- Temporary, pseudonymous state for persistent login throttling.
CREATE TABLE IF NOT EXISTS login_attempts (
    bucket_type     TEXT    NOT NULL CHECK (bucket_type IN ('account', 'ip')),
    bucket_hash     TEXT    NOT NULL,
    failure_count   INTEGER NOT NULL CHECK (failure_count BETWEEN 1 AND 5),
    next_attempt_at REAL    NOT NULL,
    locked_until    REAL,
    updated_at      REAL    NOT NULL,
    PRIMARY KEY (bucket_type, bucket_hash)
);
CREATE INDEX IF NOT EXISTS idx_login_attempts_updated ON login_attempts(updated_at);

-- ===================== Progress =====================
-- Numbers and words only. Audio is never stored.

CREATE TABLE IF NOT EXISTS attempts (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id                INTEGER NOT NULL REFERENCES users(id)     ON DELETE CASCADE,
    exercise_id            INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    created_at             TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    similarity             REAL    NOT NULL,   -- text match 0-100
    word_match_ratio       REAL    NOT NULL,   -- 0-1
    words_per_second       REAL    NOT NULL,
    pause_count            INTEGER NOT NULL,
    recognition_confidence REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_user ON attempts(user_id, created_at);

-- Words the recognizer did not hear (missing) or heard differently (substituted).
CREATE TABLE IF NOT EXISTS attempt_words (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id     INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    expected_word  TEXT    NOT NULL,
    issue          TEXT    NOT NULL CHECK (issue IN ('missing', 'substituted')),
    recognized_word TEXT
);
CREATE INDEX IF NOT EXISTS idx_attempt_words_attempt ON attempt_words(attempt_id);