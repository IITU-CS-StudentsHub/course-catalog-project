# Use of AI assistants

The team records where AI assistants were used (DOC-05). Every member must be able to explain any code they submit, including code an assistant suggested (spec §7.2).

| Date | Tool | Where | What it did | How we checked it |
|---|---|---|---|---|
| 2026-12-13 | Claude (Anthropic) | `docs/IMPLEMENTATION_PLAN.md` | Drafted the stage plan, permissions matrix and resolved ambiguities from the specification | Reviewed against the specification by the team |
| 2026-12-13 | Claude (Anthropic) | Stage 1: `api/`, `web/`, `check_all.py` | Drafted the hardened API (registration, rate limit, permissions, Problem Details), the frontend auth flow and CSP, and the first version of `check_all.py` | `ruff`, `npm run lint`, `npm run build`, `check_all.py` (2 runs in a row), manual walkthrough in a browser; code review in pull requests |
| 2026-12-13 | Claude (Anthropic) | Frontend redesign | Drafted the new design system, header, catalog, course page and auth pages | Lint, build, screenshots at 390 and 1440 px, browser walkthrough |
| 2026-12-13 | Claude (Anthropic) | Stage 2: lessons, video upload, admin pages, Docker, CI, `docs/PROPOSAL.md` | Drafted the lesson model and migration, streaming upload with SEC-14 checks, admin UI, Dockerfiles, Compose and the CI stack job | `docker compose up --build --wait`, `alembic check`, `check_all.py` (143 checks, twice, also with `MAX_VIDEO_MB=2`), `down`/`up` persistence, browser walkthrough of the admin flow |
| 2026-12-14 | Codex | Stages 3–4 | Implemented protected streaming, completion progress, WebSocket updates, seeded extra-feature tables, recommendations and the first group of extras | Docker and Alembic, `check_all.py`, browser walkthroughs, and an isolated Responses API stub |
| 2026-12-14 | Codex | Stage 5 | Implemented pgvector retrieval, catalog and lesson answers, background video processing, certificate PDFs, feature tests and demo documentation | Docker and Alembic, `check_all.py`, Lighthouse and a browser walkthrough in mock mode |

Rules we follow:
- No secrets, personal data or real user data are pasted into assistants.
- Generated code goes through the same pull request review as hand-written code.
- AI features inside the product (Stage 4–5) are documented separately in `docs/ARCHITECTURE.md`.
