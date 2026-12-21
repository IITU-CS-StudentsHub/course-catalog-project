# Course Catalog — Final Project

[![CI](https://github.com/IITU-CS-StudentsHub/course-catalog-project/actions/workflows/ci.yml/badge.svg)](https://github.com/IITU-CS-StudentsHub/course-catalog-project/actions/workflows/ci.yml)

A university course catalog: guests browse courses, students register, enroll and track progress through video lessons, and administrators manage courses and upload lesson videos. Next.js 16 (App Router) fronts a FastAPI REST and GraphQL API with WebSocket updates and a PostgreSQL 18 database, all in Docker Compose.

> **Live deployment (DEP-05):** https://course-catalog.nvtc.dev — deployed on a VPS behind Nginx Proxy Manager with `ENV=production` (`SEC-11`). See the [deployment guide](docs/DEPLOYMENT.md) and [demo script](docs/DEMO.md).

## Quick start

Requirements are Docker with Compose and free local ports 3000, 8000, and 5432.

```bash
git clone https://github.com/IITU-CS-StudentsHub/course-catalog-project.git && cd course-catalog-project
cp .env.example .env
docker compose up --build
```

On the first start the API applies the migrations and loads the demo data with sample videos. `docker compose down` keeps the data; `docker compose down -v` resets the database and the video volume.

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API documentation (development only) | http://localhost:8000/docs |
| GraphiQL (development only) | http://localhost:8000/graphql |

## Local development without Docker

Requirements: Python 3.13, Node.js 22, PostgreSQL 16+ with `pgvector`, and FFmpeg (`ffmpeg` and `ffprobe` on the path).

```bash
# 1. Database: an empty database and a user that owns it
createdb course_catalog

# 2. API (terminal 1)
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cat > .env <<'EOF'
DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5432/course_catalog
SECRET_KEY=dev-only-change-me-0123456789abcdef0123456789
FRONTEND_ORIGIN=http://localhost:3000
VIDEO_DIR=./data/videos
EOF
alembic upgrade head
python seed_data.py            # idempotent: safe to run again
python reindex.py              # compute missing or outdated course vectors
uvicorn main:app --reload --port 8000

# 3. Frontend (terminal 2)
cd web
npm ci
cat > .env.local <<'EOF'
API_URL=http://localhost:8000
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
EOF
npm run dev
```

## Demo accounts (local development only)

Created by `api/seed_data.py` when `ENV=development`. They do not exist in production (`SEC-11`).

| Role | E-mail | Password |
|---|---|---|
| Administrator | admin@example.com | admin-demo-password |
| Student (enrolled, partial progress) | aigerim@example.com | aigerim-demo-pass |
| Student (enrolled) | daniyar@example.com | daniyar-demo-pass |
| Student (no enrollments) | asel@example.com | asel-demo-password |

## Verification

```bash
pip install httpx websockets
python check_all.py          # API_URL / WEB_URL default to localhost:8000 / localhost:3000
docker compose exec -T api alembic check
```

`check_all.py` reads `MAX_VIDEO_MB` (50 by default) for the 413 check: use the same value as the API (CI uses 2).

The last line is `N of N as expected`, and the exit code is `0` only when every check passed. The script covers the permissions matrix, video upload and Range delivery, lesson progress, WebSocket events, and the GraphQL query budget. It creates its own `check-<random>@example.test` users and temporary courses and removes the courses afterwards.

Code quality: `ruff check api` and `cd web && npm run lint && npm run build`.

## AI assistant

Sign in and open **Course assistant** for recommendations, semantic search and catalog questions. A lesson with an indexed transcript also accepts questions with clickable timecodes. The default `AI_MODE=mock` uses deterministic local embeddings and answers. Compose builds missing demo course vectors at startup in mock mode, which is also the mode used by `check_all.py` and CI.

When you are ready to use OpenAI, set `AI_MODE=live` and `OPENAI_API_KEY` in the server's environment. For local Compose, set them in the ignored root `.env` and run `docker compose up -d api` to recreate the API container. The default model, [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), runs with reasoning effort set to `none` for this request. Select another compatible model with `OPENAI_MODEL`. Missing or unusable live credentials return `503 ai-unavailable` from the recommendations endpoint while the catalog remains available.

Run `docker compose exec -T api python reindex.py` after switching embedding models. Re-save existing lesson transcripts in the lesson editor to index them in the selected mode. Search, catalog questions and lesson questions use vectors from the selected embedding model.

## Public deployment

- **Live application (HTTPS):** https://course-catalog.nvtc.dev

Running with `ENV=production` (`SEC-11`): `/docs`, `/redoc`, `/openapi.json` and GraphQL introspection are disabled, demo accounts from this README do not exist, and persistent volumes retain the database and uploaded videos across restarts. See the [VPS deployment guide](docs/DEPLOYMENT.md) for setup, backup and catalog seeding (`seed_prod.py`).

## Documentation

- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md): the stage plan, permissions matrix and decisions
- [`docs/PROPOSAL.md`](docs/PROPOSAL.md): the extra features, data model, risks and weekly plan
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): architecture, permissions and ADRs
- [`docs/DEMO.md`](docs/DEMO.md): seven-minute defense demo and fallback screenshots
- [`docs/TEAM.md`](docs/TEAM.md): roles and requirement ownership
- [`docs/AI_USE.md`](docs/AI_USE.md): how AI assistants were used
