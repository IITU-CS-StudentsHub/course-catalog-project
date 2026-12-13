# Project proposal: CourseCatalog (DOC-02)

Team of four: **Frontend**, **Backend**, **Data & Security**, **DevOps & AI** (names in `docs/TEAM.md`).
The core follows the specification; this document records the extra features we chose (FX-01) and how they fit.

## 1. Extra features

The team norm is 3 points (FX-01). We take nine features (12 points) because they share one data model and reuse the core: embeddings, the video pipeline and the WebSocket. Each one still has to meet its full criteria and gets a negative check in `check_all.py` (FX-02). If time runs short, the advanced ones are cut first, starting with the lesson assistant; the norm is reached by any three basic features.

| Feature | Pts | Why it fits | Main tables |
|---|:-:|---|---|
| Favorites | 1 | The simplest owner-only resource: a clean demonstration of the 404 policy | `favorites` |
| Reviews and rating | 1 | Adds a public aggregate to the catalog without N+1 | `reviews` |
| Tags and filter | 1 | Many-to-many with `selectinload`, still ≤ 3 queries per list | `tags`, `course_tags` |
| Resume where you left off | 1 | Uses `lesson_progress.position_seconds`, which is already created | `lesson_progress` |
| Analytics dashboard | 1 | Pure SQL aggregates over enrollments and progress | (indexes only) |
| Similar courses | 1 | Reuses course embeddings (AI-05) with no model call | `course_embeddings` |
| Completion certificate | 2 | A public verifiable page and a server-made PDF (reportlab) | `certificates` |
| Video processing | 2 | `ffprobe`/`ffmpeg` in the background, status shown live over WebSocket | `lessons.video_status`, `poster_key`, `video_codec` |
| AI lesson assistant | 2 | RAG over a timed transcript; answers jump the player to a timecode | `lesson_transcript_chunks` |

## 2. Architecture

```mermaid
flowchart LR
    B["Browser"] -- "public reads · CORS" --> A
    B -- "pages, Server Actions, /api/* (httpOnly cookie)" --> W["web: Next.js 16"]
    B -- "WebSocket /ws?ticket=…" --> A
    W -- "Bearer JWT" --> A["api: FastAPI · REST · GraphQL · WS"]
    A --> P[("PostgreSQL 18 + pgvector")]
    A --> V[("volume: videos")]
    A -. "AI_MODE=live" .-> O["OpenAI API"]
```

## 3. Data model (core + features)

```mermaid
erDiagram
    students ||--o| users : "SET NULL"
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

## 4. Feature pages and routes (added to Table 5.1 in `docs/ARCHITECTURE.md`)

| Feature | Pages | Routes | Access |
|---|---|---|---|
| Favorites | `/favorites`, toggle on cards | `GET /favorites`, `POST/DELETE /favorites/{courseId}` | student (own) |
| Reviews | course page, `/admin/reviews` | `GET /courses/{id}/reviews`; `POST`, `PUT …/reviews/me`; `PATCH /reviews/{id}` | all / enrolled / admin |
| Tags | catalog chips, admin form | `GET /tags`, `GET /courses?tag=`; `POST/DELETE /tags`, `PUT /courses/{id}/tags` | all / admin |
| Resume | player, My Learning | `PUT/GET /lessons/{id}/position` | enrolled |
| Analytics | `/admin/analytics` | `GET /admin/analytics` | admin |
| Similar | course page | `GET /courses/{id}/similar` | all |
| Certificate | `/certificates/[code]` | `POST /courses/{id}/certificate`, `GET /certificates/{code}[/pdf]`, `POST …/revoke` | enrolled / all / admin |
| Video processing | admin lessons, player poster | `GET /lessons/{id}/poster` + WS `lesson.video_status` | all (ready) / admin |
| Lesson assistant | player panel | `PUT /lessons/{id}/transcript`, `POST /lessons/{id}/ask` | admin / lesson access |

## 5. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Video processing marks the `ftyp` + zeros test file `failed` (conflict with QA-04) | Core checks use the real `api/seed/sample.mp4`; the fake file is the processing feature's negative test (plan R1) |
| `GET /courses` grows past 3 SQL queries with ratings and tags | Aggregates as correlated subqueries, tags via `selectinload`, checked by `X-SQL-Queries` |
| Next.js buffers or truncates large uploads | The upload Route Handler is excluded from `proxy.ts` and streams the body (done in stage 2) |
| OpenAI key leaks or quota runs out | Mock mode by default, the key only in `.env` and platform settings, 10 requests/min per user |
| Too much scope for one semester | Features are independent; the basic ones come first, advanced ones can be cut |
| Two API instances in production | Out of scope; documented in ADR-2/4/6 with the fix |

## 6. Plan by week (owner roles)

| Week | Frontend | Backend | Data & Security | DevOps & AI |
|---|---|---|---|---|
| 10 | Auth pages, CSP, catalog | Problem Details, routes per 5.1 | Registration, rate limit, 404 policy | `check_all.py`, README |
| 11 | Admin courses and lessons, upload UI | Lesson CRUD, video upload | Lesson tables, seed with video | Docker, CI, this proposal |
| 12 | Player, lesson list, live counters | Range delivery, progress, WebSocket | Feature migrations, N+1 loaders | Checkpoint demo, WS checks |
| 13 | Favorites, tags, reviews UI, `/assistant` | Recommendations, wave-1 routes | Reviews/tags constraints, analytics SQL | AI mock/live, limits |
| 14 | Certificates, similar, assistant UI | Video processing, certificates PDF | Embeddings, transcript chunks | Search, RAG, audits, docs |
| 15 | Demo rehearsal | Bug fixes | Security review | Public deployment |
