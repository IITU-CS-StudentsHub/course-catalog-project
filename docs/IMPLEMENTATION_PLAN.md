# Course Catalog: Final Project — Master Implementation Plan (v2)

> Source of truth, in priority order: `docs/TECHNICAL_SPECIFICATION_FINAL_PROJECT.docx` (the spec) → the locked decisions below → this plan.
> Requirement IDs (`FR-xx`, `SEC-xx`, …) refer to the spec. Anything the spec leaves to the team is decided in **§2 Resolved ambiguities** and must be mirrored as an ADR in `docs/ARCHITECTURE.md`.

> [!IMPORTANT]
> **Locked decisions**
> - **Starting base:** copy `09-lab/course-catalog` → `web/` and `09-lab/course-catalog-api` → `api/`, excluding `.venv`, `.env`, `node_modules`, `.next`, `__pycache__` and lab-only scratch scripts (`try_*.py`, `seed_users.py` is folded into `seed_data.py`).
> - **Package managers (`DEP-03`, `QA-05`):** `web/` moves from `pnpm` to `npm` (delete `pnpm-lock.yaml` and the `packageManager` field, commit `package-lock.json`; CI and Dockerfile use `npm ci`, `npm run lint`, `npm run build`). `api/requirements.txt` pins exact `==` versions.
> - **Language:** English for all UI text and all documentation (`README.md`, `docs/*.md`).
> - **Team:** 4 people — `Frontend`, `Backend`, `Data & Security`, `DevOps & AI`; role placeholders in `docs/TEAM.md` until names/GitHub handles are known.
> - **Embeddings (`AI-05`):** `pgvector` — Docker image `pgvector/pgvector:pg18`, Python package `pgvector`.
> - **Foreign-object policy:** for every `owner, admin` row a foreign object is indistinguishable from a missing one — **REST `404`**, **GraphQL `GraphQLError`** (never empty/silent data). **Role/right refusals are `403`** (student on an admin route, non-enrolled user on a non-preview lesson, admin on `PUT /lessons/{id}/progress`, admin on student-only features). Recorded as ADR-1.
> - **Extra features:** all **9** (12 pts; the team norm is 3, extra points add nothing to the score but each feature must fully meet its criteria — `FX-01`, `FX-02`).
> - **Certificate PDF:** `reportlab` (no WeasyPrint — avoids native deps in the image).
> - **Deployment (`DEP-05`):** local 3-command Compose, GitHub Actions CI, `docker-compose.prod.yml` + `docs/DEPLOYMENT.md` (VPS primary; Render/Railway notes) executed in Week 15.

---

## 1. Target Architecture & Repository Layout

### 1.1 System architecture

```mermaid
flowchart LR
    Browser["Browser<br/>(Client Components, video player, WS client)"]
    Next["web: Next.js 16<br/>App Router · RSC · Server Actions · Route Handlers · proxy.ts"]
    API["api: FastAPI (1 uvicorn process)<br/>REST · Strawberry GraphQL · WebSocket · services.py · video worker"]
    PG[("db: PostgreSQL 18 + pgvector")]
    Vol[("volume: videos → /data/videos")]
    AI["OpenAI API (AI_MODE=live)<br/>or deterministic mock (default)"]

    Browser -- "public reads only (GET /courses, /tags, /similar …) · CORS" --> API
    Browser -- "pages, Server Actions, /api/* Route Handlers (cookie)" --> Next
    Browser -- "WebSocket /ws?ticket=… (only authenticated direct link)" --> API
    Next -- "http://api:8000 + Authorization: Bearer <JWT from httpOnly cookie>" --> API
    API -- "SQLAlchemy 2 · psycopg 3 · pgvector" --> PG
    API -- "chunked write · Range read · ffprobe/ffmpeg (arg list, timeout)" --> Vol
    API -- "timeout ≤ 20 s · 1 retry" --> AI
```

Interaction rules (spec §4, mandatory): the JWT never reaches browser JS or `localStorage`; video and poster bytes reach the browser only via same-origin Route Handlers; secrets live only on the server (never `NEXT_PUBLIC_*`, never in images).

### 1.2 Repository layout

```text
course-catalog-project/
├── web/                                   # Next.js 16, React 19, TS strict, Tailwind, shadcn/ui
│   ├── Dockerfile · .dockerignore          # multi-stage, output: "standalone", USER node
│   ├── package.json · package-lock.json    # npm ci; "lint": "eslint ." (Next 16 has no `next lint`)
│   ├── next.config.ts                      # output: "standalone"
│   ├── proxy.ts                            # CSP nonce + headers + early redirects; matcher EXCLUDES /api/lessons/:id/video
│   ├── app/
│   │   ├── layout.tsx · page.tsx · loading.tsx · error.tsx · not-found.tsx · about/
│   │   ├── login/ · register/ · account/
│   │   ├── courses/page.tsx · courses/[id]/page.tsx · courses/[id]/lessons/[lessonId]/page.tsx
│   │   ├── my-courses/ · favorites/ · assistant/
│   │   ├── certificates/[code]/page.tsx    # public
│   │   ├── admin/courses/ · admin/courses/[id]/lessons/ · admin/analytics/ · admin/reviews/ · admin/certificates/
│   │   └── api/                            # Route Handlers (cookie → Bearer, Origin check on mutations)
│   │       ├── lessons/[id]/video/route.ts      # GET (Range passthrough) · PUT (streamed upload)
│   │       ├── lessons/[id]/poster/route.ts     # GET (FX video processing)
│   │       ├── certificates/[code]/pdf/route.ts # GET (FX certificate)
│   │       └── ws/ticket/route.ts               # POST → API POST /ws/ticket
│   ├── components/ · lib/ (dal.ts: verifySession/requireRole · api.ts · graphql.ts · problem.ts · types.ts)
├── api/                                   # Python 3.13, FastAPI, Pydantic v2, Strawberry, SQLAlchemy 2, Alembic
│   ├── Dockerfile · .dockerignore          # multi-stage, apt ffmpeg, USER app, /data/videos owned by app
│   ├── requirements.txt                    # exact == pins
│   ├── entrypoint.sh                       # alembic upgrade head → python seed_data.py → exec uvicorn (1 worker)
│   ├── alembic.ini · alembic/versions/
│   ├── main.py · config.py · db.py · models.py · schemas.py · problem.py
│   ├── security.py (Argon2id, DUMMY_HASH, JWT, audit log) · rate_limit.py · auth.py
│   ├── services.py                         # ALL business rules (core + FX), HTTP-agnostic
│   ├── routers/ (courses, lessons, video, progress, enrollments, students, ai, favorites, reviews, tags,
│   │             analytics, certificates, transcripts, ws)
│   ├── graphql_api.py                      # schema, DataLoaders, permissions, depth/alias/limit, MaskErrors
│   ├── ws.py                               # ticket store, ConnectionManager, post-commit broadcast
│   ├── video_storage.py                    # SEC-14 streaming write, magic bytes, atomic rename, cleanup, Range read
│   ├── video_worker.py                     # ffprobe + ffmpeg poster, startup recovery of stuck "processing"
│   ├── ai_service.py · embeddings.py       # mock/live clients, recommend, search, RAG, lesson assistant
│   ├── pdf_service.py                      # reportlab certificate
│   ├── prompts/ advisor.md · rag.md · lesson_assistant.md
│   ├── seed/ sample.mp4 (~25 KiB) · sample.webm (~25 KiB) · transcripts/*.vtt
│   ├── seed_data.py · reindex.py
├── docs/ IMPLEMENTATION_PLAN.md · PROPOSAL.md · ARCHITECTURE.md · DEMO.md · DEPLOYMENT.md · AI_USE.md · TEAM.md
├── .github/workflows/ci.yml · .github/pull_request_template.md
├── docker-compose.yml · docker-compose.prod.yml · .env.example · .gitignore
├── check_all.py                            # httpx + websockets only
└── README.md
```

Sample media are generated once on a dev machine and committed (both well under the 500 KiB cap):
```bash
ffmpeg -f lavfi -i testsrc=duration=5:size=320x240:rate=15 -pix_fmt yuv420p api/seed/sample.mp4
ffmpeg -f lavfi -i testsrc=duration=5:size=320x240:rate=15 -c:v libvpx-vp9 -b:v 50k api/seed/sample.webm
```

---

## 2. Resolved Ambiguities & Spec Conflicts

Each row becomes an ADR or a "modified rule" note in `docs/ARCHITECTURE.md`.

| # | Topic | Conflict / gap | Decision |
|---|---|---|---|
| R1 | Video processing vs `VID-03` / `QA-04` | `QA-04` builds a fake MP4 (`ftyp` + zeros); the Video-processing FX marks such files `failed` and deletes them | Upload returns `200` after SEC-14 checks with `videoStatus: "processing"`. `check_all.py` uses the **real** `api/seed/sample.mp4` / `sample.webm` for upload, Range and progress checks and polls (≤ 15 s) for `ready`. `ftyp` + zeros is used **only** as the FX negative test (→ `failed`, then `GET /lessons/{id}/video` = `404`). |
| R2 | Lesson visibility | Spec: "a lesson without video is a draft". FX adds `processing`/`failed` | **Modified rule:** non-admins see a lesson only when `video_status = 'ready'`; everything else is `404 lesson-not-found` and excluded from lists, counts, duration and progress. `hasVideo` (admin view) = `video_status = 'ready'`. |
| R3 | Duration source | `VID-02` lets admin set `durationSeconds`; FX says "duration is taken from the file" | `durationSeconds` is accepted on create/update while the lesson is not `ready` (provisional, `1..21600`). On `ready` the worker overwrites it from `ffprobe` (rounded up, clamped). `PUT /lessons/{id}` with `durationSeconds` on a `ready` lesson → `422` (`field: durationSeconds`, "Duration is taken from the video file"). Admin form shows it read-only once ready. |
| R4 | Replace during processing | A second upload can race the worker of the first | Worker re-reads the lesson and applies its result **only if `video_key` still matches** the key it processed; otherwise it deletes its own artefacts and exits. |
| R5 | API restart mid-processing | Background task lost | On startup, lessons stuck in `processing` are re-queued (file present) or set `failed` (file missing). |
| R6 | GraphQL `enroll` with foreign `studentId` | Foreign → `GraphQLError` (policy) but a missing student would be a `userErrors` 404 → enumeration oracle | In `enroll`, **missing and foreign `studentId` both raise the same `GraphQLError`** (`extensions.code = "NOT_FOUND"`, message "Student not found"). Missing **course** stays a `userErrors` `course-not-found` (business rule, not an ownership check). Same for `student(id)`. |
| R7 | Admin on student-only features | Admin users have no `student_id` | `403` on favorites, reviews create/edit, position, progress PUT, certificate claim, recommendations exclusion simply empty. GraphQL `me` returns `student: null` for admin. |
| R8 | Certificates vs course delete & test cleanup | `RESTRICT` would block deletion of a course whose enrollments were cancelled and pollute repeated `check_all.py` runs | `certificates.course_id` is `ON DELETE SET NULL`, and the certificate stores **snapshots** `student_name`, `course_title`. A certificate survives course deletion; public page shows the snapshot. Revoked → public `404 certificate-not-found` (same as missing). |
| R9 | Certificate issuance | "issued at 100 %" | Auto-issued inside the same transaction that makes `percent` reach 100 (`PUT /lessons/{id}/progress`). `POST /courses/{id}/certificate` is an idempotent claim (`201` new / `200` existing / `409 course-not-completed`). Un-marking a lesson later does **not** revoke; revoked certificates are never re-issued (UNIQUE pair) — documented limitation. |
| R10 | `lesson.video_status` broadcast | Broadcasting draft lesson ids to every client leaks admin-only info | Sent **only to admin connections** (`ConnectionManager` stores role per socket). Payload `{type, lessonId, courseId, status}` — no PII, no keys. |
| R11 | Poster access | Lesson list (with posters) is public | `GET /lessons/{id}/poster` is **public for `ready` lessons only**, else `404`. Browser uses `/api/lessons/[id]/poster` so `img-src 'self'` holds. |
| R12 | Public reads from the browser | Spec Appendix A has no browser API URL | Add `NEXT_PUBLIC_API_URL` (non-secret, build-time) next to `NEXT_PUBLIC_WS_URL`. CSP `connect-src` lists both origins. |
| R13 | `.env.example` and `SECRET_KEY` | "no default" but 3-command start must work | `config.py` has no default (fail-fast). `.env.example` contains a clearly-fake local value (`dev-only-change-me-…` ≥ 32 chars). With `ENV=production` the app refuses to start if `SECRET_KEY` equals that example value. |
| R14 | Rate-limit / ticket stores | Single process by spec | In-memory (dict + lock, monotonic clock). ADR-2 and ADR-3 explain the 2-instance failure and the Postgres/Redis alternative. |
| R15 | `GET /courses` with a token | An auth lookup would add a query to the `≤ 3` budget | `GET /courses` is public and never resolves the user; the budget is measured without a token. Per-user state (favorites) comes from `GET /favorites` separately. |
| R16 | Lesson-assistant threshold | Transcript chunks score differently from course docs | Reuse `SEARCH_MIN_SCORE` by default; if calibration shows a different value is needed, add `LESSON_ASK_MIN_SCORE` to `.env.example` and ADR-5. |
| R17 | Next.js 16 lint | `next lint` was removed in Next 16 | `"lint": "eslint ."` with `eslint-config-next` flat config. |
| R18 | Extra env vars | Needed beyond Appendix A | `NEXT_PUBLIC_API_URL`, `VIDEO_PROCESS_TIMEOUT_SECONDS` (60), `TRANSCRIPT_MAX_KB` (200). All listed in `.env.example` (DEP-04). |

---

## 3. Database Schema (Core + 9 Extra Features)

All tables use `db.py` `NAMING_CONVENTION`; every FK has an explicit `ON DELETE` and an index; filter/sort fields are indexed (`API-06`). First migration runs `CREATE EXTENSION IF NOT EXISTS vector`.

```mermaid
erDiagram
    students ||--o| users : "user.student_id SET NULL"
    courses ||--o{ enrollments : "RESTRICT"
    students ||--o{ enrollments : "CASCADE"
    courses ||--o{ lessons : "CASCADE"
    lessons ||--o{ lesson_progress : "CASCADE"
    students ||--o{ lesson_progress : "CASCADE"
    courses ||--o| course_embeddings : "CASCADE"
    students ||--o{ favorites : "CASCADE"
    courses ||--o{ favorites : "CASCADE"
    students ||--o{ reviews : "CASCADE"
    courses ||--o{ reviews : "CASCADE"
    tags ||--o{ course_tags : "CASCADE"
    courses ||--o{ course_tags : "CASCADE"
    students ||--o{ certificates : "CASCADE"
    courses |o--o{ certificates : "SET NULL (snapshot kept)"
    lessons ||--o{ lesson_transcript_chunks : "CASCADE"
```

| Table | Columns & DB constraints | Req |
|---|---|---|
| `courses` | `id` slug PK (`CHECK` regex `^[a-z0-9]+(-[a-z0-9]+)*$`, `char_length ≤ 64`), `title` 3–120, `description` ≤ 2000, `credits > 0`, `is_elective`, `likes ≥ 0` default 0, `level IN ('beginner','intermediate','advanced')`, `created_at`; idx on `level`, `is_elective`, `likes`, `title` | FR-01, FR-07 |
| `students` | `id` identity, `name` (`char_length ≥ 2`), `email` UNIQUE + `CHECK (email = lower(email))` | FR-03 |
| `users` | `id`, `email` UNIQUE lower, `password_hash`, `role IN ('student','admin')`, `student_id` UNIQUE FK `SET NULL`, `created_at` | FR-03, SEC-02 |
| `enrollments` | `id`, `course_id` FK `RESTRICT`, `student_id` FK `CASCADE`, `enrolled_at` (idx), `UNIQUE(course_id, student_id)` | FR-05/06, FX analytics |
| `lessons` | `id`, `course_id` FK `CASCADE`, `position ≥ 1`, `title` 3–120, `description` ≤ 2000, `duration_seconds` 1–21600, `is_preview` default false, `video_key`, `video_type IN ('mp4','webm')`, `video_size > 0`, `CHECK` (3 video cols all NULL or all NOT NULL); FX: `video_status IN ('draft','processing','ready','failed')` default `draft`, `CHECK (video_status <> 'ready' OR video_key IS NOT NULL)`, `poster_key`, `video_codec`, `transcript_text` (≤ `TRANSCRIPT_MAX_KB`); idx `(course_id, position, id)` | VID-01, FX |
| `lesson_progress` | `student_id` FK `CASCADE`, `lesson_id` FK `CASCADE`, `completed_at` NULL = not completed (idx), FX `position_seconds ≥ 0` default 0, `updated_at`; PK `(student_id, lesson_id)` | VID-05, FX resume |
| `course_embeddings` | `course_id` PK/FK `CASCADE`, `model`, `content_hash`, `embedding vector(EMBEDDING_DIMENSIONS)`, `updated_at` | AI-05, FX similar |
| `favorites` | `student_id` FK `CASCADE`, `course_id` FK `CASCADE` (idx), `created_at`, PK `(student_id, course_id)` | FX |
| `reviews` | `id`, `student_id` FK `CASCADE`, `course_id` FK `CASCADE` (idx), `rating` `CHECK 1..5`, `comment` ≤ 1000, `is_hidden` default false, `created_at`, `updated_at`, `UNIQUE(student_id, course_id)` | FX |
| `tags` / `course_tags` | `tags(id, slug UNIQUE + regex CHECK ≤ 40, name UNIQUE 2–40)`; `course_tags(course_id FK CASCADE, tag_id FK CASCADE (idx), PK(course_id, tag_id))` | FX |
| `certificates` | `id`, `code` UNIQUE (`token_urlsafe(16)`), `student_id` FK `CASCADE`, `course_id` FK `SET NULL` nullable (idx), `student_name`, `course_title` (snapshots), `issued_at`, `revoked_at` NULL, `UNIQUE(student_id, course_id)` | FX |
| `lesson_transcript_chunks` | `id`, `lesson_id` FK `CASCADE` (idx), `chunk_index`, `start_seconds ≥ 0`, `end_seconds ≥ start_seconds`, `content`, `model`, `content_hash`, `embedding vector(N)`, `UNIQUE(lesson_id, chunk_index)` | FX |

Notes:
- `alembic check` must be clean with pgvector: import `pgvector.sqlalchemy.Vector` in `env.py`/migrations; avoid ivfflat/HNSW indexes unless declared identically on the model (the catalog is small — exact scan is fine; mention in ADR-5).
- Ordering everywhere: `ORDER BY position, id`.

---

## 4. Permissions Matrix (single source for code, `check_all.py` and `docs/ARCHITECTURE.md`)

Legend: **all** includes guests · **signed-in** = student or admin · **owner, admin** → foreign object = `404` · role/right missing = `403` · no/invalid token on a non-`all` route = `401`. Problem `type` = `https://example.com/problems/<slug>`.

### 4.1 Core REST (spec Table 5.1)

| Route | Access | Success | Errors (besides 401) |
|---|---|---|---|
| `GET /health` | all | 200 `{"status":"ok"}` | 503 (DB down, no details) |
| `POST /auth/register` | all | 201 + token | 409 `email-taken` (case-insensitive), 422 |
| `POST /auth/login` | all | 200 | 401 `invalid-credentials` (identical for any refusal, `DUMMY_HASH`), 422, 429 `rate-limited` + `Retry-After` |
| `GET /me` | signed-in | 200 | — |
| `GET /courses` | all | 200 + `X-Total-Count` | 422 (`level`, `sort`, `page`, `page_size`, `tag` format) |
| `GET /courses/{id}` | all | 200 | 404 `course-not-found` |
| `POST /courses/{id}/like` | signed-in | 200 | 404 |
| `POST /courses` | admin | 201 | 403, 409 `course-id-taken`, 422 (incl. extra field `likes`) |
| `PUT /courses/{id}` | admin | 200 | 403, 404, 422 (`id`/`likes` not accepted) |
| `DELETE /courses/{id}` | admin | 204 | 403, 404, 409 `course-has-enrollments` |
| `GET /courses/{id}/lessons` | all (guest/student: ready lessons, public fields `id, position, title, durationSeconds, isPreview, hasPoster`; admin: all + `hasVideo, videoType, videoSize, videoStatus`) | 200 | 404 |
| `POST /courses/{id}/lessons` | admin | 201 (draft, last position if omitted) | 403, 404, 422 |
| `GET /lessons/{id}` | admin; enrolled; preview → signed-in | 200 | 403 `not-enrolled`, 404 `lesson-not-found` (non-ready for non-admins) |
| `PUT /lessons/{id}` | admin | 200 | 403, 404, 422 (R3) |
| `DELETE /lessons/{id}` | admin | 204 (file + poster + progress + chunks removed) | 403, 404 |
| `PUT /lessons/{id}/video` | admin | 200 `{videoStatus:"processing", hasVideo:false, videoType, videoSize}` | 401/403 **before reading the body**, 404, 413 `video-too-large`, 415 `unsupported-video-type` |
| `GET /lessons/{id}/video` | as `GET /lessons/{id}` | 200 / 206 | 403, 404 `lesson-not-found` / `video-not-found` (admin, no video; file lost on disk → log), 416 + `Content-Range: bytes */<size>` |
| `PUT /lessons/{id}/progress` | enrolled | 200 (idempotent upsert; may issue certificate) | 403 (admin, not enrolled), 404, 422 |
| `GET /courses/{id}/progress` | signed-in | 200 (zeros when not enrolled) | 404 |
| `POST /enrollments` | owner, admin | 201 | 404 `course-not-found` / `student-not-found` (missing **or foreign** `studentId`), 409 `already-enrolled`, 422 |
| `DELETE /enrollments/{id}` | owner, admin | 204 (progress kept) | 404 `enrollment-not-found` (missing or foreign; repeat → 404) |
| `GET /enrollments` | admin | 200 | 403 |
| `GET /students/{id}` | owner, admin | 200 | 404 `student-not-found` |
| `GET /students/{id}/enrollments` | owner, admin | 200 | 404 |
| `POST /students` | admin | 201 | 403, 409 `email-taken`, 422 |
| `GET /stats/courses` | all | 200 | — |
| `GET /search` | signed-in | 200 | 422, 429, 503 `ai-unavailable` |
| `POST /ai/recommend`, `POST /ai/ask` | signed-in | 200 | 422, 429, 502 `ai-bad-response`, 503 |
| `POST /ws/ticket` | signed-in | 200 `{ticket, expiresIn:30}` | — |
| `GET /ws?ticket=` | signed-in (ticket) | — | handshake 403 or close `4401` (missing/invalid/reused ticket, foreign `Origin`), `4429` (6th connection), `1008` (non-ping / > 1 KiB) |

### 4.2 GraphQL (spec Table 5.1, policy applied)

| Operation / field | Access | Behaviour |
|---|---|---|
| `courses`, `course`, `Course.enrolledCount` | all | `limit 1..100` |
| `Course.lessons`, `lessonsCount`, `durationSeconds` | all | ready lessons only, public fields; DataLoader |
| `Course.enrollments` | admin | others → `GraphQLError` (FORBIDDEN) |
| `me` | signed-in | admin → `student: null` |
| `students`, `enrollments` | admin | `limit 1..100` |
| `student(id)`, `Student.enrollments` | owner, admin | missing or foreign → `GraphQLError` NOT_FOUND (identical) |
| `Student.email` | owner, admin | nullable; refusal nulls the field only |
| `Enrollment.progress` | owner, admin | `{completedLessons, totalLessons, percent, nextLessonId, resumeLessonId, resumePositionSeconds}`; batched |
| `enroll` | owner, admin | shared `can_access_student`; missing/foreign student → `GraphQLError` (R6); `course-not-found`, `already-enrolled` → `userErrors` |
| `likeCourse` | signed-in | `course-not-found` → `userErrors` |
| limits | — | depth ≤ 5, aliases ≤ 10, `MaskErrors`, introspection off when `GRAPHQL_INTROSPECTION=false` / prod |

No extra-feature operations are added to GraphQL (keeps the attack surface and the table small); the only addition is the two `resume*` fields on `Enrollment.progress`, listed above.

### 4.3 Extra-feature routes (added to Table 5.1 in `docs/ARCHITECTURE.md`; covered by `QA-03`)

| Feature (pts) | Route | Access | Success | Errors |
|---|---|---|---|---|
| Similar courses (1) | `GET /courses/{id}/similar?limit=4` (1..10) | all | 200 `[{courseId,title,score}]`, self excluded, no OpenAI | 404, 422 |
| Resume (1) | `PUT /lessons/{id}/position` `{positionSeconds}` | enrolled | 200 | 403 (admin/not enrolled), 404, 422 (`< 0` or `> duration`) |
| Resume (1) | `GET /lessons/{id}/position` | enrolled | 200 `{positionSeconds, updatedAt}` (0 if none) | 403, 404 |
| Favorites (1) | `GET /favorites` | student | 200 (own only) | 403 (admin) |
| Favorites (1) | `POST /favorites/{courseId}` · `DELETE /favorites/{courseId}` | student | 201 · 204 | 403, 404 `course-not-found` / `favorite-not-found`, 409 `already-favorited` |
| Reviews (1) | `GET /courses/{id}/reviews` | all | 200 (visible only; `comment` returned as plain text) | 404 |
| Reviews (1) | `POST /courses/{id}/reviews` · `PUT /courses/{id}/reviews/me` | enrolled | 201 · 200 | 403 `not-enrolled`, 404 (`review-not-found` on PUT), 409 `already-reviewed`, 422 |
| Reviews (1) | `GET /admin/reviews` · `PATCH /reviews/{id}` `{isHidden}` | admin | 200 | 403, 404 `review-not-found`, 422 |
| Tags (1) | `GET /tags?limit=10` (popular by course count) · `GET /courses?tag=<slug>` | all | 200 | 422 (bad slug) |
| Tags (1) | `POST /tags` · `DELETE /tags/{slug}` · `PUT /courses/{id}/tags` `{tags:[slug]}` | admin | 201 · 204 · 200 | 403, 404, 409 `tag-exists`, 422 (unknown slug → field error) |
| Analytics (1) | `GET /admin/analytics?days=30` (1..365) | admin | 200 `{enrollmentsByCourse, enrollmentsByDay, popularCourses, topCompletedLessons}` | 403, 422 |
| Certificate (2) | `POST /courses/{id}/certificate` | enrolled | 201 / 200 (idempotent) | 403, 404, 409 `course-not-completed` |
| Certificate (2) | `GET /certificates/me` | student | 200 | 403 (admin) |
| Certificate (2) | `GET /certificates/{code}` · `GET /certificates/{code}/pdf` | all | 200 `{studentName, courseTitle, issuedAt}` · `application/pdf` | 404 `certificate-not-found` (missing or revoked) |
| Certificate (2) | `GET /admin/certificates` · `POST /certificates/{code}/revoke` | admin | 200 | 403, 404 |
| Video processing (2) | `GET /lessons/{id}/poster` | all (ready lessons) | 200 `image/jpeg`, `nosniff`, `Cache-Control: private` | 404 `lesson-not-found` / `poster-not-found` |
| Video processing (2) | *modified:* `PUT /lessons/{id}/video` returns `processing`; lists/visibility per R2; WS `lesson.video_status` (admins) | — | — | — |
| AI lesson assistant (2) | `PUT /lessons/{id}/transcript` (body `text/plain` or `text/vtt`, UTF-8, ≤ 200 KiB) · `DELETE /lessons/{id}/transcript` | admin | 200 `{chunks}` · 204 | 403, 404, 413 `transcript-too-large`, 422 `invalid-transcript` |
| AI lesson assistant (2) | `POST /lessons/{id}/ask` `{question 3..500}` | as `GET /lessons/{id}` | 200 `{answer, citations:[{startSeconds,endSeconds}], mode}` | 403, 404, 422, 429 (shared AI limit), 502, 503 |

### 4.4 Next.js Route Handlers

| Handler | Methods | Checks |
|---|---|---|
| `/api/lessons/[id]/video` | GET, PUT | no session → **401 JSON** (never redirect); PUT: `Origin === FRONTEND_ORIGIN` else 403; streams body (`duplex: "half"`) and response; forwards `Range`, status, `Content-Range`, `Content-Length`, `Accept-Ranges`, `Content-Type` |
| `/api/lessons/[id]/poster` | GET | public; streams JPEG |
| `/api/certificates/[code]/pdf` | GET | public; streams PDF with `Content-Disposition: attachment; filename="certificate.pdf"` |
| `/api/ws/ticket` | POST | session required (401); Origin check (403) |

All other mutations (like, enroll, cancel, CRUD, favorites, reviews, tags, transcript, revoke, AI calls) are Server Actions that call `requireRole()` in the DAL and verify Origin (Next.js built-in Server Action origin check + explained at defense).

### 4.5 Pages

| Page | Access | No access |
|---|---|---|
| `/`, `/about`, `/courses`, `/courses/[id]`, `/certificates/[code]` | all | — |
| `/login`, `/register` | guest | signed-in → `/my-courses` |
| `/courses/[id]/lessons/[lessonId]` | signed-in (video: enrolled/admin/preview) | guest → `/login?next=…`; not enrolled → "Enrollment required" + Enroll |
| `/my-courses`, `/account`, `/assistant`, `/favorites` | signed-in (`/favorites` student) | guest → `/login?next=…` |
| `/admin/courses`, `/admin/courses/[id]/lessons`, `/admin/analytics`, `/admin/reviews`, `/admin/certificates` | admin | guest → login; student → "Insufficient permissions" |

---

## 5. Cross-cutting Design Notes

### 5.1 N+1 budgets (`API-05`, `X-SQL-Queries`)
- **`GET /courses` ≤ 3:** Q1 `COUNT(*)` with the same filters (incl. `EXISTS` for `tag`) → `X-Total-Count`; Q2 page of courses with correlated scalar subqueries: `enrolled_count`, `lessons_count` + `duration_seconds` (ready lessons only), `average_rating` + `reviews_count` (visible reviews only); Q3 `selectinload(Course.tags)`. No user lookup (R15).
- **GraphQL "My courses" ≤ 6, independent of N:** Q1 user/student from token, Q2 enrollments of the student, Q3 courses by ids (DataLoader), Q4 ready lessons `(id, course_id, position, duration)` for those courses (DataLoader), Q5 `lesson_progress` rows of the student for those lessons (DataLoader) → percent, `nextLessonId`, resume target computed in Python. `check_all.py` compares 1 vs 5 enrollments.

### 5.2 Video pipeline (`VID-03/04`, `SEC-14`, FX video processing)
1. Dependency resolves bearer → `401`/`403`/`404` **before** `request.stream()` is touched.
2. Stream 1 MiB chunks into `VIDEO_DIR/.tmp-<uuid>`; count bytes; exceed `MAX_VIDEO_MB` → stop, delete, `413`; client disconnect → delete.
3. Magic bytes from the first chunk: bytes 4–7 `ftyp` → mp4; `1A 45 DF A3` at 0 → webm; else delete, `415`. `Content-Type`/`Content-Disposition` ignored.
4. `os.replace` to `<uuid>.<ext>`; DB update (`video_*`, `video_status='processing'`); commit; delete the previous file/poster; on DB failure delete the new file.
5. Background task (`asyncio.create_subprocess_exec`, arg lists, `VIDEO_PROCESS_TIMEOUT_SECONDS`): `ffprobe -v error -show_entries format=duration:stream=codec_name,codec_type -of json <path>`; `ffmpeg -ss 1 -i <path> -frames:v 1 -vf scale=640:-2 <uuid>.jpg`. Success → `ready`, duration, codec, `poster_key`; failure → delete file, clear video fields, `failed`. Re-check `video_key` (R4). Broadcast `lesson.video_status` to admins (R10).
6. Delivery: own Range parser (`bytes=a-b`, `a-`, `-n`; multi-range → 416), `206` + exact `Content-Range`/`Content-Length`, `Accept-Ranges: bytes`, `Content-Type`, `X-Content-Type-Options: nosniff`, `Cache-Control: private`. Missing file → `404 video-not-found` + log (key only, no path). No `StaticFiles` on `VIDEO_DIR`.

### 5.3 WebSocket (`RT-01..04`)
- Tickets: `secrets.token_urlsafe(32)` → `{user_id, role, exp}` in memory, consumed on first use.
- Handshake: check `Origin` first, then ticket; reject with 403 (or accept + close `4401`). Per-user count > 5 → close `4429`. Receive loop: `> 1024` bytes or anything except `{"type":"ping"}` → close `1008`.
- `services.py` collects events in the unit of work and publishes them **after commit** (`course.liked {courseId, likes}`, `enrollment.created/deleted {courseId, enrolled}`, `course.updated/deleted {courseId}`, `lesson.video_status`). Send failures drop only that socket.
- Client hook: ticket via `/api/ws/ticket`, backoff 1, 2, 4 … 30 s, REST resync after reconnect, `online` / `reconnecting…` badge, close on unmount, counters in `aria-live="polite"`.

### 5.4 AI (`AI-01..07`, FX similar / lesson assistant)
- `embeddings.py`: mock = tokenize (lowercase, `\w+`), hash each token (`blake2b`) into `EMBEDDING_DIMENSIONS` buckets with sign, L2-normalize; live = OpenAI embeddings with `dimensions=EMBEDDING_DIMENSIONS`. Same dimension both modes. Course text = `title + description + level`.
- Mock chat: deterministic template built from retrieved/candidate courses (no network). Live: `openai` SDK, `timeout=20`, `max_retries=0` + one manual retry, capped `max_output_tokens`; missing key/upstream error → `503 ai-unavailable`.
- Prompts in `api/prompts/*.md`; user text is a separate message; only public course fields / transcript fragments are sent.
- Shared limiter 10 req/min/user across `/ai/recommend`, `/ai/ask`, `/search`, `/lessons/{id}/ask`. Log `model, duration_ms, tokens` only.
- RAG and lesson assistant: retrieval first; nothing ≥ threshold → fixed phrase, `sources: []` / `citations: []`, no model call. Server drops any cited id/timecode not in the retrieved set.
- Fixed phrases: catalog — "There are no suitable courses in the catalog"; lesson — "This lesson's transcript does not cover that question".
- Transcript parsing: WebVTT cues or plain lines `[mm:ss] text` / `hh:mm:ss text`; group into ~30–60 s chunks; embeddings stored in `lesson_transcript_chunks`; re-saving replaces chunks atomically.

### 5.5 Security headers & CSP (`SEC-06`)
`proxy.ts` per request: nonce → `x-nonce` request header; `Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<n>' 'strict-dynamic'` (+ `'unsafe-eval'` only when `NODE_ENV=development`)`; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self'; connect-src 'self' <NEXT_PUBLIC_API_URL> <NEXT_PUBLIC_WS_URL>; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`; plus `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `ENV=production`. Pages that read the nonce are dynamic.

### 5.6 Seed (`FR-08`, `SEC-11`)
- Development: ≥ 12 courses (all 3 levels, some electives), 8 students, 3+ courses with 3–5 lessons each (1 preview per course), admin + 3 student accounts (2 enrolled, 1 with partial progress), tags on every course, a few reviews, 1 transcript (`seed/transcripts/*.vtt`) for the AI lesson-assistant demo, embeddings computed in mock.
- Idempotency: upsert by natural keys; video keys are **deterministic** (`uuid5(NAMESPACE, f"{course}:{position}")`), the file is copied only if absent; lessons are seeded as `ready` with duration from `ffprobe` (run synchronously in seed) and a generated poster. Second start = zero new rows and zero new files.
- Production: no demo users/data; create the admin from `ADMIN_EMAIL`/`ADMIN_PASSWORD` if missing; `/docs`, `/redoc`, `/openapi.json` and introspection disabled.

---

## 6. Stage-by-Stage Roadmap (Weeks 10–15)

Every stage ends with its **exit gate**; nothing moves on while a gate is red. Owners in brackets.

### Stage 1 (Week 10) — Foundation & Security
Requirements: `GIT-01–02`, `FR-01–04`, `API-01`, `API-02`, `API-04`, `SEC-01–10`, `SEC-12`, `QA-01–04` (initial), `DOC-01`.

1. **Repo [DevOps & AI]:** copy lab code (exclusions above), inventory what 09-lab already has, npm migration, pin requirements, `.gitignore`, `.env.example` (all Appendix A + R18 vars), PR template with requirement IDs, GitHub Project board, branch protection on `main` (1 approval).
2. **Backend hardening [Backend + Data & Security]:** `config.py` fail-fast (R13); `problem.py` for 401/403/404/405/413/415/422(`errors[{field,message}]`)/429/500/503 with masking; `POST /auth/register` (one transaction, lowercase email, 409, name ≥ 2, password 15–128, returns token); login timing parity + 5/15 min limiter + audit log; `can_access_student` and the 404 policy; close every open lab route/operation (`POST /students`, `GET /students/{id}`, `/students/{id}/enrollments`, `/courses/{id}/like`, GraphQL `student`, `enrollments`, `Course.enrollments`, `enroll`, `likeCourse`); `GET /courses` allowlists + bounds + `X-Total-Count`; strict CORS; GraphQL limits.
3. **Frontend [Frontend]:** `/register`, `/login?next=` (internal paths only: must start with `/`, not `//`, no `\`), "Session expired", DAL on every page/Server Action, `proxy.ts` CSP/headers, catalog SSR + client filters, course page like/enroll without reload, no `dangerouslySetInnerHTML`.
4. **`check_all.py` v1 [DevOps & AI]:** harness (`ok`/`FAIL` lines, `N of N as expected`, exit code), unique test users, `/openapi.json` 401 sweep with `PUBLIC`, role matrix for existing routes, `SEC-02..09`.

**Exit gate:** `ruff check api` · `npm run lint && npm run build` · `python check_all.py` green twice against local `uvicorn` + `next start` + local Postgres.

### Stage 2 (Week 11) — Docker, CI, Course CRUD & Video Upload
Requirements: `FR-06–08`, `VID-01–03`, `VID-06`, `UI-01`, `UI-02`, `UI-04`, `API-03`, `API-06`, `SEC-11`, `SEC-14`, `DEP-01–04`, `QA-05`, `DOC-02`.

1. **Data [Data & Security]:** migrations for course constraints, `lessons`, `lesson_progress` (incl. `video_status`, `poster_key`, `video_codec`, `position_seconds` now to avoid churn later), `vector` extension; `seed_data.py` per §5.6 (posters can be stubbed until Stage 5).
2. **API [Backend]:** `DELETE /enrollments/{id}`; course CRUD with FK-name mapping (`enrollments_course_id_fkey` → 404 on enroll / 409 on delete; `courses_pkey` → 409 `course-id-taken`), `extra="forbid"`; files of all lessons deleted after course delete commits; lesson CRUD + role-filtered list; `PUT /lessons/{id}/video` per §5.2 steps 1–4 (until Stage 5 the lesson goes straight to `ready` after the synchronous checks).
3. **Frontend [Frontend]:** `/admin/courses`, `/admin/courses/[id]/lessons` (table, form with min/sec, preview, upload in a second request with progress + disabled button + format/limit hint, Replace/Delete with confirm), streaming `/api/lessons/[id]/video` PUT, `loading/error/not-found`/empty states everywhere, field errors from Problem Details, `autoComplete`.
4. **Infra [DevOps & AI]:** Dockerfiles (pinned bases, non-root, `/data/videos` owned by the app user before `VOLUME`), `docker-compose.yml` (db `pg_isready`, api `/health`, web healthcheck + `depends_on: service_healthy`, Postgres port bound to `127.0.0.1` or unpublished, named volumes `pgdata`, `videos`), `ci.yml`, `docs/PROPOSAL.md` (≤ 2 pages, all 9 FX, ER + architecture, routes/permissions, risks, weekly owners).

**Exit gate:** `docker compose down -v && docker compose up --build --wait` healthy · `docker compose exec -T api alembic check` clean · `check_all.py` green against containers · CI green · upload survives `down`/`up`.

### Stage 3 (Week 12) — Video Delivery, Progress, WebSocket & FX Migrations (checkpoint)
Requirements: `FR-05`, `RT-01–04`, `VID-04`, `VID-05`, `VID-07`, `API-05`, `FX-01–02` (skeleton).

1. **Delivery & progress [Backend]:** `GET /lessons/{id}` + `/video` with Range (§5.2 step 6); `PUT /lessons/{id}/progress`, `GET /courses/{id}/progress`; `Enrollment.progress` DataLoaders (§5.1).
2. **Student UI [Frontend]:** lesson counts/duration in catalog; lesson list with locks, ticks, progress bar, Start/Continue; player page (`<video controls preload="metadata">`, prev/next, Completed toggle, "Enrollment required", text error state); `/my-courses` single query + Cancel with confirm + empty state.
3. **Real time [Backend + Frontend]:** §5.3 complete.
4. **FX skeleton [Data & Security]:** one migration with all remaining FX tables (`favorites`, `reviews`, `tags`, `course_tags`, `certificates`, `lesson_transcript_chunks`, `course_embeddings`, `lessons.transcript_text`); one protected route per feature returning real data (e.g. `GET /favorites`, `GET /tags`); page stubs `/favorites`, `/admin/analytics`, `/certificates/[code]` with DAL guards; FX rows added to the ARCHITECTURE permissions table and to `PUBLIC`.

**Exit gate:** Stage 2 gate + N+1 checks (`≤ 3`, `≤ 6`, 1 vs 5 equal) + RT checks + 10-minute checkpoint dry-run of the whole core.

### Stage 4 (Week 13) — AI Recommendations & FX Wave 1
Requirements: `AI-01–04`, `UI-05` (recommendations), FX Wave 1.

1. **AI core [DevOps & AI]:** §5.4 infrastructure; `POST /ai/recommend` (interests 3–500; Pydantic-validated 1–5 existing, non-enrolled, unique courses, `reason ≤ 300`; one retry then `502`); injection-string test returns a valid schema.
2. **`/assistant` recommendations tab [Frontend]:** disabled button + spinner, error/empty text, links to `/courses/[id]`.
3. **FX Wave 1 (each: migration ✓ · services · routes · UI · states · `check_all.py` positive + negative):**
   - **Favorites** — heart toggle in catalog cards and course page (client state from `GET /favorites`), `/favorites` page with empty state. Negative: admin → 403; duplicate → 409.
   - **Tags & filter** — admin tag management on `/admin/courses`, tag chips + popular tags, `?tag=` in URL. Negative: student `POST /tags` → 403; bad slug → 422.
   - **Reviews & rating** — stars + comment form for enrolled students, list on course page (text only), rating in catalog card, `/admin/reviews` hide/unhide. Negative: not enrolled → 403; second review → 409; rating 6 → 422; `<script>` comment rendered escaped.
   - **Resume** — player throttles `timeupdate` (≥ 15 s apart) + `pause` (+ `visibilitychange`), seeks to saved second on `loadedmetadata`, `/my-courses` Continue → `/courses/[id]/lessons/[lessonId]?t=<sec>`. Negative: position > duration → 422; admin → 403.
   - **Analytics** — single-statement SQL aggregates (`date_trunc('day', enrolled_at)` with `generate_series` for empty days, `GROUP BY` course, top completed lessons from `lesson_progress.completed_at`), accessible SVG bar/line chart with data table fallback. Negative: student → 403; `days=0` → 422.

**Exit gate:** Stage 3 gate + AI mock checks + Wave 1 checks; app works with `AI_MODE=live` and no key (AI routes 503, rest fine).

### Stage 5 (Week 14) — Semantic Search, RAG, FX Wave 2, Full `check_all.py`, Audits & Docs (feature freeze)
Requirements: `AI-05–07`, `UI-03`, `UI-05`, `SEC-13`, `DOC-03–05`, FX Wave 2, `QA-01–04` complete.

1. **Search & RAG [DevOps & AI]:** `course_embeddings` upkeep (non-fatal refresh after course create/update, `reindex.py`), `GET /search` (q 2–200, limit 1–10, threshold, never chat), `POST /ai/ask` (question 3–500, top 4 ≥ threshold, fixed phrase path, source stripping); calibrate `SEARCH_MIN_SCORE` with 3–5 queries (record scores in ADR-5).
2. **`/assistant` complete [Frontend]:** search on button/Enter only; Q&A with source links.
3. **FX Wave 2:**
   - **Similar courses** — `ORDER BY embedding <=> :vec` excluding self, threshold optional; block on course page with empty state. Negative: unknown course → 404; `limit=0` → 422.
   - **Video processing** — §5.2 step 5, R1–R5, R10, R11; admin lesson table shows status badges live; posters in lesson list and `<video poster>`. Negative: `ftyp` + zeros → `failed`, video GET 404, file gone.
   - **Completion certificate** — R8/R9; `pdf_service.py` (A4 landscape, name, course, date, code); `/certificates/[code]` shows only name/course/date + download; "Get certificate" on course page and `/my-courses` at 100 %; `/admin/certificates` revoke. Negative: claim before 100 % → 409; revoked code → 404.
   - **AI lesson assistant** — transcript textarea/WebVTT file in lesson form (Server Action → `PUT /lessons/{id}/transcript`), "Ask this lesson" panel on player page, timecode buttons set `video.currentTime`. Negative: non-enrolled on non-preview → 403; off-topic question → fixed phrase, `citations: []`.
4. **Quality [All]:** Lighthouse ≥ 90 on `/courses`, `/courses/[id]`, `/login`; 360/1280 px; keyboard/focus; `pip-audit`, `npm audit --omit=dev`, `gitleaks detect` on full history; OpenAPI `summary` + `response_model` + `responses={…}` for every route; `check_all.py` complete (§7).
5. **Docs [All]:** `ARCHITECTURE.md` (§8), `DEMO.md` (§9), `AI_USE.md`, `TEAM.md` (roles × requirement IDs), README final.

**Exit gate:** the full **Final Verification Gate** (§10). Then freeze: bug fixes and docs only.

### Stage 6 (Week 15) — Production & Defense
Requirements: `DEP-05`, defense (spec §7).

1. **Deploy [DevOps & AI]:** `docker-compose.prod.yml` overlay — `ENV=production`, `GRAPHQL_INTROSPECTION=false`, no published DB port, `restart: unless-stopped`, Caddy (or platform TLS) in front with request body limit ≥ `MAX_VIDEO_MB` + headroom and timeouts ≥ 60 s, WebSocket upgrade passthrough; `NEXT_PUBLIC_*` passed as build args for the public URLs; secrets only in the host/platform env. `docs/DEPLOYMENT.md`: VPS (recommended: single host, Compose, persistent volumes), Render/Railway (needs a persistent disk for `videos`, single instance, managed Postgres must support `vector`).
2. **Verify public URL:** `/docs` → 404; README demo passwords → 401; admin from env logs in; upload + seek + WS + AI (live) work; HSTS present; data survives a restart. Add URL + CI badge to README.
3. **Defense prep [All 4]:** rehearse `DEMO.md` with timer, fallback recording, 5-min architecture talk (3 ADRs, different speakers), cross-layer Q&A drill, each member able to make a small live edit.

---

## 7. `check_all.py` Inventory (target ≥ 60 core + ≥ 25 FX checks)

Rules: only `httpx` + `websockets`; `API_URL`/`WEB_URL` env (defaults `http://localhost:8000` / `http://localhost:3000`); each check prints `ok`/`FAIL`, description, fact; last line `N of N as expected`; exit 0 only when all pass. Test data use `check-<random>@example.test` users and `check-<random>` courses, separate users for the login-lockout and AI-limit checks, and cleanup (cancel enrollments → delete test courses → their files go too). Demo data are never modified (likes/RT tests use test courses). Real video from `api/seed/sample.{mp4,webm}` (path relative to the script); 413 body size = `MAX_VIDEO_MB` env + 1 MiB.

| Group | Checks (examples) | ≈ # |
|---|---|---|
| Health & headers | `/health` 200; CSP with nonce and without `'unsafe-inline'` in `script-src`, `object-src 'none'`, `frame-ancestors 'none'`, nosniff, Referrer-Policy on `/` and `/login` | 4 |
| QA-03 sweep | every non-`PUBLIC` route in `/openapi.json` → 401 without token (counted as one check per route group) | 3 |
| Auth (FR-03, SEC-02/03) | register 201; repeat 409; upper-case repeat 409; password 14 → 422, 15 → 201, 129 → 422; name 1 char → 422; no orphan student after 409/422; login ok; wrong email vs wrong password same status/body; 6th failure → 429 + `Retry-After` | 10 |
| Catalog (FR-01, API-02, SEC-04) | `level=x` 422; `sort=x` 422; `page_size=101` 422; `page=0` 422; `X-Total-Count` present + exposed in CORS; `' OR '1'='1` in level/sort/q/login email → 4xx/normal, never 500/extra rows | 6 |
| Problem Details (API-01) | `application/problem+json` + `type` on 401/403/404/405/409/422 (with `errors[]`)/429 | 3 |
| Permissions matrix (SEC-01) | student on admin routes 403; other student's `GET /students/{id}` 404; foreign enrollment DELETE 404; foreign `studentId` enroll 404; GraphQL foreign `student(id)` → error, not empty; `Course.enrollments` as student → error; `Student.email` refusal nulls field only | 7 |
| Course admin (FR-07) | create 201; dup id 409; bad slug 422; `likes` in body 422; update 200; delete with enrollments 409; enroll unknown course 404; delete 204 → GET 404 | 8 |
| Enrollments (FR-02/06) | like 200; enroll 201; repeat 409; cancel 204; repeat cancel 404 | 5 |
| Lessons (VID-01/02) | create draft 201; draft invisible to guest/404, visible to admin; guest list has no `videoSize`; delete → 404 | 4 |
| Upload (VID-03, SEC-14) | no token → 401 fast (before body); student → 403; MP4 200 → `ready`; WebM 200 → `ready`; HTML-as-MP4 415; oversize 413; `Content-Disposition: ../../x.mp4` → 200, no name/path in body; re-upload replaces | 8 |
| Delivery (VID-04) | guest 401; not enrolled 403; preview 200; enrolled 200; `bytes=0-9` 206 + 10 bytes + `Content-Range`; `bytes=-5`; beyond size 416 + `bytes */N`; nosniff + `Cache-Control: private` + `Accept-Ranges`; web route without cookie 401 | 9 |
| Progress (VID-05) | mark → percent ↑; repeat no dup; unmark ↓; not enrolled 403; admin 403; not-enrolled GET zeros | 6 |
| CSRF / CORS / GraphQL (SEC-07/08/09) | web upload route with `Origin: https://evil.example` 403; preflight from evil origin gets no ACAO; depth 6 rejected; 11 aliases rejected; `limit=101` rejected | 5 |
| XSS (SEC-05) | course with `<script>` description → `/courses/[id]` HTML contains `&lt;script&gt;` | 1 |
| N+1 (API-05) | `GET /courses` ≤ 3; My courses ≤ 6; 1 vs 5 enrollments equal | 3 |
| WebSocket (RT-01..03) | no ticket refused; reused ticket refused; foreign Origin refused; ping → pong; second client gets `course.liked` ≤ 2 s without email/name; bad message → 1008; > 1 KiB → 1008; 6th connection → 4429 | 8 |
| AI mock (AI-01..07) | recommend 200 + schema; empty interests 422; enrolled course excluded; injection string → valid schema; 11th AI call → 429; search ordered by score + limit; `q` 1 char 422; ask no-match → fixed phrase + `[]`; ask on topic → courseId in sources; after `PUT /courses` search finds new text | 10 |
| **Extra features** | ≥ 1 positive + ≥ 1 negative each (see Stage 4/5 lists) | 25+ |

---

## 8. `docs/ARCHITECTURE.md` Outline

1. Architecture diagram (§1.1) and ER diagram (§3).
2. Permissions: Tables 4.1–4.5 incl. FX routes and the **modified rules** R2, R3, R7, R10, R11.
3. Known limitations (spec §2 out of scope + R9 revocation, single-instance stores, no transcoding, likes not unique per user).
4. ADRs — *what we chose / why / what we rejected*:
   - **ADR-1** 404 vs 403 for foreign objects (anti-IDOR/enumeration; GraphQL `GraphQLError`; R6).
   - **ADR-2** Login rate-limit storage: in-memory per email; with 2 instances the limit becomes 5 × N and resets on restart; fix = Postgres table or Redis `INCR`+TTL; per-email-only limit enables targeted lockout (DoS) and misses password spraying → add per-IP limit in a real system.
   - **ADR-3** WS ticket auth: why no JWT in the URL (logs, proxies, history, Referer), single-use 30 s ticket, Origin check vs CSWSH.
   - **ADR-4** WS broadcast with 2 instances: in-process registry only reaches local sockets; Postgres `LISTEN/NOTIFY` (chosen for a future scale-out: no new infra, transactional) vs Redis Pub/Sub (rejected now: extra service).
   - **ADR-5** Embeddings in pgvector vs `real[]` in Python; dimension parity mock/live; `SEARCH_MIN_SCORE` calibration table (3–5 queries with scores, positive and negative).
   - **ADR-6** Video upload/delivery: Next.js limits (Server Action 1 MB, `proxy.ts` 10 MB truncation → excluded Route Handler streaming), Range implementation, named volume; 2 instances need shared storage (NFS/object storage) and sticky-free reads.
   - Extra ADRs: npm over pnpm; background `asyncio` subprocess vs a job queue; certificate snapshots + `SET NULL`; reportlab; dependency audit exceptions (if any).

## 9. `docs/DEMO.md` Outline (7 minutes)
0:00 guest browses catalog (filter, tag, sort) → 0:45 register → 1:15 enroll, like (second window updates live) → 2:00 watch preview & enrolled lesson, seek, Completed, resume after reload → 3:00 My courses progress + Continue → 3:30 admin: create lesson, upload video, status `processing → ready` live, poster → 4:30 assistant: recommend; semantic search with 3 queries sharing no words with titles; 1 unanswerable catalog question → 5:30 lesson assistant timecode jump → 6:00 reviews, favorites, certificate PDF + public page, analytics chart → 6:45 wrap-up. Fallback: recorded video + screenshots for each step; AI shown in mock if OpenAI fails.

---

## 10. Final Verification Gate (must pass before declaring the build done)

Requires a machine with Docker Compose v2 (local dev machine or CI runner).

```bash
ruff check api                                                   # 1
(cd web && npm ci && npm run lint && npm run build)              # 2
docker compose down -v && docker compose up --build --wait       # 3 all services healthy
docker compose exec -T api alembic check                         # 4 "No new upgrade operations detected."
MAX_VIDEO_MB=2 python3 check_all.py && MAX_VIDEO_MB=2 python3 check_all.py   # 5 twice: "N of N as expected", exit 0
docker compose down && docker compose up -d --wait               # 6 DB rows and VIDEO_DIR files preserved
docker compose exec -T api ls /data/videos | wc -l               #   same count as before step 6
docker compose exec -T api pip-audit                             # 7 zero high/critical (or ADR exception)
(cd web && npm audit --omit=dev --audit-level=high)
gitleaks detect --source . --log-opts="--all"                    #   zero secrets in history
grep -rn "NEXT_PUBLIC_" web --include=*.ts* | grep -vi -e API_URL -e WS_URL   # no secret in public vars
```
(For step 5 the API container must run with the same `MAX_VIDEO_MB` — CI sets it in `.env`.)

## 11. Rubric Mapping

| Rubric row | Pts | Gate |
|---|:-:|---|
| 1 App & UI (`FR-01,02,05–08`, `UI`) | 9 | `check_all.py`; `docker compose stop api` walk-through; Lighthouse ≥ 90 |
| 2 Video (`VID`, `SEC-14`) | 8 | upload/Range/progress checks; seeking in browser |
| 3 API (`API`) | 7 | `alembic check`; N+1 checks; Problem Details checks |
| 4 Auth & permissions (`FR-03/04`, `SEC-01–03`, 5.1) | 10 | QA-03 sweep; role matrix REST/GraphQL/WS; 6th login 429 |
| 5 Security (`SEC-04–13`) | 6 | SQLi/XSS/headers/CSRF/CORS checks; gitleaks; audits |
| 6 Launch (`DEP`) | 4 + 2 | clean clone < 10 min; persistence; HTTPS URL |
| 7 Real time (`RT`) | 4 | WS checks; two windows; `restart api` reconnect |
| 8 AI (`AI`) | 7 | mock checks; live failure → 503 |
| 9 Extra features (`FX`) | 8 | 9 features × criteria + negative checks |
| 10 Architecture (`DOC-02/03`) | 7 | PROPOSAL + ARCHITECTURE with 6 ADRs |
| 11 Code/CI/docs (`QA`, `GIT-01`, `DOC-01/04/05`) | 8 | green CI badge; README; DEMO; TEAM; AI_USE; OpenAPI docs |
| 12 Personal (`GIT-02`) | 20 | merged PRs per member every stage; cross-layer answers |

Penalties to avoid: secret in history (−5), start > 10 min (−10), member cannot explain code / has no merged PR (personal ≤ 5).

---

## Appendix A. Environment Variables (`.env.example`)

| Variable | Default in `.env.example` | Secret |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://app:app@db:5432/catalog` | yes |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `app` / `app` / `catalog` (local only) | yes |
| `SECRET_KEY` | `dev-only-change-me-0123456789abcdef0123` (rejected in prod, R13) | yes |
| `ACCESS_TOKEN_MINUTES` | `15` | no |
| `ENV` | `development` | no |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | no |
| `API_URL` | `http://api:8000` | no |
| `NEXT_PUBLIC_API_URL` *(R12)* | `http://localhost:8000` | no |
| `NEXT_PUBLIC_WS_URL` | `ws://localhost:8000/ws` | no |
| `GRAPHQL_INTROSPECTION` | `true` | no |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | empty (prod only) | password yes |
| `AI_MODE` | `mock` | no |
| `OPENAI_API_KEY` | empty | yes |
| `OPENAI_MODEL` / `OPENAI_EMBEDDING_MODEL` | `gpt-4o-mini` / `text-embedding-3-small` (verify current names before Stage 4) | no |
| `EMBEDDING_DIMENSIONS` | `256` | no |
| `SEARCH_MIN_SCORE` | calibrated in Stage 5 (start `0.25`) | no |
| `VIDEO_DIR` | `/data/videos` | no |
| `MAX_VIDEO_MB` | `50` | no |
| `VIDEO_PROCESS_TIMEOUT_SECONDS` *(R18)* | `60` | no |
| `TRANSCRIPT_MAX_KB` *(R18)* | `200` | no |

---

## Changelog

**v2 (2026-12-13)** — aligned with the locked-decisions brief and the full spec text:
- Added §2 Resolved ambiguities (R1–R18): video-status visibility, duration source, replace/restart races, GraphQL enumeration parity in `enroll`, admin on student-only features, certificate snapshots + `SET NULL` (fixes `check_all.py` cleanup), auto-issue rule, admin-only `lesson.video_status`, public poster, `NEXT_PUBLIC_API_URL`, `SECRET_KEY` example handling, Next 16 `eslint`.
- Replaced the placeholder "All 25+ routes" with the full core REST, GraphQL, Route Handler and page matrices (§4) with the 404/403 policy applied; settled FX route contracts (public reviews list + admin moderation list, revoked certificate → 404, transcript/ask endpoints).
- Schema: dropped `lesson_progress.completed` (redundant with `completed_at`), added `sample.webm`, transcript size cap, tag slug constraint, certificate snapshots, explicit indexes; pgvector + `alembic check` caveat.
- Added concrete N+1 query budgets, video pipeline steps, WS/AI/CSP/seed design notes (§5).
- Added per-stage exit gates, `check_all.py` inventory (§7), ARCHITECTURE/ADR and DEMO outlines (§8–9), the brief's final verification gate (§10), `docs/DEPLOYMENT.md`, and Appendix A.
- `pdf_service` locked to `reportlab`.

**v1** — original master plan (`~/.gemini/antigravity-cli/brain/3bd475fb-…/implementation_plan.md`).
