"""Completion certificate records and immutable issue-time snapshots."""

import secrets

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Certificate, Course, Student


def for_enrollment(db: Session, student_id: int, course_id: str) -> Certificate | None:
    return db.scalar(select(Certificate).where(
        Certificate.student_id == student_id, Certificate.course_id == course_id,
    ))


def issue(db: Session, student_id: int, course_id: str) -> Certificate:
    student = db.get_one(Student, student_id)
    course = db.get_one(Course, course_id)
    statement = insert(Certificate).values(
        code=secrets.token_urlsafe(16), student_id=student_id, course_id=course_id,
        student_name=student.name, course_title=course.title,
    ).on_conflict_do_nothing(index_elements=[Certificate.student_id, Certificate.course_id]).returning(Certificate)
    created = db.scalar(statement)
    if created is not None:
        return created
    return db.scalars(select(Certificate).where(
        Certificate.student_id == student_id, Certificate.course_id == course_id,
    )).one()
