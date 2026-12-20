# TalkToTwist frontend

Next.js (App Router) + React + TypeScript + Tailwind CSS. Talks to the Flask backend in `../backend`.

## Setup

```bash
npm install
cp .env.example .env.local      # Windows: copy .env.example .env.local
```

Edit `.env.local`:

| Variable | Purpose |
|---|---|
| `BACKEND_URL` | Where Flask runs (default `http://127.0.0.1:5001`). Used only by the Next.js server to forward `/api/*` requests, so no CORS setup is needed. |
| `NEXT_PUBLIC_API_BASE_URL` | Leave empty to use the built-in forwarding (recommended). Set a full URL only to call the backend directly, which also requires CORS on the backend. |

No secrets live in the frontend. Admin routes (`/api/admin/*`) are not forwarded.
Google and Facebook OAuth credentials, session secrets, and callback setup are
configured on the backend only; see the root README's authentication section.
Email sign-in is at `/signin` and email account creation is at `/signup`.

## Run

1. Start the backend (in `backend/`): `flask --app app run --debug --port 5001`
2. Start the frontend (in `frontend/`): `npm run dev`
3. Open http://localhost:3000

Use `localhost`, not your LAN IP: browsers only allow microphone access on `localhost` or `https://`.
To test on a phone, run `npm run dev -- --experimental-https` and open the https address.

## Structure

```
src/app/                  pages (home, exercises/[id])
src/components/           UI components
src/hooks/useAudioRecorder.ts   MediaRecorder logic
src/lib/api.ts            all backend calls
src/lib/types.ts          API response types
src/lib/alignWords.ts     word-by-word alignment for the comparison view
```

## Checks

```bash
npm run build     # type-checks and builds
npm run lint
```