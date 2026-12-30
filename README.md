# MaktabKhoone Downloader

A fast, local web app that signs in to [MaktabKhoone](https://maktabkhooneh.org) over plain
HTTP (`httpx`, no browser), extracts a Course's videos in their original chapter/lesson
hierarchy, and downloads them one after another with live progress and logs.

![Dashboard demo: paste a course link, select lessons, and follow download progress and logs](docs/assets/dashboard-demo.gif)

[Watch the 20-second dashboard demo with sound](docs/assets/dashboard-demo.mp4)

## Features

- Pure-`httpx` login and session caching (no Selenium / browser required)
- Course extraction via MaktabKhoone's LMS HTTP APIs (lecture/video units only)
- Best available direct MP4 quality first (720p/1080p when offered), HLS fallback
- Original hierarchy and Persian titles preserved:
  `downloads/<course title> (<id>)/<NN - chapter>/<NN - lesson>.mp4`
- Resumable direct downloads (`Range`), skip-existing, force redownload, cancel/resume
- Sequential queue: one course job and one video at a time, persisted in Postgres
- Automatic enrollment when a course or video request is denied with `403`
- Vue 3 RTL dashboard with SSE (snapshot, job, video, log, and alert events)
- Inline link-copy guide with a Remotion motion captured from the real course page

## Setup

Requirements: Python 3.11+, [`uv`](https://docs.astral.sh/uv/), Docker Compose, Node.js
only if you want to rebuild the frontend, and `ffmpeg` only for HLS fallback downloads.

1. Install Python dependencies:

```shell
uv sync
```

2. Configure credentials in `.env` (see `.env.example`):

```shell
cp .env.example .env
```

```dotenv
MAKTABKHOONE_EMAIL=you@example.com
MAKTABKHOONE_PASSWORD=your-password
```

3. Start Postgres:

```shell
docker compose up -d db
```

4. Build the frontend (already built `frontend/dist` is gitignored, so build it once):

```shell
cd frontend
npm install
npm run build
cd ..
```

5. Run the app:

```shell
uv run maktabkhoone-web
```

Open <http://127.0.0.1:8000>.

Paste a course link and extract its video list. Then select the videos you want, drag them
into order (or use the arrow buttons), and start the download. You can export one video link
as a text file or all course links as JSON. Bulk exports list any unavailable videos, and
exported URLs may expire. Each course entry shows progress for its latest selection and
keeps the logs of earlier downloads. Removing a course from the dashboard does not delete
any files; cancel an active download before removing it.

For frontend development, run `npm run dev` in `frontend/` (Vite proxies `/api` to
`127.0.0.1:8000`).

## API

- `GET /api/health`
- `GET /api/jobs` — list Download Jobs
- `POST /api/jobs/extract` — body `{ "course_url": "...", "force": false }`; list videos without starting a download
- `POST /api/jobs` — legacy immediate create/resume endpoint with the same body
- `GET /api/jobs/{id}` — job detail with videos and logs
- `POST /api/jobs/{id}/start` — body `{ "video_ids": [3, 1] }`; queue only those video IDs in that order
- `GET /api/jobs/{id}/links` — export all links; use `?video_id=3` for one video
- `DELETE /api/jobs/{id}` — remove an inactive course entry, preserving local files
- `GET /api/jobs/{id}/events` — SSE stream (`snapshot`, `job`, `video`, `log`, `alert`, `deleted`)
- `POST /api/jobs/{id}/resume`
- `POST /api/jobs/{id}/cancel`

## Tests

```shell
uv run pytest
uv run ruff check .
```

## Notes

- Login is HTTP-only. The signin page currently sends a placeholder `recaptcha-token` as
  `g-recaptcha-response`; if MaktabKhoone ever enforces a real CAPTCHA or rate-limits the
  account, the app reports a clear auth error.
- Session cookies are cached in `.maktabkhoone/session.json` (mode `600`) and refreshed
  automatically when rejected.
- Only lecture/video units are downloaded; quizzes, attachments, audio, and subtitles are
  skipped and logged.
- If a course returns `403`, the downloader attempts enrollment automatically and retries
  once. Frontend alerts for enrollment/access failures are Persian while job logs stay
  English. The dashboard's help icon shows a Remotion motion explaining how to copy the
  correct course link.
