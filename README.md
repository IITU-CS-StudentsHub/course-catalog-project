# Course Catalog — Final Project

<!-- Replace OWNER/REPO after the repository is created on GitHub. -->
[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)

A university course catalog: guests browse courses, students register, enroll and learn from video lessons with tracked progress, and administrators manage the catalog. The stack is Next.js 16 (App Router) in front of a FastAPI REST + GraphQL API on PostgreSQL. Live updates over WebSocket and AI recommendations and search are added in later stages.

> **Status:** Stage 1 (Foundation & Security) is complete. Docker Compose, the three-command start and the full CI arrive in Stage 2 — see [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

## Quick start (Stage 2 target)

```bash
git clone <repository URL> && cd course-catalog-project
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API documentation (development only) | http://localhost:8000/docs |
| GraphiQL (development only) | http://localhost:8000/graphql |

## Local development (Stage 1)

Requirements: Python 3.13, Node.js 22, PostgreSQL 16+ (18 in Docker).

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
EOF
alembic upgrade head
python seed_data.py            # idempotent: safe to run again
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
| Student (enrolled) | aigerim@example.com | aigerim-demo-pass |
| Student (enrolled) | daniyar@example.com | daniyar-demo-pass |
| Student (no enrollments) | asel@example.com | asel-demo-password |

## Verification

```bash
pip install httpx websockets
python check_all.py          # API_URL / WEB_URL default to localhost:8000 / localhost:3000
```

The last line is `N of N as expected`, and the exit code is `0` only when every check passed. The script can run any number of times: it creates its own `check-<random>@example.test` users and temporary courses and removes the courses afterwards.

Code quality: `ruff check api` and `cd web && npm run lint && npm run build`.

## Public deployment

Week 15 (`DEP-05`): the HTTPS address will be added here. Deployment instructions: `docs/DEPLOYMENT.md` (Stage 6).

## Documentation

- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md): the stage plan, permissions matrix and decisions
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): architecture, permissions and ADRs
- [`docs/TEAM.md`](docs/TEAM.md): roles and requirement ownership
- [`docs/AI_USE.md`](docs/AI_USE.md): how AI assistants were used
