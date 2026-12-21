"""Idempotent production catalog seed for the live defense (SEC-11 safe).

Populates courses, tags, video lessons with posters, indexed WebVTT transcripts,
course embeddings, and historical read-only activity (reviews & analytics data)
WITHOUT creating any `users` login accounts or demo passwords.

Run explicitly on a production deployment after migrations and `bootstrap_admin`:
    python seed_prod.py
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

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
from video_processing import Metadata, inspect

log = logging.getLogger("seed.prod")

SEED_DIR = Path(__file__).resolve().parent / "seed"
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
        ("Welcome and course overview", "What we build in this course and how the lessons fit together.", True, "mp4"),
        ("React components and props", "Split a page into reusable components and pass typed data with props.", False, "mp4"),
        ("Server and Client Components", "When code runs on the server, when in the browser, and why it matters.", False, "mp4"),
        ("Routing with the App Router", "Layouts, dynamic segments, error boundaries and loading states in Next.js.", False, "mp4"),
    ],
    "backend-fastapi": [
        ("Your first FastAPI endpoint", "Structure routers, services and automatic OpenAPI documentation.", True, "mp4"),
        ("Validation with Pydantic v2", "Describe request schemas and return RFC 9457 Problem Details on 422.", False, "mp4"),
        ("Dependencies and transactions", "Share business logic between REST and GraphQL with safe commits.", False, "mp4"),
    ],
    "ai-integration": [
        ("What large language models can do", "Overview of practical LLM workflows in production web apps.", True, "mp4"),
        ("Prompts as versioned files", "Keep system prompts out of code and pass untrusted user text as data.", False, "mp4"),
        ("Structured output validation", "Validate model responses with Pydantic schemas and handle retries.", False, "mp4"),
        ("Embeddings and semantic search", "Store pgvector embeddings and rank results by cosine similarity.", False, "mp4"),
        ("Retrieval-augmented generation", "Ground answers strictly in retrieved catalog records with citations.", False, "webm"),
    ],
    "web-security": [
        ("Passwords and Argon2id", "Follow NIST SP 800-63B-4: long passphrases, Argon2id hashing and rate limits.", True, "mp4"),
        ("Sessions, Cookies and CSRF", "Use HttpOnly Secure SameSite cookies and strict Origin verification.", False, "mp4"),
        ("Content Security Policy with nonces", "Eliminate inline script XSS with per-request CSP nonces.", False, "mp4"),
        ("Safe file uploads and Range delivery", "Verify magic bytes, stream uploads with size limits and serve via UUIDs.", False, "mp4"),
    ],
    "databases-postgresql": [
        ("Tables, keys and constraints", "Enforce data integrity directly in PostgreSQL with CHECK and UNIQUE.", True, "mp4"),
        ("Joins, CTEs and aggregates", "Avoid N+1 queries using SQL aggregates and single-query analytics.", False, "mp4"),
        ("Alembic migrations in production", "Evolve live schemas cleanly with zero-drift migration checks.", False, "mp4"),
    ],
    # Short 2-lesson course ready for the live certificate demonstration at the defense.
    "git-collaboration": [
        ("Feature branches and pull requests", "Keep main protected with focused pull requests and peer review.", True, "mp4"),
        ("Continuous integration checks", "Run automated linters, builds, migrations and integration suites on every PR.", False, "mp4"),
    ],
}

TRANSCRIPTS: dict[tuple[str, int], str] = {
    ("modern-frontend", 1): (SEED_DIR / "frontend-intro.vtt").read_text(encoding="utf-8"),
    ("backend-fastapi", 1): (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\n"
        "FastAPI separates HTTP routers from the shared services layer and validates payloads with Pydantic.\n\n"
        "00:00:02.500 --> 00:00:05.000\n"
        "Every error returns RFC 9457 Problem Details so clients can display exact field-level messages.\n"
    ),
    ("ai-integration", 1): (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\n"
        "Semantic search encodes course descriptions into pgvector embeddings and ranks by cosine similarity.\n\n"
        "00:00:02.500 --> 00:00:05.000\n"
        "Retrieval-augmented generation answers only from retrieved sources and refuses off-topic questions.\n"
    ),
    ("web-security", 1): (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\n"
        "Store passwords with Argon2id, enforce 15 to 128 characters without composition rules, and rate limit sign-ins.\n\n"
        "00:00:02.500 --> 00:00:05.000\n"
        "Keep JWT tokens inside HttpOnly Secure cookies so browser JavaScript never accesses credentials.\n"
    ),
    ("databases-postgresql", 1): (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\n"
        "Define CHECK constraints, UNIQUE indexes and deliberate ON DELETE foreign keys inside PostgreSQL.\n\n"
        "00:00:02.500 --> 00:00:05.000\n"
        "Use SQL aggregates and DataLoaders to eliminate N+1 query bottlenecks in catalog and learning views.\n"
    ),
    ("git-collaboration", 1): (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\n"
        "Protect the main branch by merging changes only through reviewed pull requests linked to requirement IDs.\n\n"
        "00:00:02.500 --> 00:00:05.000\n"
        "GitHub Actions verifies linting, builds, Alembic migrations and end-to-end tests before every merge.\n"
    ),
}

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


def _seed_lessons(db: Session) -> tuple[int, list[tuple[int, str, int]]]:
    copied = 0
    seeded_lessons: list[tuple[int, str, int]] = []
    posters: dict[str, tuple[Path, Metadata]] = {}

    for course_id, items in LESSONS.items():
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

            source = SEED_DIR / f"sample.{kind}"
            target = video_storage.path_for(key)
            if not target.exists():
                shutil.copyfile(source, target)
                copied += 1

            poster_key = f"{key.rsplit('.', 1)[0]}.jpg"
            poster = video_storage.path_for(poster_key)
            metadata = None
            if not poster.exists():
                try:
                    cached = posters.get(kind)
                    if cached:
                        previous, metadata = cached
                        shutil.copyfile(previous, poster)
                    else:
                        metadata = asyncio.run(inspect(target, kind, poster))
                        posters[kind] = (poster, metadata)
                except (OSError, ValueError, TimeoutError):
                    poster.unlink(missing_ok=True)
                    log.warning("poster could not be generated for %s lesson %d", course_id, position)

            db.execute(
                insert(Lesson)
                .values(
                    course_id=course_id,
                    position=position,
                    title=title,
                    description=description,
                    duration_seconds=metadata.duration if metadata else 5,
                    is_preview=preview,
                    video_key=key,
                    video_type=kind,
                    video_size=source.stat().st_size,
                    video_status="ready",
                    poster_key=poster_key if poster.exists() else None,
                    video_codec=metadata.codec if metadata else None,
                )
                .on_conflict_do_nothing(index_elements=["video_key"])
            )
            db.flush()
            lesson_row = db.scalar(select(Lesson).where(Lesson.video_key == key))
            if lesson_row is not None:
                if poster.exists() and not lesson_row.poster_key:
                    lesson_row.poster_key = poster_key
                    if metadata:
                        lesson_row.video_codec = metadata.codec
                        lesson_row.duration_seconds = metadata.duration
                seeded_lessons.append((lesson_row.id, course_id, position))

    return copied, seeded_lessons


def _seed_transcripts(db: Session, seeded_lessons: list[tuple[int, str, int]]) -> int:
    indexed = 0
    for lesson_id, course_id, position in seeded_lessons:
        vtt = TRANSCRIPTS.get((course_id, position))
        if not vtt:
            continue
        lesson = db.get(Lesson, lesson_id)
        if lesson is None or lesson.transcript_text is not None:
            continue
        cues = transcripts.chunks(vtt)
        try:
            vectors = asyncio.run(transcripts.create_vectors(cues))
        except AIUnavailable:
            log.warning(
                "AI embedding provider unavailable (mode=%s); skipped transcript indexing for %s #%d",
                settings.ai_mode, course_id, position,
            )
            return indexed
        transcripts.replace(db, lesson.id, vtt, cues, vectors)
        indexed += 1
    return indexed


def seed_production(db: Session) -> None:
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

    copied, seeded_lessons = _seed_lessons(db)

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

    indexed_transcripts = _seed_transcripts(db, seeded_lessons)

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
        "production catalog ready: %d courses, %d tags, %d lessons (%d video files copied), "
        "%d transcripts indexed, %d courses indexed; demo users created: 0 (existing users present: %s)",
        len(COURSES), len(TAGS), len(seeded_lessons), copied,
        indexed_transcripts, indexed_courses, user_count is not None,
    )


def main() -> None:
    setup_logging()
    with SessionLocal() as db:
        seed_production(db)


if __name__ == "__main__":
    main()
