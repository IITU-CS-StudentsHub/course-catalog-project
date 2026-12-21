"""Idempotent production catalog seed for the live defense (SEC-11 safe).

Populates courses, tags, slide-presentation video lessons with posters,
synchronized multi-chapter WebVTT transcripts, course embeddings, and historical
read-only activity (reviews & analytics data) WITHOUT creating any `users` login
accounts or demo passwords.

Run explicitly on a production deployment after migrations and `bootstrap_admin`:
    python seed_prod.py
    python seed_prod.py --regenerate-videos   # replace existing seeded clips & transcripts
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import transcripts
import video_storage
from ai_provider import AIUnavailable
from config import settings
from course_index import reindex as reindex_courses
from db import SessionLocal
from logs import setup_logging
from models import (
    Course,
    CourseTag,
    Enrollment,
    Lesson,
    LessonProgress,
    Review,
    Student,
    Tag,
    User,
)
from seed_media import Slide, build_vtt, render_slide_video
from video_processing import inspect

log = logging.getLogger("seed.prod")

PROD_NAMESPACE = uuid.UUID("a4b9c2e1-5d83-4f10-8a72-9c3e1b7f4022")

# (id, title, description, credits, is_elective, likes, level)
COURSES: list[tuple[str, str, str, int, bool, int, str]] = [
    (
        "modern-frontend",
        "Modern Frontend: React & Next.js",
        "Build fast user interfaces with React 19, Server Components and the Next.js App Router: "
        "routing, data fetching, forms, accessibility and production deployment of a real web application.",
        5, False, 34, "intermediate",
    ),
    (
        "backend-fastapi",
        "Backend Foundations: FastAPI",
        "Design asynchronous REST and GraphQL services in Python with FastAPI and Pydantic: validation, "
        "dependency injection, RFC 9457 error handling, streaming uploads and OpenAPI documentation.",
        5, False, 29, "intermediate",
    ),
    (
        "databases-postgresql",
        "Relational Databases: PostgreSQL",
        "Model data with tables, keys, constraints and indexes, write SQL queries with joins, CTEs "
        "and aggregates, and evolve schemas safely with SQLAlchemy 2 and Alembic migrations.",
        5, False, 23, "intermediate",
    ),
    (
        "api-design",
        "API Design: REST vs GraphQL",
        "Compare REST resources and GraphQL schemas in one hands-on project: pagination, Problem Details, "
        "DataLoaders against N+1 queries, depth limits and schema evolution.",
        4, True, 16, "beginner",
    ),
    (
        "web-security",
        "Web Security Essentials",
        "Protect web applications from common attacks: Argon2id passwords, JWT sessions, XSS, CSRF, "
        "SQL injection, strict CSP nonces, CORS, safe file uploads and the OWASP Top 10.",
        4, False, 31, "intermediate",
    ),
    (
        "ai-integration",
        "AI/LLM Integration",
        "Add language-model features to an application with the OpenAI Responses API: prompt files, "
        "structured output validation, pgvector embeddings, semantic search and retrieval-augmented generation.",
        5, True, 42, "beginner",
    ),
    (
        "python-basics",
        "Python Programming Basics",
        "Start programming from zero: variables, conditions, loops, functions, lists and dictionaries, "
        "reading files, testing and writing clean command-line scripts.",
        4, False, 37, "beginner",
    ),
    (
        "data-structures",
        "Data Structures and Algorithms",
        "Arrays, linked lists, stacks, queues, hash tables, trees and graphs; sorting, shortest paths "
        "and estimating running time with big-O complexity analysis.",
        5, False, 22, "intermediate",
    ),
    (
        "devops-docker",
        "DevOps with Docker and CI",
        "Package services into multi-stage non-root containers, orchestrate stacks with Docker Compose "
        "and automate linting, migrations and integration checks in GitHub Actions.",
        4, True, 25, "intermediate",
    ),
    (
        "machine-learning",
        "Introduction to Machine Learning",
        "Teach computers to learn from data: regression, classification, cross-validation, "
        "regularization, overfitting and practical experiments with scikit-learn.",
        5, True, 33, "advanced",
    ),
    (
        "ux-design",
        "User Experience and Interface Design",
        "Research user needs, sketch wireframes, build prototypes and test usability; "
        "accessibility, typography and colour in interface design.",
        3, True, 14, "beginner",
    ),
    (
        "distributed-systems",
        "Distributed Systems",
        "How many computers work as one: replication, consistency models, consensus protocols, "
        "message queues, caching and designing resilient services that survive failures.",
        5, True, 19, "advanced",
    ),
    (
        "mobile-development",
        "Mobile App Development",
        "Create cross-platform mobile applications for phones: navigation, offline storage, "
        "responsive gestures, push notifications and release pipelines.",
        4, True, 20, "intermediate",
    ),
    (
        "cloud-computing",
        "Cloud Computing Fundamentals",
        "Virtual machines, block storage, private networking, reverse proxies and serverless functions "
        "in the public cloud; cost control, scaling and infrastructure as code.",
        4, True, 15, "advanced",
    ),
    (
        "git-collaboration",
        "Git & Team Engineering Workflows",
        "Short practical course on branching strategies, pull request code reviews, CI checks "
        "and release discipline for software engineering teams.",
        2, True, 18, "beginner",
    ),
    (
        "system-design-scale",
        "System Design & Scalability",
        "Architect high-traffic web platforms: load balancing, database sharding, Redis Pub/Sub, "
        "PostgreSQL LISTEN/NOTIFY, object storage and production observability.",
        5, True, 27, "advanced",
    ),
]

COURSE_TITLES: dict[str, str] = {cid: title for cid, title, *_ in COURSES}

TAGS: dict[str, tuple[str, list[str]]] = {
    "web": ("Web development", ["modern-frontend", "backend-fastapi", "api-design", "web-security"]),
    "python": ("Python", ["backend-fastapi", "python-basics", "ai-integration", "machine-learning"]),
    "databases": ("Databases", ["databases-postgresql", "data-structures", "system-design-scale"]),
    "ai-ml": ("AI & ML", ["ai-integration", "machine-learning"]),
    "devops": ("DevOps & Cloud", ["devops-docker", "cloud-computing", "git-collaboration"]),
    "security": ("Security", ["web-security", "devops-docker"]),
    "design": ("Design & UX", ["modern-frontend", "ux-design", "mobile-development"]),
    "systems": ("Systems", ["distributed-systems", "data-structures", "system-design-scale"]),
}

# course_id -> list[(title, description, is_preview, kind)]
LESSONS: dict[str, list[tuple[str, str, bool, str]]] = {
    "modern-frontend": [
        ("Welcome and course overview", "What we build in this course and how React 19 and Next.js fit together.", True, "mp4"),
        ("React components and props", "Split a page into reusable components and pass typed data with props.", False, "mp4"),
        ("Server and Client Components", "When code runs on the server, when in the browser, and why it matters.", False, "mp4"),
        ("Routing with the App Router", "Layouts, dynamic segments, error boundaries and loading states in Next.js.", False, "mp4"),
    ],
    "backend-fastapi": [
        ("Your first FastAPI endpoint", "Structure routers, shared services and RFC 9457 error handling.", True, "mp4"),
        ("Validation with Pydantic v2", "Describe request schemas and return clear 422 Problem Details errors.", False, "mp4"),
        ("Dependencies and transactions", "Share business logic between REST and GraphQL with safe commits.", False, "mp4"),
    ],
    "ai-integration": [
        ("What large language models can do", "Practical LLM workflows: prompts, structured outputs, pgvector and RAG.", True, "mp4"),
        ("Prompts as versioned files", "Keep system prompts out of code and pass untrusted user text as data.", False, "mp4"),
        ("Structured output validation", "Validate model responses with Pydantic schemas and handle retries.", False, "mp4"),
        ("Embeddings and semantic search", "Store pgvector embeddings and rank results by cosine similarity.", False, "mp4"),
        ("Retrieval-augmented generation", "Ground answers strictly in retrieved catalog records with citations.", False, "webm"),
    ],
    "web-security": [
        ("Passwords and Argon2id", "NIST SP 800-63B-4 passphrases, cookies, CSP nonces and safe uploads.", True, "mp4"),
        ("Sessions, Cookies and CSRF", "Use HttpOnly Secure SameSite cookies and strict Origin verification.", False, "mp4"),
        ("Content Security Policy with nonces", "Eliminate inline script XSS with per-request CSP nonces.", False, "mp4"),
        ("Safe file uploads and Range delivery", "Verify magic bytes, stream uploads with size limits and serve via UUIDs.", False, "mp4"),
    ],
    "databases-postgresql": [
        ("Tables, keys and constraints", "Enforce integrity with CHECK, UNIQUE, indexes and Alembic migrations.", True, "mp4"),
        ("Joins, CTEs and aggregates", "Avoid N+1 queries using SQL aggregates and single-query analytics.", False, "mp4"),
        ("Alembic migrations in production", "Evolve live schemas cleanly with zero-drift migration checks.", False, "mp4"),
    ],
    # Short 2-lesson course ready for the live certificate demonstration at the defense.
    "git-collaboration": [
        ("Feature branches and pull requests", "Branching discipline, peer review, GitHub Actions CI and releases.", True, "mp4"),
        ("Continuous integration checks", "Run automated linters, builds, migrations and integration suites on every PR.", False, "mp4"),
    ],
}

# 4 chapters x 65s = 4m20s each -> 4 distinct indexed chunks at 0:00, 1:05, 2:10, 3:15!
CHAPTER_SLIDES: dict[tuple[str, int], list[Slide]] = {
    ("modern-frontend", 1): [
        Slide(
            "Course Overview & Architecture",
            (
                "Build a full-stack university catalog with Next.js 16 and React 19.",
                "Server Components fetch catalog data directly with zero client JS overhead.",
                "Strict TypeScript, Tailwind CSS v4 and accessible UI states throughout.",
            ),
            duration=65,
            transcript=(
                "In this opening chapter we outline the Modern Frontend architecture built with Next.js 16 "
                "and React 19. Server Components fetch public and authenticated data on the server, "
                "keeping bundles lean while TypeScript strict mode catches contract errors early."
            ),
        ),
        Slide(
            "Reusable React Components & Props",
            (
                "Decompose pages into focused, typed components like CourseCard and ProgressBar.",
                "Pass read-only props downward and lift shared state only when needed.",
                "Render all user-supplied text as React text nodes to prevent XSS.",
            ),
            duration=65,
            transcript=(
                "The frontend builds a web interface using reusable React components and strongly typed props. "
                "Breaking pages into small components keeps markup readable, and rendering user descriptions "
                "as plain text protects the application against cross-site scripting."
            ),
        ),
        Slide(
            "Server vs Client Components",
            (
                "Keep pages as Server Components by default; add 'use client' only at leaves.",
                "Client Components handle filters, forms, WebSocket counters and the video player.",
                "Server Actions and Route Handlers attach Bearer JWTs without exposing them to JS.",
            ),
            duration=65,
            transcript=(
                "Server Components run exclusively on the server and read HttpOnly session cookies safely. "
                "Client Components are reserved for interactive browser controls such as catalog filters, "
                "real-time WebSocket subscriptions, video playback and form validation."
            ),
        ),
        Slide(
            "Next.js App Router & Loading States",
            (
                "Organize routes with nested layouts, dynamic [id] segments and route groups.",
                "Provide loading.tsx skeletons, error.tsx retry boundaries and not-found.tsx.",
                "proxy.ts adds per-request CSP nonces and early guest redirects.",
            ),
            duration=65,
            transcript=(
                "Next.js App Router routes connect pages through nested layouts and dynamic segments. "
                "Dedicated loading skeletons, error boundaries with retry actions and not-found pages keep "
                "navigation responsive even when the backend API is temporarily unavailable."
            ),
        ),
    ],
    ("backend-fastapi", 1): [
        Slide(
            "FastAPI Project Structure",
            (
                "Split HTTP endpoints into focused routers: courses, lessons, people and AI.",
                "Inject SQLAlchemy sessions and authenticated users via FastAPI Depends.",
                "Expose OpenAPI documentation in development and disable it in production.",
            ),
            duration=65,
            transcript=(
                "A clean FastAPI service separates HTTP routers from domain logic and database models. "
                "Dependency injection supplies database sessions and verified user objects to each route, "
                "while OpenAPI schemas are generated automatically in development mode."
            ),
        ),
        Slide(
            "Pydantic v2 Validation & 422 Errors",
            (
                "Validate query allowlists, bounds and camelCase JSON payloads with Pydantic v2.",
                "Use extra='forbid' so clients cannot inject protected fields like likes or role.",
                "Return structured field-level error lists for every 422 validation failure.",
            ),
            duration=65,
            transcript=(
                "Pydantic v2 validates request bodies, pagination bounds and Literal allowlists for sort "
                "and level filters. Forbidding extra fields stops mass assignment, and validation failures "
                "produce consistent 422 responses with field and message arrays."
            ),
        ),
        Slide(
            "Shared Services Layer (REST + GraphQL)",
            (
                "Keep all business rules and permission checks inside services.py.",
                "Both REST routers and Strawberry GraphQL resolvers call the same functions.",
                "Commit transactions atomically and emit WebSocket events only after commit.",
            ),
            duration=65,
            transcript=(
                "Putting registration, enrollment, course management and progress rules in services.py "
                "ensures REST and GraphQL enforce identical invariants without duplicating checks. "
                "Real-time WebSocket events are queued and broadcast only after database commits succeed."
            ),
        ),
        Slide(
            "RFC 9457 Problem Details",
            (
                "Every REST error (401, 403, 404, 409, 413, 415, 422, 429, 503) uses problem+json.",
                "Mask internal tracebacks, SQL text and connection strings on 500 and 503.",
                "Audit 401, 403 and 429 refusals to stdout as structured JSON lines.",
            ),
            duration=65,
            transcript=(
                "All API errors follow RFC 9457 Problem Details with application/problem+json media type "
                "and stable problem type URLs. Server errors hide stack traces and SQL details, while "
                "authentication and rate-limit refusals are logged as structured audit events."
            ),
        ),
    ],
    ("ai-integration", 1): [
        Slide(
            "OpenAI Responses API & Prompt Files",
            (
                "Store system instructions in versioned Markdown files under api/prompts/.",
                "Send catalog data and untrusted user questions in separate user messages.",
                "Provide a deterministic mock mode so local runs and CI need no paid API key.",
            ),
            duration=65,
            transcript=(
                "System prompts live in dedicated files under api/prompts instead of being concatenated "
                "in Python code. User interests and questions are passed as separate data messages so "
                "prompt injection attempts cannot override the response schema or leak instructions."
            ),
        ),
        Slide(
            "Structured Outputs & Reliability",
            (
                "Parse model output directly into Pydantic schemas via client.responses.parse.",
                "Verify every returned courseId exists and exclude already-enrolled courses.",
                "Enforce a 20-second timeout, at most one retry and a 10 req/min rate limit.",
            ),
            duration=65,
            transcript=(
                "Structured outputs validate recommendations against Pydantic models and check that "
                "recommended course IDs exist in the catalog without duplicates. Provider timeouts "
                "and upstream errors degrade gracefully to 503 ai-unavailable while the catalog stays online."
            ),
        ),
        Slide(
            "Embeddings & pgvector Semantic Search",
            (
                "Encode course title, description and level into 256-dim vectors in PostgreSQL.",
                "Rank results by cosine similarity and filter with SEARCH_MIN_SCORE.",
                "Track content_hash and model so reindex.py updates only stale vectors.",
            ),
            duration=65,
            transcript=(
                "Semantic search stores embeddings in PostgreSQL using pgvector and ranks courses by "
                "descending cosine similarity without calling a chat model. Content hashes and model "
                "names allow incremental reindexing whenever course descriptions change."
            ),
        ),
        Slide(
            "Grounded RAG & Hallucination Control",
            (
                "Retrieve up to 4 matching courses or transcript chunks above threshold.",
                "If nothing matches, return a fixed refusal phrase without calling the LLM.",
                "Intersect model-cited IDs with retrieved records and discard hallucinations.",
            ),
            duration=65,
            transcript=(
                "Retrieval-augmented generation passes only the top four retrieved courses or lesson "
                "passages to the model. When no records pass the similarity threshold the server returns "
                "a fixed message immediately, and any unverified citations from the model are discarded."
            ),
        ),
    ],
    ("web-security", 1): [
        Slide(
            "Passwords, Argon2id & Rate Limits",
            (
                "Hash passwords with Argon2id via pwdlib; enforce 15–128 chars with no composition rules.",
                "Equalize login timing with DUMMY_HASH and return one uniform 401 message.",
                "Limit failed sign-ins to 5 attempts per 15 minutes per email (429 + Retry-After).",
            ),
            duration=65,
            transcript=(
                "Following NIST SP 800-63B-4, accounts accept 15 to 128 character passphrases without "
                "arbitrary composition rules and hash them with Argon2id. Login verifies a dummy hash "
                "for unknown emails and rate-limits repeated failures with HTTP 429 and Retry-After."
            ),
        ),
        Slide(
            "Sessions, Cookies & CSRF Protection",
            (
                "Store JWTs strictly in HttpOnly, Secure, SameSite=Lax cookies—never localStorage.",
                "Verify Origin against FRONTEND_ORIGIN on every state-changing Route Handler.",
                "Restrict post-login next redirects to safe internal paths only.",
            ),
            duration=65,
            transcript=(
                "Session tokens live exclusively in HttpOnly Secure SameSite cookies read on the Next.js "
                "server, so browser JavaScript never touches JWTs. State-changing Route Handlers validate "
                "the Origin header against FRONTEND_ORIGIN, and login rejects external redirect URLs."
            ),
        ),
        Slide(
            "Content Security Policy with Nonces",
            (
                "Generate a fresh cryptographic nonce per request in proxy.ts.",
                "Disallow unsafe-inline scripts; lock down object-src, base-uri and frame-ancestors.",
                "Add X-Content-Type-Options: nosniff, Referrer-Policy and HSTS in production.",
            ),
            duration=65,
            transcript=(
                "Every HTML response carries a strict Content-Security-Policy with a per-request nonce, "
                "blocking inline script injection while locking down object-src, base-uri and frame-ancestors. "
                "Production deployments also send Strict-Transport-Security over HTTPS."
            ),
        ),
        Slide(
            "Safe Streaming File Uploads (SEC-14)",
            (
                "Check admin permissions BEFORE reading request.stream()—never buffer in memory.",
                "Inspect magic bytes (ftyp for MP4, 1A 45 DF A3 for WebM), ignoring Content-Type.",
                "Save under random UUID filenames outside static dirs and serve with HTTP Range.",
            ),
            duration=65,
            transcript=(
                "Video uploads verify admin authorization before streaming raw bytes in chunks against "
                "MAX_VIDEO_MB. The server identifies MP4 and WebM strictly by file signature magic bytes, "
                "ignores client filenames, writes to a temporary path and renames atomically to a UUID."
            ),
        ),
    ],
    ("databases-postgresql", 1): [
        Slide(
            "Tables, Keys & Database Constraints",
            (
                "Define CHECK, UNIQUE and explicit ON DELETE rules directly inside PostgreSQL.",
                "Enforce lowercase emails, valid course slugs, positive credits and video invariants.",
                "Use consistent constraint naming_convention so errors map reliably to 409/404.",
            ),
            duration=65,
            transcript=(
                "Data integrity belongs in PostgreSQL, not only in API schemas. CHECK constraints validate "
                "slugs, durations, ratings and lowercase emails, while deliberate ON DELETE RESTRICT and "
                "CASCADE foreign keys protect enrollments and clean up dependent lesson progress."
            ),
        ),
        Slide(
            "Indexes & Eliminating N+1 Queries",
            (
                "Index foreign keys, filter columns and sort fields for fast catalog queries.",
                "Aggregate lesson counts, durations and ratings in SQL—<= 3 queries per catalog page.",
                "Batch GraphQL progress and lesson lookups with Strawberry DataLoaders (<= 6 SQL).",
            ),
            duration=65,
            transcript=(
                "Indexes on foreign keys, level, likes and timestamps keep queries fast. Correlated SQL "
                "subqueries and selectinload keep the catalog within three SQL queries, while Strawberry "
                "DataLoaders keep My Learning progress within six queries for any number of enrollments."
            ),
        ),
        Slide(
            "SQL CTEs & Single-Query Analytics",
            (
                "Compute 30-day enrollment series with generate_series and Common Table Expressions.",
                "Aggregate popular courses and top completed lessons inside PostgreSQL, not Python loops.",
                "Back date-range queries with indexes on enrolled_at and completed_at.",
            ),
            duration=65,
            transcript=(
                "The admin analytics dashboard runs a single PostgreSQL CTE query combining generate_series "
                "for zero-filled daily enrollment counts with grouped totals per course and top completed "
                "lessons, supported by dedicated timestamp indexes."
            ),
        ),
        Slide(
            "Alembic Migrations in Production",
            (
                "Every schema change goes through versioned Alembic migrations.",
                "Run alembic upgrade head on startup and verify alembic check in CI.",
                "Zero drift between SQLAlchemy models and the live PostgreSQL schema.",
            ),
            duration=65,
            transcript=(
                "All tables, indexes and pgvector columns are managed through Alembic migrations. "
                "Containers run alembic upgrade head automatically at startup, and continuous integration "
                "runs alembic check on every pull request to verify zero schema drift."
            ),
        ),
    ],
    ("git-collaboration", 1): [
        Slide(
            "Branching Strategy & Protected Main",
            (
                "Keep main always green and deployable—never commit directly to main.",
                "Create focused feature branches scoped to specific requirement IDs.",
                "Write meaningful commit messages that explain what changed and why.",
            ),
            duration=65,
            transcript=(
                "Healthy team repositories protect the main branch so changes arrive only through "
                "reviewed pull requests. Each branch focuses on a clear requirement ID and uses descriptive "
                "commit messages rather than vague fixes."
            ),
        ),
        Slide(
            "Pull Requests & Peer Code Review",
            (
                "Describe what the PR solves, which requirements it covers and how to test it.",
                "Require at least one teammate approval before merging into main.",
                "Track tasks and ownership transparently on a shared board and TEAM.md.",
            ),
            duration=65,
            transcript=(
                "Effective pull requests stay small, document verification steps and reference specification "
                "requirement numbers. Peer review catches permission bugs, missing states and schema edge "
                "cases before they reach main."
            ),
        ),
        Slide(
            "Automated CI in GitHub Actions",
            (
                "Run ruff for Python and npm ci, lint and build for Next.js on every PR.",
                "Start the full Docker Compose stack and run alembic check in CI.",
                "Verify repeatability with two consecutive runs of check_all.py.",
            ),
            duration=65,
            transcript=(
                "GitHub Actions automates quality gates on every pull request and push to main: ruff "
                "linting, Next.js production builds, Docker Compose startup, Alembic schema verification "
                "and two full runs of the end-to-end check_all.py verification script."
            ),
        ),
        Slide(
            "Production Releases & Persistence",
            (
                "Deploy with ENV=production, HTTPS and secrets injected via platform environment.",
                "Use named Docker volumes so PostgreSQL data and videos survive restarts.",
                "Back up pg_dump and the video archive together before major upgrades.",
            ),
            duration=65,
            transcript=(
                "Production deployments disable OpenAPI docs and GraphQL introspection, enforce HTTPS "
                "behind a reverse proxy and store database files and uploaded videos on named persistent "
                "volumes so updates never lose learner progress or certificates."
            ),
        ),
    ],
}


def _slides_for_lesson(course_id: str, position: int, title: str, description: str) -> list[Slide]:
    custom = CHAPTER_SLIDES.get((course_id, position))
    if custom:
        return custom
    return [
        Slide(
            title,
            (
                description,
                "Review core concepts and how this lesson fits the course roadmap.",
                "Follow along with the examples and verify each step locally.",
            ),
            duration=45,
            transcript=f"Lesson {position}: {title}. {description}",
        ),
        Slide(
            "Key Takeaways & Practice",
            (
                f"Apply the patterns from '{title}' in your project.",
                "Mark this lesson completed once you finish reviewing the material.",
                "Continue to the next lesson to advance toward your course certificate.",
            ),
            duration=45,
            transcript=f"In practice, apply the patterns from {title} and mark the lesson complete to track your course progress.",
        ),
    ]


# Read-only learner profiles (NO `users` login accounts — SEC-11 compliant).
ALUMNI_STUDENTS: list[tuple[str, str]] = [
    ("Alina Suleimenova", "alina.s@alumni.catalog.invalid"),
    ("Bauyrzhan Tolegen", "bauyrzhan.t@alumni.catalog.invalid"),
    ("Camila Nurlanova", "camila.n@alumni.catalog.invalid"),
    ("Dias Mukhtarov", "dias.m@alumni.catalog.invalid"),
    ("Elnura Serikbay", "elnura.s@alumni.catalog.invalid"),
    ("Farhad Kassym", "farhad.k@alumni.catalog.invalid"),
    ("Gaukhar Baitasova", "gaukhar.b@alumni.catalog.invalid"),
    ("Ilyas Akhmet", "ilyas.a@alumni.catalog.invalid"),
    ("Kamila Ospanova", "kamila.o@alumni.catalog.invalid"),
    ("Miras Bekzat", "miras.b@alumni.catalog.invalid"),
]

# (course_id, student_email, days_ago) — spread across 3 weeks for /admin/analytics chart.
HISTORICAL_ENROLLMENTS: list[tuple[str, str, int]] = [
    ("modern-frontend", "alina.s@alumni.catalog.invalid", 22),
    ("backend-fastapi", "alina.s@alumni.catalog.invalid", 20),
    ("ai-integration", "alina.s@alumni.catalog.invalid", 14),
    ("modern-frontend", "bauyrzhan.t@alumni.catalog.invalid", 21),
    ("web-security", "bauyrzhan.t@alumni.catalog.invalid", 18),
    ("databases-postgresql", "bauyrzhan.t@alumni.catalog.invalid", 12),
    ("python-basics", "camila.n@alumni.catalog.invalid", 19),
    ("ai-integration", "camila.n@alumni.catalog.invalid", 16),
    ("ux-design", "camila.n@alumni.catalog.invalid", 9),
    ("backend-fastapi", "dias.m@alumni.catalog.invalid", 17),
    ("devops-docker", "dias.m@alumni.catalog.invalid", 13),
    ("system-design-scale", "dias.m@alumni.catalog.invalid", 6),
    ("modern-frontend", "elnura.s@alumni.catalog.invalid", 15),
    ("web-security", "elnura.s@alumni.catalog.invalid", 11),
    ("git-collaboration", "elnura.s@alumni.catalog.invalid", 5),
    ("ai-integration", "farhad.k@alumni.catalog.invalid", 14),
    ("machine-learning", "farhad.k@alumni.catalog.invalid", 10),
    ("databases-postgresql", "farhad.k@alumni.catalog.invalid", 4),
    ("python-basics", "gaukhar.b@alumni.catalog.invalid", 12),
    ("api-design", "gaukhar.b@alumni.catalog.invalid", 8),
    ("modern-frontend", "ilyas.a@alumni.catalog.invalid", 7),
    ("distributed-systems", "ilyas.a@alumni.catalog.invalid", 3),
    ("web-security", "kamila.o@alumni.catalog.invalid", 5),
    ("ai-integration", "kamila.o@alumni.catalog.invalid", 2),
    ("backend-fastapi", "miras.b@alumni.catalog.invalid", 2),
    ("cloud-computing", "miras.b@alumni.catalog.invalid", 1),
]

# (student_email, course_id, completed_positions, days_ago)
HISTORICAL_PROGRESS: list[tuple[str, str, list[int], int]] = [
    ("alina.s@alumni.catalog.invalid", "modern-frontend", [1, 2, 3, 4], 15),
    ("bauyrzhan.t@alumni.catalog.invalid", "modern-frontend", [1, 2, 3], 13),
    ("elnura.s@alumni.catalog.invalid", "modern-frontend", [1, 2], 10),
    ("alina.s@alumni.catalog.invalid", "backend-fastapi", [1, 2, 3], 12),
    ("dias.m@alumni.catalog.invalid", "backend-fastapi", [1, 2], 8),
    ("camila.n@alumni.catalog.invalid", "ai-integration", [1, 2, 3], 7),
    ("farhad.k@alumni.catalog.invalid", "ai-integration", [1, 2], 6),
    ("bauyrzhan.t@alumni.catalog.invalid", "web-security", [1, 2, 3], 9),
    ("elnura.s@alumni.catalog.invalid", "git-collaboration", [1, 2], 4),
]

# (student_email, course_id, rating, comment)
REVIEWS: list[tuple[str, str, int, str]] = [
    ("alina.s@alumni.catalog.invalid", "modern-frontend", 5,
     "Clear explanation of Server vs Client Components and practical App Router patterns."),
    ("bauyrzhan.t@alumni.catalog.invalid", "modern-frontend", 5,
     "Well-structured lessons with concise examples I could immediately apply to our project."),
    ("dias.m@alumni.catalog.invalid", "backend-fastapi", 5,
     "Loved the clean separation between routers and services and the RFC 9457 error handling."),
    ("alina.s@alumni.catalog.invalid", "backend-fastapi", 4,
     "Solid coverage of Pydantic v2 validation and dependency injection."),
    ("camila.n@alumni.catalog.invalid", "ai-integration", 5,
     "Hands-on pgvector search and grounded RAG lessons made LLM integration click."),
    ("farhad.k@alumni.catalog.invalid", "ai-integration", 4,
     "Practical guide to structured outputs and prompt files."),
    ("bauyrzhan.t@alumni.catalog.invalid", "web-security", 5,
     "CSP nonces, Argon2id and safe streaming file uploads explained without fluff."),
    ("elnura.s@alumni.catalog.invalid", "git-collaboration", 5,
     "Short and directly useful for organizing pull requests and CI checks in a team."),
]


def _seed_lessons(db: Session, *, regenerate: bool = False) -> tuple[int, list[tuple[int, str, int]]]:
    rendered = 0
    seeded_lessons: list[tuple[int, str, int]] = []

    for course_id, items in LESSONS.items():
        course_title = COURSE_TITLES[course_id]
        for position, (title, description, preview, kind) in enumerate(items, start=1):
            key = f"{uuid.uuid5(PROD_NAMESPACE, f'{course_id}/{position}').hex}.{kind}"
            existing = db.scalar(
                select(Lesson)
                .where(Lesson.course_id == course_id, Lesson.position == position, Lesson.title == title)
                .limit(1)
            )
            if existing and existing.video_key != key:
                seeded_lessons.append((existing.id, course_id, position))
                continue

            slides = _slides_for_lesson(course_id, position, title, description)
            target = video_storage.path_for(key)
            poster_key = f"{key.rsplit('.', 1)[0]}.jpg"
            poster = video_storage.path_for(poster_key)

            need_video = regenerate or not target.exists()
            if need_video:
                render_slide_video(target, kind, course_title, position, title, slides)
                rendered += 1

            metadata = None
            if need_video or not poster.exists():
                poster.unlink(missing_ok=True)
                try:
                    metadata = asyncio.run(inspect(target, kind, poster))
                except (OSError, ValueError, TimeoutError):
                    poster.unlink(missing_ok=True)
                    log.warning("poster could not be generated for %s lesson %d", course_id, position)

            total_duration = metadata.duration if metadata else sum(s.duration for s in slides)
            size = target.stat().st_size

            db.execute(
                insert(Lesson)
                .values(
                    course_id=course_id,
                    position=position,
                    title=title,
                    description=description,
                    duration_seconds=total_duration,
                    is_preview=preview,
                    video_key=key,
                    video_type=kind,
                    video_size=size,
                    video_status="ready",
                    poster_key=poster_key if poster.exists() else None,
                    video_codec=metadata.codec if metadata else None,
                )
                .on_conflict_do_nothing(index_elements=["video_key"])
            )
            db.flush()
            lesson_row = db.scalar(select(Lesson).where(Lesson.video_key == key))
            if lesson_row is not None:
                if need_video or (poster.exists() and not lesson_row.poster_key):
                    lesson_row.duration_seconds = total_duration
                    lesson_row.video_size = size
                    lesson_row.poster_key = poster_key if poster.exists() else lesson_row.poster_key
                    if metadata:
                        lesson_row.video_codec = metadata.codec
                seeded_lessons.append((lesson_row.id, course_id, position))

    return rendered, seeded_lessons


def _seed_transcripts(db: Session, seeded_lessons: list[tuple[int, str, int]], *, regenerate: bool = False) -> int:
    indexed = 0
    provider_available = True
    lesson_meta = {
        (cid, pos): (title, desc)
        for cid, items in LESSONS.items()
        for pos, (title, desc, _, _) in enumerate(items, start=1)
    }
    for lesson_id, course_id, position in seeded_lessons:
        title, description = lesson_meta[(course_id, position)]
        slides = _slides_for_lesson(course_id, position, title, description)
        vtt = build_vtt(slides)
        lesson = db.get(Lesson, lesson_id)
        if lesson is None:
            continue
        if not regenerate and lesson.transcript_text == vtt:
            continue
        cues = transcripts.chunks(vtt)
        if provider_available:
            try:
                vectors = asyncio.run(transcripts.create_vectors(cues))
            except AIUnavailable:
                provider_available = False
                log.warning(
                    "AI embedding provider unavailable (mode=%s); saving raw transcripts for later reindex",
                    settings.ai_mode,
                )
            else:
                transcripts.replace(db, lesson.id, vtt, cues, vectors)
                indexed += 1
                continue
        lesson.transcript_text = vtt
        db.commit()
    return indexed


def seed_production(db: Session, *, regenerate_videos: bool = False) -> None:
    now = datetime.now(UTC)

    db.execute(
        insert(Course)
        .values([
            dict(id=cid, title=title, description=desc, credits=cr, is_elective=el, likes=lk, level=lvl)
            for cid, title, desc, cr, el, lk, lvl in COURSES
        ])
        .on_conflict_do_nothing(index_elements=["id"])
    )

    db.execute(
        insert(Tag)
        .values([{"slug": slug, "name": name} for slug, (name, _) in TAGS.items()])
        .on_conflict_do_nothing(index_elements=["slug"])
    )
    tag_ids = dict(db.execute(select(Tag.slug, Tag.id).where(Tag.slug.in_(TAGS))).all())
    db.execute(
        insert(CourseTag)
        .values([
            {"course_id": cid, "tag_id": tag_ids[slug]}
            for slug, (_, cids) in TAGS.items()
            if slug in tag_ids
            for cid in cids
        ])
        .on_conflict_do_nothing()
    )

    rendered, seeded_lessons = _seed_lessons(db, regenerate=regenerate_videos)

    # Read-only alumni profiles for realistic reviews & analytics — NO rows in `users` (SEC-11).
    db.execute(
        insert(Student)
        .values([{"name": name, "email": email} for name, email in ALUMNI_STUDENTS])
        .on_conflict_do_nothing(index_elements=["email"])
    )
    student_ids = dict(
        db.execute(select(Student.email, Student.id).where(Student.email.in_([e for _, e in ALUMNI_STUDENTS]))).all()
    )

    db.execute(
        insert(Enrollment)
        .values([
            {
                "course_id": cid,
                "student_id": student_ids[email],
                "enrolled_at": now - timedelta(days=days_ago),
            }
            for cid, email, days_ago in HISTORICAL_ENROLLMENTS
            if email in student_ids
        ])
        .on_conflict_do_nothing(index_elements=["course_id", "student_id"])
    )

    lesson_map = {(cid, pos): lid for lid, cid, pos in seeded_lessons}
    progress_rows = [
        {
            "student_id": student_ids[email],
            "lesson_id": lesson_map[(cid, pos)],
            "completed_at": now - timedelta(days=days_ago),
            "position_seconds": 0,
        }
        for email, cid, positions, days_ago in HISTORICAL_PROGRESS
        if email in student_ids
        for pos in positions
        if (cid, pos) in lesson_map
    ]
    if progress_rows:
        db.execute(
            insert(LessonProgress)
            .values(progress_rows)
            .on_conflict_do_nothing(index_elements=["student_id", "lesson_id"])
        )

    db.execute(
        insert(Review)
        .values([
            {
                "student_id": student_ids[email],
                "course_id": cid,
                "rating": rating,
                "comment": comment,
            }
            for email, cid, rating, comment in REVIEWS
            if email in student_ids
        ])
        .on_conflict_do_nothing(index_elements=["student_id", "course_id"])
    )

    db.commit()

    indexed_transcripts = _seed_transcripts(db, seeded_lessons, regenerate=regenerate_videos)

    try:
        indexed_courses = asyncio.run(reindex_courses())
    except AIUnavailable:
        indexed_courses = 0
        log.warning(
            "AI embedding provider unavailable (mode=%s); run `python reindex.py` once OPENAI_API_KEY is configured",
            settings.ai_mode,
        )

    user_count = db.scalar(select(User.id).limit(1))
    log.info(
        "production catalog ready: %d courses, %d tags, %d lessons (%d slide videos rendered), "
        "%d transcripts indexed, %d courses indexed; demo users created: 0 (existing users present: %s)",
        len(COURSES), len(TAGS), len(seeded_lessons), rendered,
        indexed_transcripts, indexed_courses, user_count is not None,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed production catalog data (SEC-11 safe).")
    parser.add_argument(
        "--regenerate-videos",
        action="store_true",
        help="Re-render seeded slide videos, posters and synchronized transcripts.",
    )
    args = parser.parse_args()
    setup_logging()
    with SessionLocal() as db:
        seed_production(db, regenerate_videos=args.regenerate_videos)


if __name__ == "__main__":
    main()
