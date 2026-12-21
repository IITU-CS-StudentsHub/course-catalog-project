"""Idempotent demo data (FR-08) and the production admin bootstrap (SEC-11).

Run any number of times: existing rows are kept, nothing is duplicated.
"""

import asyncio
import logging
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import transcripts
import video_storage
from ai_provider import AIUnavailable
from config import settings
from db import SessionLocal
from logs import setup_logging
from models import Course, CourseTag, Enrollment, Favorite, Lesson, LessonProgress, Review, Student, Tag, User
from security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, password_hash
from video_processing import Metadata, inspect

log = logging.getLogger("seed")

COURSES = [
    # id, title, description, credits, is_elective, likes, level
    ("modern-frontend", "Modern Frontend: React & Next.js",
     "Build fast user interfaces with React 19, Server Components and the Next.js App Router: "
     "routing, data fetching, forms and deployment of a real web application.", 5, False, 24, "intermediate"),
    ("backend-fastapi", "Backend Foundations: FastAPI",
     "Design asynchronous REST services in Python with FastAPI and Pydantic: validation, "
     "dependency injection, error handling and automatic OpenAPI documentation.", 5, False, 19, "intermediate"),
    ("databases-postgresql", "Relational Databases: PostgreSQL",
     "Model data with tables, keys and constraints, write SQL queries with joins and aggregates, "
     "and evolve the schema safely with SQLAlchemy and Alembic migrations.", 5, False, 15, "intermediate"),
    ("api-design", "API Design: REST vs GraphQL",
     "Compare REST resources and GraphQL schemas in one hands-on project: pagination, errors, "
     "versioning and the N+1 problem with DataLoaders.", 4, True, 11, "beginner"),
    ("web-security", "Web Security Essentials",
     "Protect web applications from common attacks: passwords and JWT sign-in, XSS, CSRF, "
     "SQL injection, security headers and the OWASP Top 10.", 4, False, 21, "intermediate"),
    ("ai-integration", "AI/LLM Integration",
     "Add language-model features to an application with the OpenAI API: prompts, structured "
     "output, embeddings, semantic search and retrieval-augmented generation.", 5, True, 32, "beginner"),
    ("python-basics", "Python Programming Basics",
     "Start programming from zero: variables, conditions, loops, functions, lists and "
     "dictionaries, reading files and writing small useful scripts.", 4, False, 28, "beginner"),
    ("data-structures", "Data Structures and Algorithms",
     "Arrays, linked lists, stacks, queues, hash tables, trees and graphs; sorting and searching; "
     "estimating running time with big-O notation.", 5, False, 17, "intermediate"),
    ("devops-docker", "DevOps with Docker and CI",
     "Package services into containers, describe a multi-service stack with Docker Compose and "
     "automate testing and delivery with GitHub Actions pipelines.", 4, True, 14, "intermediate"),
    ("machine-learning", "Introduction to Machine Learning",
     "Teach computers to learn from data: regression, classification, model evaluation, "
     "overfitting and practical experiments with scikit-learn.", 5, True, 26, "advanced"),
    ("ux-design", "User Experience and Interface Design",
     "Research user needs, sketch wireframes, build prototypes and test usability; accessibility, "
     "typography and colour in interface design.", 3, True, 9, "beginner"),
    ("distributed-systems", "Distributed Systems",
     "How many computers work as one: replication, consistency, consensus, message queues, "
     "caching and designing services that survive failures.", 5, True, 12, "advanced"),
    ("mobile-development", "Mobile App Development",
     "Create cross-platform mobile applications for phones: navigation, offline storage, push "
     "notifications and publishing to the app stores.", 4, True, 18, "intermediate"),
    ("cloud-computing", "Cloud Computing Fundamentals",
     "Virtual machines, storage, networking and serverless functions in the public cloud; costs, "
     "scaling and infrastructure as code.", 4, True, 10, "advanced"),
]

STUDENTS = [
    ("Aigerim Sadykova", "aigerim@example.com"),
    ("Daniyar Bekov", "daniyar@example.com"),
    ("Asel Omarova", "asel@example.com"),
    ("Timur Akhmetov", "timur@example.com"),
    ("Dana Serikova", "dana@example.com"),
    ("Arman Zhunusov", "arman@example.com"),
    ("Madina Kassymova", "madina@example.com"),
    ("Nursultan Abenov", "nursultan@example.com"),
]

# (e-mail, role, linked student e-mail, password) — listed in README.md (local demo only).
DEMO_USERS = [
    ("admin@example.com", "admin", None, "admin-demo-password"),
    ("aigerim@example.com", "student", "aigerim@example.com", "aigerim-demo-pass"),
    ("daniyar@example.com", "student", "daniyar@example.com", "daniyar-demo-pass"),
    ("asel@example.com", "student", "asel@example.com", "asel-demo-password"),
]

ENROLLMENTS = [
    ("modern-frontend", "aigerim@example.com"),
    ("ai-integration", "aigerim@example.com"),
    ("backend-fastapi", "aigerim@example.com"),
    ("modern-frontend", "daniyar@example.com"),
    ("backend-fastapi", "daniyar@example.com"),
    ("web-security", "daniyar@example.com"),
    ("python-basics", "timur@example.com"),
    ("machine-learning", "dana@example.com"),
    ("ux-design", "madina@example.com"),
    ("ai-integration", "arman@example.com"),
]


SEED_DIR = Path(__file__).resolve().parent / "seed"
SEED_NAMESPACE = uuid.UUID("6f1d3c2e-8a4b-4c1e-9f7a-2b5d8e0c4a11")

# course id -> lessons (title, description, is_preview). Every lesson gets the 5-second demo clip.
LESSONS = {
    "modern-frontend": [
        ("Welcome and course overview", "What we build in this course and how the lessons fit together.", True),
        ("React components and props", "Split a page into components and pass data down with props.", False),
        ("Server and Client Components", "When code runs on the server, when in the browser, and why it matters.", False),
        ("Routing with the App Router", "Layouts, dynamic segments and loading states in Next.js.", False),
    ],
    "backend-fastapi": [
        ("Your first FastAPI endpoint", "Install FastAPI, write a route and explore the automatic docs.", True),
        ("Validation with Pydantic", "Describe request bodies and get clear 422 errors for free.", False),
        ("Dependencies and errors", "Share logic between routes and return Problem Details.", False),
    ],
    "ai-integration": [
        ("What large language models can do", "A tour of LLM features you can add to an application.", True),
        ("Prompts as files", "Keep system prompts out of code and pass user text as data.", False),
        ("Structured output", "Validate model answers against a schema and retry once.", False),
        ("Embeddings and semantic search", "Turn text into vectors and find courses by meaning.", False),
        ("Retrieval-augmented generation", "Answer questions only from the documents you found.", False),
    ],
}
# (student e-mail, course id, completed lesson positions, resume position in seconds)
PROGRESS = [("aigerim@example.com", "modern-frontend", [1, 2], 3)]

DEMO_TAGS = {
    "web": ("Web development", ["modern-frontend", "backend-fastapi", "api-design", "web-security"]),
    "python": ("Python", ["backend-fastapi", "python-basics", "ai-integration", "machine-learning"]),
    "data": ("Data", ["databases-postgresql", "data-structures", "machine-learning", "ai-integration"]),
    "infrastructure": ("Infrastructure", ["devops-docker", "distributed-systems", "cloud-computing"]),
    "design": ("Design", ["modern-frontend", "ux-design", "mobile-development"]),
}


def seed_feature_reads(db: Session, student_ids: dict[str, int]) -> None:
    # The demo review remains even when moderated, so startup doesn't restore
    # favorites and tags that someone removed through the application.
    seeded_review = db.scalar(select(Review.id).where(
        Review.student_id == student_ids["aigerim@example.com"], Review.course_id == "modern-frontend",
    ))
    if seeded_review is not None:
        return
    db.execute(insert(Tag).values([
        {"slug": slug, "name": name} for slug, (name, _) in DEMO_TAGS.items()
    ]).on_conflict_do_nothing())
    tags = dict(db.execute(select(Tag.slug, Tag.id).where(Tag.slug.in_(DEMO_TAGS))).all())
    db.execute(insert(CourseTag).values([
        {"course_id": course, "tag_id": tags[slug]}
        for slug, (_, courses) in DEMO_TAGS.items()
        if slug in tags
        for course in courses
    ]).on_conflict_do_nothing())
    db.execute(insert(Favorite).values(
        student_id=student_ids["aigerim@example.com"], course_id="modern-frontend",
    ).on_conflict_do_nothing())
    db.execute(insert(Review).values([
        {"student_id": student_ids["aigerim@example.com"], "course_id": "modern-frontend",
         "rating": 5, "comment": "The lesson on server and client components made the distinction clear."},
        {"student_id": student_ids["daniyar@example.com"], "course_id": "backend-fastapi",
         "rating": 4, "comment": "The examples made validation errors easier to understand."},
    ]).on_conflict_do_nothing(index_elements=["student_id", "course_id"]))


def seed_lessons(db: Session, student_ids: dict[str, int]) -> int:
    """Lessons with deterministic file names, so a second run copies nothing and inserts nothing."""
    created_files = 0
    posters: dict[str, tuple[Path, Metadata]] = {}
    for course_id, lessons in LESSONS.items():
        for position, (title, description, preview) in enumerate(lessons, start=1):
            kind = "webm" if (course_id, position) == ("ai-integration", 5) else "mp4"
            key = f"{uuid.uuid5(SEED_NAMESPACE, f'{course_id}/{position}').hex}.{kind}"
            existing = db.scalar(select(Lesson).where(
                Lesson.course_id == course_id, Lesson.position == position, Lesson.title == title,
            ).limit(1))
            if existing and existing.video_key != key:
                continue
            source = SEED_DIR / f"sample.{kind}"
            target = video_storage.path_for(key)
            if not target.exists():
                shutil.copyfile(source, target)
                created_files += 1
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
                    log.warning("demo poster could not be generated")
            db.execute(
                insert(Lesson)
                .values(
                    course_id=course_id, position=position, title=title, description=description,
                    duration_seconds=metadata.duration if metadata else 5, is_preview=preview, video_key=key, video_type=kind,
                    video_size=source.stat().st_size, video_status="ready",
                    poster_key=poster_key if poster.exists() else None, video_codec=metadata.codec if metadata else None,
                )
                .on_conflict_do_nothing(index_elements=["video_key"])
            )
            if existing and poster.exists() and not existing.poster_key:
                existing.poster_key = poster_key
                if metadata:
                    existing.video_codec = metadata.codec
                    existing.duration_seconds = metadata.duration
    db.flush()
    for email, course_id, completed, resume in PROGRESS:
        lessons = db.scalars(select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.position)).all()
        rows = [
            dict(
                student_id=student_ids[email], lesson_id=lesson.id,
                completed_at=datetime.now(UTC) if lesson.position in completed else None,
                position_seconds=resume if lesson.position == max(completed) + 1 else 0,
            )
            for lesson in lessons
            if lesson.position in completed or lesson.position == max(completed) + 1
        ]
        db.execute(insert(LessonProgress).values(rows).on_conflict_do_nothing(index_elements=["student_id", "lesson_id"]))
    return created_files


def seed_demo(db: Session) -> None:
    db.execute(
        insert(Course)
        .values([
            dict(id=i, title=t, description=d, credits=c, is_elective=e, likes=lk, level=lv)
            for i, t, d, c, e, lk, lv in COURSES
        ])
        .on_conflict_do_nothing(index_elements=["id"])
    )
    db.execute(
        insert(Student)
        .values([dict(name=n, email=e) for n, e in STUDENTS])
        .on_conflict_do_nothing(index_elements=["email"])
    )
    student_ids = dict(db.execute(select(Student.email, Student.id)).all())

    for email, role, student_email, password in DEMO_USERS:
        if db.scalar(select(User.id).where(User.email == email)) is None:
            db.add(
                User(
                    email=email,
                    role=role,
                    student_id=student_ids.get(student_email) if student_email else None,
                    password_hash=password_hash.hash(password),
                )
            )
    db.flush()

    db.execute(
        insert(Enrollment)
        .values([dict(course_id=c, student_id=student_ids[s]) for c, s in ENROLLMENTS])
        .on_conflict_do_nothing(index_elements=["course_id", "student_id"])
    )
    copied = seed_lessons(db, student_ids)
    seed_feature_reads(db, student_ids)
    db.commit()
    sample_lesson = db.scalar(select(Lesson).where(
        Lesson.course_id == "modern-frontend", Lesson.position == 1,
    ).order_by(Lesson.id).limit(1))
    if sample_lesson and sample_lesson.transcript_text is None:
        transcript = (SEED_DIR / "frontend-intro.vtt").read_text(encoding="utf-8")
        cues = transcripts.chunks(transcript)
        try:
            vectors = asyncio.run(transcripts.create_vectors(cues))
        except AIUnavailable:
            sample_lesson.transcript_text = transcript
            db.commit()
            log.warning("saved demo transcript without vectors (embedding provider unavailable)")
        else:
            transcripts.replace(db, sample_lesson.id, transcript, cues, vectors)
    lessons = sum(len(v) for v in LESSONS.values())
    log.info(
        "demo data ready: %d courses, %d students, %d accounts, %d lessons (%d video files copied)",
        len(COURSES), len(STUDENTS), len(DEMO_USERS), lessons, copied,
    )


def bootstrap_admin(db: Session) -> None:
    if not settings.admin_email or not settings.admin_password:
        log.warning("ADMIN_EMAIL / ADMIN_PASSWORD are not set: no administrator was created")
        return
    if not MIN_PASSWORD_LENGTH <= len(settings.admin_password) <= MAX_PASSWORD_LENGTH:
        raise SystemExit(f"ADMIN_PASSWORD must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters")
    email = settings.admin_email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is None:
        db.add(User(email=email, role="admin", password_hash=password_hash.hash(settings.admin_password)))
        db.commit()
        log.info("administrator created")


def main() -> None:
    setup_logging()
    with SessionLocal() as db:
        if settings.is_production:
            bootstrap_admin(db)  # SEC-11: no demo users in production
        else:
            seed_demo(db)


if __name__ == "__main__":
    main()
