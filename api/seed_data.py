"""Idempotent demo data (FR-08) and the production admin bootstrap (SEC-11).

Run any number of times: existing rows are kept, nothing is duplicated.
"""

import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from config import settings
from db import SessionLocal
from logs import setup_logging
from models import Course, Enrollment, Student, User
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
    db.commit()
    log.info("demo data ready: %d courses, %d students, %d accounts", len(COURSES), len(STUDENTS), len(DEMO_USERS))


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
