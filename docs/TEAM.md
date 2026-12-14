# Team

Replace the placeholders with names and GitHub handles before Stage 1 acceptance. A role is an area of responsibility, not a limit: every member must be able to explain any layer at the defense.

| Role | Member | GitHub | Responsible for |
|---|---|---|---|
| Frontend | _TBD_ | @_tbd_ | Next.js pages, forms and states, session (cookie, `proxy.ts`, DAL), security headers, player and upload UI, live counters, AI page |
| Backend | _TBD_ | @_tbd_ | REST and GraphQL, `services.py`, errors, video upload and delivery, WebSocket, API permissions |
| Data & Security | _TBD_ | @_tbd_ | Schema and migrations, registration and sign-in, attempt limiting, permissions, lesson and embedding tables |
| DevOps & AI | _TBD_ | @_tbd_ | Docker Compose, CI, `check_all.py`, deployment, OpenAI client and mock mode, search and RAG |

## Requirements closed (fill in with pull request links)

| Requirement | Owner | Pull request |
|---|---|---|
| FR-01 Catalog filters, sorting, pagination | Frontend + Backend | |
| FR-02 Course page: like, enroll, cancel | Frontend | |
| FR-03 Registration | Data & Security | |
| FR-04 Sign-in, session expired, safe `next` | Frontend | |
| API-01 Problem Details | Backend | |
| API-02 List bounds, `X-Total-Count` | Backend | |
| API-04 `services.py` shared by REST and GraphQL | Backend | |
| SEC-01 Permissions per Table 5.1 | Data & Security | |
| SEC-02 Argon2id, password 15–128 | Data & Security | |
| SEC-03 Timing parity, 5 failures / 15 min | Data & Security | |
| SEC-04 SQL injection | Backend | |
| SEC-05 XSS | Frontend | |
| SEC-06 CSP nonce and headers | Frontend | |
| SEC-07 Cookies, Origin, safe `next` | Frontend | |
| SEC-08 CORS | Backend | |
| SEC-09 GraphQL limits | Backend | |
| SEC-10 Secrets | DevOps & AI | |
| SEC-12 Error masking and audit log | Data & Security | |
| QA-01..04 `check_all.py` | DevOps & AI | |
| DOC-01 README | DevOps & AI | |
| FR-06 Cancel enrollment | Backend + Frontend | |
| FR-07 Course management (`/admin/courses`) | Frontend + Backend | |
| FR-08 Demo data with video | Data & Security | |
| VID-01 Lesson tables | Data & Security | |
| VID-02 Lesson CRUD | Backend | |
| VID-03, SEC-14 Video upload | Backend | |
| VID-06 Admin lessons page, streaming upload | Frontend | |
| UI-01, UI-02 States and forms | Frontend | |
| API-03, API-06 Migrations and constraints | Data & Security | |
| SEC-11 Production mode | Data & Security | |
| DEP-01..04 Docker Compose | DevOps & AI | |
| QA-05 CI | DevOps & AI | |
| DOC-02 Proposal | All | |
| FR-05, VID-04–05, VID-07 Playback and progress | Frontend + Backend | |
| API-05 Batched catalog and learning queries | Backend + Data & Security | |
| RT-01–04 Tickets, events, reconnect | Backend + Frontend + Data & Security | |
| AI-01–07 Recommendations, retrieval and grounded answers | DevOps & AI + Backend | |
| UI-03–05 Accessibility and assistant views | Frontend | |
| FX-01–02 Favorites, reviews, tags, resume and analytics | Frontend + Backend + Data & Security | |
| FX-01–02 Similar courses, certificates, video processing and lesson assistant | Frontend + Backend + DevOps & AI | |
| SEC-13, QA-01–05 Audits and final checks | DevOps & AI + Data & Security | |
| DOC-03–05 Architecture, demo and AI disclosure | All | |
