"""Idempotent demo data (FR-08) and the production admin bootstrap (SEC-11).

Run any number of times: existing rows are kept, nothing is duplicated.
"""

import logging
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import video_storage
from config import settings
from db import SessionLocal
from logs import setup_logging
from models import Course, Enrollment, Lesson, LessonProgress, Student, User
from security import password_hash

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


def seed_lessons(db: Session, student_ids: dict[str, int]) -> int:
    """Lessons with deterministic file names, so a second run copies nothing and inserts nothing."""
    created_files = 0
    for course_id, lessons in LESSONS.items():
        for position, (title, description, preview) in enumerate(lessons, start=1):
            kind = "webm" if (course_id, position) == ("ai-integration", 5) else "mp4"
            key = f"{uuid.uuid5(SEED_NAMESPACE, f'{course_id}/{position}').hex}.{kind}"
            source = SEED_DIR / f"sample.{kind}"
            target = video_storage.path_for(key)
            if not target.exists():
                shutil.copyfile(source, target)
                created_files += 1
            db.execute(
                insert(Lesson)
                .values(
                    course_id=course_id, position=position, title=title, description=description,
                    duration_seconds=5, is_preview=preview, video_key=key, video_type=kind,
                    video_size=source.stat().st_size, video_status="ready",
                )
                .on_conflict_do_nothing(index_elements=["video_key"])
            )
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
    db.commit()
    lessons = sum(len(v) for v in LESSONS.values())
    log.info(
        "demo data ready: %d courses, %d students, %d accounts, %d lessons (%d video files copied)",
        len(COURSES), len(STUDENTS), len(DEMO_USERS), lessons, copied,
    )


def bootstrap_admin(db: Session) -> None:
    if not settings.admin_email or not settings.admin_password:
        log.warning("ADMIN_EMAIL / ADMIN_PASSWORD are not set: no administrator was created")
        return
    if not 15 <= len(settings.admin_password) <= 128:
        raise SystemExit("ADMIN_PASSWORD must be 15-128 characters")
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
