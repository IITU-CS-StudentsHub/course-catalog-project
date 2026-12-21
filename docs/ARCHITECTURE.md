# Architecture

> Stage 5 checkpoint. The ER diagram is in the [proposal](PROPOSAL.md). The [demo script](DEMO.md) covers the main defense scenarios.

## 1. Overview

```mermaid
flowchart LR
    Browser["Browser"]
    Next["web: Next.js 16<br/>RSC · Server Actions · proxy.ts"]
    API["api: FastAPI<br/>REST · GraphQL · WebSocket"]
    PG[("PostgreSQL + pgvector")]
    Videos[("Docker videos volume")]

    Browser -- "public reads (GET /courses) · CORS" --> API
    Browser -- "pages, Server Actions (httpOnly cookie)" --> Next
    Next -- "Authorization: Bearer <JWT>" --> API
    Browser -- "WebSocket with single-use ticket" --> API
    API --> PG
    API --> Videos
```

- The JWT lives only in an httpOnly, Secure, SameSite=Lax cookie set by a Server Action. Browser JavaScript never sees it, and it is never put in `localStorage`.
- Every page and Server Action checks the session in the data access layer (`web/lib/dal.ts` calls `GET /me`). `proxy.ts` only redirects early when there is no cookie, and it adds the CSP nonce and security headers.
- Business rules live in `api/services.py`. REST routers and GraphQL resolvers both call it, and it knows nothing about HTTP.

## 2. Permissions (Table 5.1 as implemented)

Legend: **all** includes guests · **owner, admin**: a foreign object answers like a missing one (ADR-1) · a missing role or right gets **403** · no token or an invalid token on a non-`all` route gets **401**.

Student features use the student profile linked to the signed-in account. An administrator with a linked profile can use those features for their own enrollment.

| REST route | Access | Success | Errors (besides 401) |
|---|---|---|---|
| `GET /health` | all | 200 | 503 |
| `POST /auth/register` | all | 201 | 409 `email-taken`, 422 |
| `POST /auth/login` | all | 200 | 401 (one answer for any refusal), 422, 429 `rate-limited` |
| `POST /auth/refresh` | active refresh bearer | 200 with new access token | — |
| `POST /auth/logout` | refresh bearer | 204, revokes the associated session and its access tokens | — |
| `GET /me` | signed-in | 200 | — |
| `GET /courses` (`is_elective`, `level`, `q` 2–100 chars, `sort`, `page`, `page_size`), `GET /courses/{id}` | all | 200 | 404 `course-not-found`, 422 |
| `GET /courses/{id}/like` | signed-in | 200 with the account's like status | 404 |
| `POST /courses/{id}/like` | signed-in | 200 with the course and its total, one like per account (hidden in UI for admins) | 404 |
| `DELETE /courses/{id}/like` | signed-in | 200 with the course and decremented total, idempotent | 404 |
| `POST /courses` | admin | 201 | 403, 409 `course-id-taken`, 422 |
| `PUT /courses/{id}` | admin | 200 | 403, 404, 422 |
| `DELETE /courses/{id}` | admin | 204 | 403, 404, 409 `course-has-enrollments` |
| `GET /courses/{id}/lessons` | all (guest/student: lessons with video, public fields; admin: all lessons + `hasVideo`, `videoType`, `videoSize`, `videoStatus`) | 200 | 404 |
| `POST /courses/{id}/lessons` | admin | 201 (draft, last position by default) | 403, 404, 422 |
| `GET /lessons/{id}` | admin; enrolled; preview → signed-in | 200 | 403 `not-enrolled`, 404 `lesson-not-found` (also a draft for non-admins) |
| `GET /lessons/{id}/video` | same as lesson details | 200 / 206 | 403, 404 `lesson-not-found` or `video-not-found`, 416 with total size |
| `PUT /lessons/{id}` | admin | 200 | 403, 404, 422 |
| `DELETE /lessons/{id}` | admin | 204 (file and progress removed) | 403, 404 |
| `PUT /lessons/{id}/video` | admin | 200 | 401/403 before the body is read, 404, 413 `video-too-large`, 415 `unsupported-video-type` |
| `PUT /lessons/{id}/progress` | enrolled student | 200 with course progress | 403 without an enrolled profile, 404 lesson missing or draft, 422 |
| `GET /courses/{id}/progress` | signed-in | 200; zeros outside an enrollment | 404 `course-not-found` |
| `POST /enrollments` | owner, admin | 201 | 404 `course-not-found` / `student-not-found` (missing **or someone else's** `studentId`), 409 `already-enrolled`, 422 |
| `DELETE /enrollments/{id}` | owner, admin | 204 | 404 `enrollment-not-found` (missing or someone else's), 409 `enrollment-has-certificate` (student with active certificate) |
| `GET /enrollments` | admin | 200 | 403 |
| `GET /students/{id}`, `GET /students/{id}/enrollments` | owner, admin | 200 | 404 `student-not-found` |
| `POST /students` | admin | 201 | 403, 409, 422 |
| `GET /stats/courses` | all | 200 | — |
| `POST /ws/ticket` | signed-in | 200 with a one-use ticket and TTL | — |
| `GET /ws` (WebSocket) | exact frontend Origin and valid ticket | WebSocket | 403 handshake refusal; close 4429 for the sixth connection, 1008 for an invalid message |

The extra-feature read routes use the same access rules.

| Route | Access | Success and errors |
|---|---|---|
| `GET /favorites` | student (own list) | 200; 403 without a student profile |
| `POST /favorites/{courseId}`, `DELETE /favorites/{courseId}` | student (own list) | 201 / 204; 403; 404 missing course or favorite; 409 duplicate |
| `GET /tags` | all | 200, 422 for invalid limit |
| `POST /tags`, `DELETE /tags/{slug}`, `PUT /courses/{id}/tags` | admin | 201 / 204 / 200; 403; 404 missing tag or course; 409 duplicate tag; 422 invalid data |
| `GET /courses/{id}/reviews` | all (visible reviews) | 200, 404 for a missing course |
| `POST /courses/{id}/reviews`, `GET /courses/{id}/reviews/me`, `PUT /courses/{id}/reviews/me` | enrolled student (own review) | 201 / 200; 403; 404 missing course or review; 409 duplicate; 422 invalid data |
| `GET /admin/reviews`, `PATCH /reviews/{id}` | admin | 200; 403; 404 missing review; 422 invalid moderation data |
| `GET /lessons/{id}/position` | enrolled student | 200 (zero without a save), 403, 404 |
| `PUT /lessons/{id}/position` | enrolled student | 200; 403; 404; 422 for a position outside the lesson duration |
| `GET /admin/analytics` | admin | 200, 403, 422 for invalid period |
| `GET /courses/{id}/similar` | all | 200, 404, 422 |
| `GET /certificates/{code}` | all | 200 with name, course and date; revoked or missing 404 |
| `GET /lessons/{id}/poster` | all (published lessons) | 200 JPEG; draft or missing 404 |
| `GET /lessons/{id}/transcript`, `PUT /lessons/{id}/transcript`, `DELETE /lessons/{id}/transcript` | admin | 200 / 200 / 204; 403, 404, 413, 415, 422, 503 |
| `POST /ai/recommend` | signed-in | 200 with recommendations and mode; 422 for invalid interests; 429 with Retry-After; 502 for repeated invalid output; 503 for unavailable live service |
| `GET /search`, `POST /ai/ask` | signed-in | 200 with scored matches or a sourced answer; 422, 429, 502 for invalid generated output, 503 |
| `POST /lessons/{id}/ask` | same as lesson details | 200 with answer and timecodes; 403, 404, 422, 429, 502, 503 |
| `POST /courses/{id}/certificate`, `GET /certificates/me` | enrolled student to claim; student for own list | 200 / 201; 403, 404; 409 for incomplete or revoked claim |
| `GET /certificates/{code}/pdf` | all | 200 PDF; missing or revoked 404 |
| `GET /admin/certificates`, `POST /admin/certificates/{code}/revoke` | admin | 200, 403, 404 |

| GraphQL | Access | Behaviour |
|---|---|---|
| `courses`, `course`, `Course.enrolledCount` | all | `limit` 1..100 |
| `Course.lessons`, `Course.lessonsCount`, `Course.durationSeconds` | all | one batch of published lessons |
| `Course.enrollments` | admin | otherwise a GraphQL error |
| `me` (with `student`) | signed-in | — |
| `students`, `enrollments` | admin | `limit` 1..100 |
| `student(id)`, `Student.enrollments` | owner, admin | missing or someone else's → the same `GraphQLError` (`NOT_FOUND`) |
| `Student.email` | owner, admin | nullable: a refusal nulls only this field |
| `Enrollment.progress` | owner, admin | completed, total, percentage and next or resume target; batched by student and course |
| `enroll` | owner, admin | shared `can_access_student`; a missing or foreign `studentId` → `GraphQLError` `NOT_FOUND`; `course-not-found`, `already-enrolled` → `userErrors` |
| `likeCourse`, `unlikeCourse` | signed-in | share the same account-level like as REST; `course-not-found` → `userErrors` |
| `createStudent` | admin | `email-taken` → `userErrors` |
| Limits | — | depth ≤ 5, aliases ≤ 10, `MaskErrors`, introspection off in production |

Frontend Route Handlers:

| Handler | Checks |
|---|---|
| `GET /api/lessons/[id]/video` | session cookie → server-side Bearer token; forwards Range, stream, status and media headers |
| `PUT /api/lessons/[id]/video` | no session → 401 (JSON, not a redirect); missing or foreign `Origin` → 403; streams the body to `PUT /lessons/{id}/video` with the server-side token |
| `POST /api/ws/ticket` | session cookie and own Origin required; returns the one-use ticket with no-store caching |
| `PUT /api/lessons/[id]/position` | session cookie and own Origin required; FastAPI checks enrollment and the duration |
| `GET /api/health` | public liveness for the Docker healthcheck |

**Modified rule (R2):** a lesson is visible to non-admins only when `video_status = 'ready'`. In stage 2 a successful upload makes it `ready` at once; the video processing feature (stage 5) adds `processing` and `failed` in between.

The course page and public certificate verification are available to guests. The lesson and assistant pages require a session. Favorites require a student account. The analytics and moderation pages use the admin guard.

The catalog counts matching courses, selects the current page with public ratings and lesson aggregates, and loads all tags for that page in a third query. A single SQL statement calculates the analytics totals for the selected period and includes days with no enrollments. Saving a playback position preserves the completion mark on the same row.

The advisor ranks the local catalog with deterministic term overlap and hashed vectors in mock mode. Catalog search returns retrieved records directly. Catalog questions use up to four matches, and lesson questions retrieve only passages from the authorised lesson. A below-threshold query returns the fixed answer before the chat model is called. In live mode the Python SDK sends system instructions, retrieved data, and the user's text as separate messages. The API intersects returned course and passage references with the retrieved set. The shared rate limiter allows 10 requests per minute per user. The application logs model, duration and token use with a 20-second provider deadline and one retry. [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

## 3. Known limitations

These are out of scope by the specification (§2): e-mail confirmation, password recovery and 2FA; several API instances (see ADR-2); payments, e-mail, translations and a mobile app.

The migration to account-level likes preserves existing course totals. The previous counter stored only the total, so the account restriction applies to likes recorded after the migration.

Access tokens last 15 minutes by default. Each sign-in opens a 12-hour session with a separate opaque refresh token. PostgreSQL stores the refresh token hash, and Next.js keeps both credentials in Secure, HttpOnly cookies. Refreshing replaces the access token and keeps the session's original expiry. Signing out revokes that session, including its issued access tokens. Sessions created before this change gain refresh support at the next sign-in.

## 4. Decisions

### ADR-1: 404, not 403, for someone else's objects

- **What we chose:** on every "owner, admin" row, a student who asks for another student's object gets the same answer as for an object that does not exist. In REST that is `404` with the same problem type (`student-not-found`, `enrollment-not-found`). In GraphQL it is a `GraphQLError` with `extensions.code = "NOT_FOUND"`, never empty data. A missing role or enrollment returns `403` on role-restricted routes and when a viewer without an enrolled profile tries to mark progress.
- **Why:** a `403` for "exists but not yours" against a `404` for "does not exist" lets anyone enumerate ids: profiles, enrollments, later certificates. It is the IDOR / enumeration case from lecture 9. The owner always comes from the token. An id from the request is only a pointer.
- **Consequence:** in GraphQL `enroll`, a missing `studentId` and someone else's `studentId` both raise the same `GraphQLError`. If the missing case went to `userErrors`, the difference would again reveal which ids exist (`docs/IMPLEMENTATION_PLAN.md`, R6).
- **What we rejected:** `403` for foreign objects. It is easier to debug, but it leaks existence, and the rule must be uniform across all such rows.

### ADR-2: Where the sign-in attempt counter lives

- **What we chose:** an in-memory sliding window in the API process (`api/rate_limit.py`): at most 5 failed sign-ins per 15 minutes per e-mail, then `429 rate-limited` with `Retry-After`. A successful sign-in clears the counter. Failures, refusals (401/403/429) and registrations are written to stdout as JSON lines with the time and the e-mail or user id, never with passwords or tokens.
- **Why:** the specification runs the API as a single uvicorn process. An in-memory structure is correct there, needs no extra infrastructure and is easy to explain.
- **With two API instances:** each instance keeps its own counter, so an attacker gets 5 × N attempts, and a restart resets everything. The fix is shared storage: a Postgres table (`login_failures(email, at)` with an index and a `DELETE` of old rows), or Redis `INCR` with a 15-minute TTL.
- **What a per-e-mail limit misses:** password spraying (one password tried against many e-mails), and targeted lockout: anyone can block a victim's sign-in for 15 minutes by failing 5 times. A real system adds a per-IP limit, exponential delays and CAPTCHA after repeated failures.
- **What we rejected:** a `login_attempts` table for now, because it adds a write on every failed sign-in with no benefit for one process.

### ADR-3 — WebSocket tickets

- Next.js exchanges the server-side session for a random ticket. FastAPI checks the frontend Origin before taking the ticket out of memory. Each ticket has a 30-second lifetime and the connection limit is five per user.
- A bearer token in a WebSocket URL could reach access logs and reverse proxies. An expiring single-use ticket limits the effect of a disclosed handshake URL. The application keeps JWT authentication on server-to-server requests.
- Ticket consumption is atomic within the one API event loop. Multiple instances would need a shared store with an atomic take operation and a shared connection limit.

### ADR-4 — WebSocket broadcast after commit

- The service queues events for the local WebSocket hub after a successful database commit. The hub limits send time and removes failed connections individually. The browser requests a new ticket with backoff and reloads the counts over REST on reconnect.
- With two API instances, an in-memory hub reaches only the connections on that instance. PostgreSQL `LISTEN/NOTIFY` would distribute committed events without another service. Redis Pub/Sub is an alternative when Redis already handles shared connection state or tickets.

### ADR-5 — pgvector and the search threshold

Course and transcript embeddings live in PostgreSQL. The catalog is small enough for an exact cosine search, which keeps filtering by embedding model and score in one SQL query. A separate `real[]` representation would require moving every candidate vector to the API before ranking. The index stores the model and a content hash. A course edit invalidates its old vector, and reindexing recomputes missing or stale vectors. Mock and live vectors share the configured dimension and use separate model namespaces.

The mock threshold is `0.25`, calibrated on the seeded catalog at 256 dimensions. The first four queries below use description terms absent from the intended course titles.

| Query | First course or outcome | Score |
|---|---|---:|
| wireframes prototypes typography | User Experience and Interface Design | 0.253 |
| replication consistency consensus | Distributed Systems | 0.378 |
| tables keys constraints joins | Relational Databases: PostgreSQL | 0.354 |
| pydantic validation asynchronous | Backend Foundations: FastAPI | 0.311 |
| aardvark echolocation nocturnal marsupial ocean whale sounds | No result above threshold | — |

Live scores come from a different embedding model. Re-run the same calibration once that model has indexed the catalog. [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings).

### ADR-6: Video upload, storage and delivery

- **What we chose:**
  - The browser sends the raw file (`Content-Type: video/mp4`, not `multipart/form-data`) to the same-origin Route Handler `PUT /api/lessons/[id]/video`. It checks the session cookie and `Origin`, then forwards `request.body` as a stream (`duplex: "half"`) to FastAPI with `Authorization: Bearer`.
  - FastAPI resolves the admin dependency before it touches `request.stream()`. It streams the body to `VIDEO_DIR/.upload-<uuid>` with a byte count against `MAX_VIDEO_MB`, checks the signature in the first bytes (`ftyp` at 4–7 for MP4, `1A 45 DF A3` for WebM), and renames the file atomically to `<uuid>.<ext>`.
  - Only then is the row committed. The old file is deleted after the commit; on a failed commit the new file is deleted. Files live in the named volume `videos`, owned by the non-root user of the image. `VIDEO_DIR` is never served as static files.
  - The worker starts ffprobe and FFmpeg with argument lists, a bounded deadline, and local-file input. It records duration and codec, creates a JPEG poster, and publishes the new status after committing. It updates the row only if the video key still matches. Startup requeues lessons left in `processing`.
  - Playback uses the same lesson permission check before opening the file. The API streams either the whole file or one byte range from the opened descriptor with its exact `Content-Length`. The same-origin handler preserves the status and range metadata. The standalone Next.js transport strips `Content-Length` from streamed Route Handler responses and frames the browser response with chunked encoding.
- **Why:**
  - FastAPI parses `multipart/form-data` before it checks permissions (spec 5.3), so a guest could make the server accept a whole file before getting 401.
  - Next.js copies a request body that passes through `proxy.ts` into memory and truncates it at 10 MB. Server Actions accept only 1 MB. A Route Handler excluded from the `proxy.ts` matcher avoids both limits; we checked a 60 MB stream end to end.
  - The client controls `Content-Type` and the file name, so neither can be trusted (OWASP File Upload Cheat Sheet).
- **With two API instances:** a file written by one instance is not on the other instance's disk, so a request can land on an instance without the file. A shared mount preserves the current file interface. Object storage would instead handle byte ranges through its own API.
- **What we rejected:**
  - `UploadFile` with multipart: the permission check would come too late.
  - Uploading through a Server Action: 1 MB limit, and the whole file is held in memory.
  - Calling the API from the browser with a token: the JWT would have to reach browser JavaScript, which section 4 of the spec forbids.

## 5. Security notes (Stage 1)

| Requirement | Where |
|---|---|
| SEC-02 Argon2id, password 15–128, no composition rules | `api/security.py`, `api/schemas.py` (`RegisterIn`), `api/seed_data.py` (`bootstrap_admin`) |
| SEC-03 same answer and timing for a wrong e-mail or password | `api/auth.py` (`DUMMY_HASH`) |
| SEC-04 SQL only through the ORM or parameters; `level`/`sort` are allowlists (`Literal`) | `api/routers/courses.py`; ruff rule `S608` in CI |
| SEC-05 user text rendered as text (React escaping); `dangerouslySetInnerHTML` is not used anywhere | `web/app`, `web/components` |
| SEC-06 CSP with a per-request nonce, `nosniff`, `Referrer-Policy`, HSTS in production | `web/proxy.ts` |
| SEC-07 httpOnly/Secure/SameSite=Lax cookie; `next` accepts only internal paths; Server Actions are protected by Next.js's Origin-vs-Host check | `web/lib/session.ts`, `web/lib/safe-next.ts` |
| SEC-08 exact CORS origin from `FRONTEND_ORIGIN`, no credentials, `X-Total-Count` exposed | `api/main.py` |
| SEC-09 depth ≤ 5, aliases ≤ 10, limit 1..100, `MaskErrors`, introspection off in production | `api/graphql_api.py` |
| SEC-10 no default `SECRET_KEY`, ≥ 32 characters; the example value is refused in production | `api/config.py` |
| SEC-12 500/503 without traceback, SQL or addresses; audit log of 401/403/429 | `api/problem.py`, `api/logs.py` |
| SEC-14 file upload: permission before the body, signature check, UUID name, streaming with a byte limit, atomic rename, no orphans | `api/routers/lessons.py`, `api/video_storage.py`, `web/app/api/lessons/[id]/video/route.ts` |

Dependency audit, 2026-12-13: `pip-audit -r api/requirements.txt` and `npm audit --omit=dev` both report no vulnerabilities. Next.js was upgraded from 16.3.4 (the lab version) to 16.5.1 to fix a critical advisory.

## 6. Libraries added (spec §4: record the choice)

| Library | Why |
|---|---|
| `email-validator` (directly) | Checks e-mail syntax without DNS and allows the special-use `.test` domain that `check_all.py` uses (`check-<random>@example.test`) |
| `@fontsource-variable/source-sans-3` (npm) | Self-hosted Source Sans 3 font: the build does not need `fonts.googleapis.com`, which matters for Docker builds without that network access |
| `pgvector` (Python and PostgreSQL) | Stores the course and transcript vectors and lets the database compare them. The vector size and transcript limit are set when migration 0006 runs. Changing either on an existing database requires a corresponding schema migration. |
| `openai` (Python) | Calls the Responses API and parses structured recommendations with the same Pydantic model the service validates. |
