# 0002 — Services + FastAPI API + Vue 3 SPA + Postgres, sequential queue

- Status: Accepted
- Date: 2026-12-30

## Context

The downloader needs a local dashboard where the user can paste a Course URL, see the
extracted Videos grouped by Chapter, and follow downloads live. The user already runs
hamrah-academy's downloader, which uses a services layer behind a FastAPI API, a Vue 3
RTL SPA, Postgres, and SSE progress streaming, and wants the same performance and UI shape.
Videos must download one after another, and only one Download Job should run at a time.

## Decision

- Structure the backend as UI-agnostic services (auth, client, courses, layout, hls,
  downloader, jobs, events, serialization, models, errors) behind FastAPI routes under
  `/api`, with async SQLAlchemy + asyncpg against Postgres provisioned by `compose.yaml`.
- Serve the built Vue 3 + Vite + Tailwind RTL SPA from the FastAPI app on `127.0.0.1`,
  with no dashboard authentication (single local user).
- One in-process worker consumes a FIFO queue of Download Job ids; one Download Job runs at
  a time and its Videos are downloaded sequentially (no parallelism setting).
- Persist Download Job, Video, and LogLine rows; create schema at startup; mark leftover
  active jobs interrupted and reset in-flight Videos to pending on startup.
- Output layout is `<out>/<course title> (<course id>)/<NN - chapter>/<NN - lesson>.mp4`,
  preserving Persian titles while sanitizing filesystem-unsafe characters.
- Live updates use SSE (`snapshot` then `job`, `video`, `log`, and critical `alert` events)
  backed by an in-process bounded event bus.

## Consequences

- The code mirrors hamrah-academy's proven layout, making maintenance and UI familiar.
- Job state survives restarts and supports skip-existing, resume, cancel, and force
  redownload.
- The in-process queue and event bus assume a single app process; multi-worker deployment
  is out of scope for a local tool.
