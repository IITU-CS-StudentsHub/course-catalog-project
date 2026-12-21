# Team — IT3-2304

A role is an area of responsibility, not a limit: every member must be able to explain any layer at the defense.

| Role | Member | Group | GitHub | Responsible for |
|---|---|---|---|---|
| Frontend | Томирис Иссабекова | IT3-2304 | [@tomiris-dev](https://github.com/tomiris-dev) | Next.js pages, forms and states, session (cookie, `proxy.ts`, DAL), security headers, player and upload UI, live counters, AI page |
| Backend | Аханов Алишер | IT3-2304 | [@tixx111](https://github.com/tixx111) | REST and GraphQL, `services.py`, errors, video upload and delivery, WebSocket, API permissions |
| Data & Security | Жанел Арыстамбаева | IT3-2304 | [@janele9](https://github.com/janele9) | Schema and migrations, registration and sign-in, attempt limiting, permissions, lesson and embedding tables |
| DevOps & AI | Максим Новиков | IT3-2304 | [@maxnovitech](https://github.com/maxnovitech) | Docker Compose, CI, `check_all.py`, deployment, OpenAI client and mock mode, search and RAG |

## Requirements closed

| Requirement | Owner | Pull request |
|---|---|---|
| FR-01 Catalog filters, sorting, pagination | Frontend + Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| FR-02 Course page: like, enroll, cancel | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| FR-03 Registration | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| FR-04 Sign-in, session expired, safe `next` | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| API-01 Problem Details | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| API-02 List bounds, `X-Total-Count` | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| API-04 `services.py` shared by REST and GraphQL | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-01 Permissions per Table 5.1 | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| SEC-02 Argon2id, password 15–128 | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#9](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/9) |
| SEC-03 Timing parity, 5 failures / 15 min | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-04 SQL injection | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-05 XSS | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-06 CSP nonce and headers | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-07 Cookies, Origin, safe `next` | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| SEC-08 CORS | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-09 GraphQL limits | Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-10 Secrets | DevOps & AI | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| SEC-12 Error masking and audit log | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| QA-01..04 `check_all.py` | DevOps & AI | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| DOC-01 README | DevOps & AI | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| FR-06 Cancel enrollment | Backend + Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4) |
| FR-07 Course management (`/admin/courses`) | Frontend + Backend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| FR-08 Demo data with video | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| VID-01 Lesson tables | Data & Security | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| VID-02 Lesson CRUD | Backend | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| VID-03, SEC-14 Video upload | Backend + Data & Security | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| VID-06 Admin lessons page, streaming upload | Frontend | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| UI-01, UI-02 States and forms | Frontend | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| API-03, API-06 Migrations and constraints | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6) |
| SEC-11 Production mode | Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| DEP-01..05 Docker Compose and production deployment | DevOps & AI | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| QA-05 CI | DevOps & AI | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| DOC-02 Proposal | All | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5) |
| FR-05, VID-04–05, VID-07 Playback and progress | Frontend + Backend | [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| API-05 Batched catalog and learning queries | Backend + Data & Security | [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6) |
| RT-01–04 Tickets, events, reconnect | Backend + Frontend + Data & Security | [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| AI-01–07 Recommendations, retrieval and grounded answers | DevOps & AI + Backend | [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| UI-03–05 Accessibility and assistant views | Frontend | [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| FX-01–02 Favorites, reviews, tags, resume and analytics | Frontend + Backend + Data & Security | [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| FX-01–02 Similar courses, certificates, video processing and lesson assistant | Frontend + Backend + DevOps & AI | [#6](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/6), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7) |
| SEC-13, QA-01–05 Audits and final checks | DevOps & AI + Data & Security | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
| DOC-03–05 Architecture, demo and AI disclosure | All | [#4](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/4), [#5](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/5), [#7](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/7), [#8](https://github.com/IITU-CS-StudentsHub/course-catalog-project/pull/8) |
