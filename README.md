# Talk to Twist

A personal English tongue-twister pronunciation trainer.
Backend: Flask + SQLite + Vosk (offline speech recognition) + RapidFuzz (text comparison).
Frontend: Next.js + Tailwind (added in Stage 4+).

## How it works

1. The app lists exercises (tongue twister + IPA + a reference MP3 that you upload).
2. The user records themselves and uploads the recording.
3. The backend validates it, converts it with ffmpeg, runs Vosk, then compares the recognized text with the expected text.
4. The API returns structured JSON: recognition, text match, speech metrics.

The user's recording is processed in a temporary folder and deleted right away. Only reference MP3s are stored.

## What the analysis does and does not mean

| Part | Source | Meaning |
|---|---|---|
| `recognition` | Vosk | Which words the engine heard, with timestamps and confidence |
| `text_match` | RapidFuzz + difflib | String comparison between heard text and target text |
| `speech_metrics` | Vosk timestamps | Words per second, pauses between words |
| `pronunciation_assessment` | future provider | Real pronunciation scoring. Off for now (`available: false`) |

- `text_match` is **not** phonetic accuracy. Vosk may "correct" a mispronounced word into the right one.
- Exercise grammar is run only as a shadow cross-check. The unconstrained transcript remains the basis for text comparison and retry decisions because the small Vosk model can force expected words under grammar constraints.
- RapidFuzz is a text-similarity library. It is not a speech-recognition model and never sees audio.
- If Vosk can't recognize the speech reliably, the API returns `status: "retry_required"`. That is **not** a verdict on pronunciation.
- IPA is stored and displayed only. It is not used in analysis.

## Folder structure

```
backend/
  app.py                  app factory, wiring, /api/health
  config.py               settings from .env
  extensions.py           shared Flask-Limiter instance
  errors.py               JSON error format
  db/                     schema.sql, database.py, exercise_repo.py, seed.py
  generate_reference_audio.py  optional review-only Piper generator
  routes/                 exercises.py (public), admin.py (token), analysis.py
  services/
    reference_audio.py    validate/store/delete reference MP3s
    audio.py              validate/convert user recordings (ffmpeg)
    speech_metrics.py     speech rate + pauses
    analyzer.py           combines everything, decides ok / retry_required
    providers/            base.py (interfaces), vosk_provider.py, azure_provider.py (empty stub)
    validation/           text_validator.py (RapidFuzz)
  storage/reference/      uploaded reference MP3s
  models/                 Vosk model
  tests/
```

## Requirements

- Python 3.10+
- ffmpeg on your PATH
  - macOS: `brew install ffmpeg`
  - Windows: `winget install Gyan.FFmpeg`, then open a new terminal
  - Ubuntu/Debian: `sudo apt install ffmpeg`
- A Vosk model (below)
- Waitress for production serving on Windows (included in `requirements.txt`)

## Setup

```bash
cd backend
python -m venv venv
# macOS/Linux:      source venv/bin/activate
# Windows PowerShell: venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env      # Windows: copy .env.example .env
```

1. Generate an admin token and paste it as `ADMIN_TOKEN` in `.env`:
   `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. Download `vosk-model-small-en-us-0.15` from https://alphacephei.com/vosk/models, unzip it into `backend/models/`.
   The folder `backend/models/vosk-model-small-en-us-0.15/` must contain `am`, `conf`, `graph`... directly.
   If your folder name differs, change `VOSK_MODEL_PATH` in `.env`.
3. Run `python -m db.seed` to add the starter tongue twisters to the database.
   The seed is safe to rerun; add or edit entries in `EXERCISES` in `db/seed.py`
   for your own practice set. (Or manage exercises through the admin API below.)

## Run (development)

```bash
flask --app app run --port 5001
```

This is the Flask development server; do not expose it to the public internet.
Check `http://127.0.0.1:5001/api/health`. The Vosk and ffmpeg flags should be `true`.
(Port 5001 avoids a clash with macOS AirPlay on port 5000.)

## Run in production

On Windows, use Waitress rather than Flask's development server:

```powershell
cd backend
$env:APP_ENV = "production"
waitress-serve --call app:create_app --listen=127.0.0.1:5001
```

Terminate HTTPS at a trusted reverse proxy and do not expose the Waitress port
directly to the internet. Set `COOKIE_SECURE=true` in production so authentication
cookies are sent only over HTTPS. With `APP_ENV=production`, the app requires
`SECRET_KEY`, forces secure session cookies, and disables Flask debug mode.
Use a shared rate-limit storage backend when running multiple worker processes;
the default in-memory limiter is per process.

## Try it with curl

Windows: use `curl.exe` (plain `curl` is a PowerShell alias), or Git Bash. For JSON bodies in PowerShell, put the JSON in a file and use `-d "@exercise.json"`.

```bash
TOKEN=your_admin_token
API=http://127.0.0.1:5001/api

# Create an exercise
curl -X POST $API/admin/exercises \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"text":"She sells seashells by the seashore.","ipa":"your IPA","difficulty":2,"target_phonemes":["s","ʃ"]}'

# Upload a reference MP3 for exercise 1 (replaces any previous one)
curl -X PUT $API/admin/exercises/1/audio \
  -H "Authorization: Bearer $TOKEN" -F "audio=@twister1.mp3;type=audio/mpeg"

# Edit / delete
curl -X PATCH  $API/admin/exercises/1 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"difficulty":3}'
curl -X DELETE $API/admin/exercises/1 -H "Authorization: Bearer $TOKEN"

# Public endpoints
curl "$API/exercises?phoneme=ʃ&difficulty=2"
curl $API/exercises/1
curl -o ref.mp3 $API/exercises/1/audio

# Analyze a recording (WAV, M4A, WebM, OGG or MP4)
curl -X POST $API/analyze -F "exercise_id=1" -F "audio=@my_recording.wav"
```

Record `my_recording.wav` with any voice recorder or Audacity.

## API endpoints

| Method | URL | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` | none | Setup self-check |
| GET | `/api/exercises` | none | List. Filters: `phoneme`, `difficulty` |
| GET | `/api/exercises/<id>` | none | One exercise |
| GET | `/api/exercises/<id>/audio` | none | Reference MP3 (same file for everyone) |
| GET | `/api/auth/providers` | none | Reports configured sign-in providers |
| POST | `/api/auth/register` | none | Create an email/password account |
| POST | `/api/auth/login` | none | Sign in with email/password |
| POST | `/api/auth/logout` | session | End the current session |
| GET | `/api/auth/<provider>/login` | none | Start Google or Facebook OAuth |
| GET | `/api/auth/<provider>/callback` | OAuth | Complete Google or Facebook OAuth |
| GET | `/api/me` | optional | Current user (`null` for guests) |
| GET/PATCH/DELETE | `/api/me` | session | View/update/delete the signed-in account |
| GET/DELETE | `/api/me/progress` | session | View/clear saved practice progress |
| POST | `/api/analyze` | optional | Form fields: `exercise_id`, `audio`; saves eligible attempts when signed in |
| POST | `/api/admin/exercises` | admin | Create (JSON) |
| PUT/PATCH | `/api/admin/exercises/<id>` | admin | Update the fields you send |
| DELETE | `/api/admin/exercises/<id>` | admin | Delete row + its MP3 |
| PUT | `/api/admin/exercises/<id>/audio` | admin | Upload MP3 (form field `audio`) |

Admin auth: header `Authorization: Bearer <ADMIN_TOKEN>`.
Errors always look like `{"error": {"code": "...", "message": "..."}}`.

### `/api/analyze` response (shape)

```json
{
  "status": "ok",
  "retry_reasons": [],
  "message": "...",
  "exercise_id": 1,
  "recording_duration_seconds": 4.1,
  "recognition": {"engine": "vosk", "transcript": "...", "average_confidence": 0.9,
                  "min_word_confidence": 0.7, "words": [{"word": "she", "start": 0.4, "end": 0.6, "confidence": 1.0}]},
  "text_match": {"validator": "rapidfuzz", "similarity": 92.3, "word_match_ratio": 0.857,
                 "expected_words": [], "recognized_words": [], "missing_words": [],
                 "substituted_words": [{"expected": "sea", "recognized": "see"}], "extra_words": []},
  "speech_metrics": {"word_count": 7, "speaking_duration_seconds": 3.2, "words_per_second": 2.19,
                     "pause_threshold_seconds": 0.3, "pauses": [], "longest_pause_seconds": 0.0},
  "pronunciation_assessment": {"available": false, "provider": null, "overall_score": null, "details": null}
}
```

`status` is `"retry_required"` when `retry_reasons` is non-empty (`no_speech_recognized`, `low_recognition_confidence`, `low_text_similarity`).
When no speech is recognized, `text_match` and `speech_metrics` are `null`.
Unreadable audio, wrong type, or a recording that is too short or too long returns a 400 error instead.

## Database schema

- `exercises(id, text, ipa, difficulty 1-5, audio_path, description, created_at, updated_at)`
- `phonemes(id, symbol UNIQUE)`
- `exercise_phonemes(exercise_id, phoneme_id)`: many-to-many link, `ON DELETE CASCADE`

`audio_path` holds only the MP3 file name inside `REFERENCE_AUDIO_DIR`.

### Stable reference audio files

The seed data maps the existing exercise order to the internal filenames
`1.mp3` through `11.mp3`. These numbers and file names are not included in the
exercise API response. Exercise database IDs are left unchanged, and the audio
endpoint resolves each file through that exercise's existing `audio_path`.

To add reference audio manually, place the reviewed MP3s in
`backend/storage/reference/` with the corresponding numbered names, without
replacing files that are already there, then run `python -m db.seed` from
`backend/`. The seed associates a file only when it exists and the exercise has
no audio path yet. All users then receive the same file for an exercise. The
audio directory is local/ignored and must be copied to each deployment.

### Optional offline audio generation

Piper is not installed in the current environment. To use it, install
`piper-tts` yourself. Listen to the [voice samples](https://rhasspy.github.io/piper-samples),
choose an English voice/accent, and check its voice-specific model card and
license before downloading. For example:

```powershell
cd backend
python -m pip install piper-tts
python -m piper_tts.download_voices en_US-lessac-medium --data-dir models/piper
python generate_reference_audio.py --model en_US-lessac-medium --data-dir models/piper
```

The script writes unlinked MP3s under
`storage/reference/review_pending/`; they are not served as references. Listen
to each generated file and review it first. Only after approval, move it to the
top-level reference folder using its numbered name, then run `python -m db.seed`
to associate it. The script never overwrites existing files or downloads voices.

Piper itself is GPL-3.0; each voice has its own license and may have additional
attribution or commercial-use restrictions. Review both before distribution:
[Piper voice documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md).

## Tuning

`MIN_RECOGNITION_CONFIDENCE` and `MIN_TEXT_SIMILARITY` in `.env` are starting points. Test with your own microphone and adjust.

## Tests

```bash
python -m pytest        # run from backend/; install with: pip install pytest
```

## Authentication and social sign-in

Email/password registration and login use Argon2 password hashes and
server-side sessions. Only a hash of the session token is stored in SQLite.
Guests can still practice; signed-in users have eligible attempts saved to
their account.

OAuth credentials belong only in `backend/.env`; never put them in the frontend.
Set a long random `SECRET_KEY` (required for OAuth state), and set
`PUBLIC_BASE_URL` to the exact public frontend origin. Add these callback URLs
to the provider consoles:

- Google: `${PUBLIC_BASE_URL}/api/auth/google/callback`
- Facebook: `${PUBLIC_BASE_URL}/api/auth/facebook/callback`

For local development with the defaults, the exact URLs are
`http://localhost:3000/api/auth/google/callback` and
`http://localhost:3000/api/auth/facebook/callback`. Configure Google OAuth with
the `openid email profile` scopes. Enable Facebook Login and its `email`
permission. The corresponding `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
`FACEBOOK_APP_ID`, and `FACEBOOK_APP_SECRET` variables are in
`backend/.env.example`. A provider is shown as unavailable until its credentials
and `SECRET_KEY` are set. Social sign-in creates a new account on first use and
signs the user into the existing account on later visits.

Apple sign-in is not implemented: it requires Apple-specific signing-key
configuration not present in this project. Microsoft authentication is not
supported. For production, use HTTPS and set `COOKIE_SECURE=true`.

The `/api/analyze` endpoint is limited to 20 requests per minute per client IP.
Admin-token requests are limited to 10 per minute.

## Future provider integration

`services/providers/base.py` defines `PronunciationAssessor`. `azure_provider.py` is an empty stub: no SDK, no credentials, no network calls. Nothing paid is used anywhere.

## Troubleshooting

- `ffmpeg_found: false`: install ffmpeg, then open a new terminal.
- `vosk_model_found: false`: check the model folder and `VOSK_MODEL_PATH`.
- 503 `admin_disabled`: set `ADMIN_TOKEN` in `.env` and restart.
- The first analysis is slow because the Vosk model loads on first use.