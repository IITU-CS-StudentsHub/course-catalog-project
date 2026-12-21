"""Business rules shared by REST and GraphQL (API-04). Nothing here knows about HTTP."""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import certificate_service
import video_storage
from models import (
    Certificate,
    Course,
    CourseEmbedding,
    CourseLike,
    Enrollment,
    Lesson,
    LessonProgress,
    Review,
    Student,
    User,
)

# Constraint name -> code. Names come from the naming_convention in db.py.
CONSTRAINT_ERRORS = {
    "students_email_key": "email-taken",
    "users_email_key": "email-taken",
    "enrollments_course_id_student_id_key": "already-enrolled",
    "enrollments_course_id_fkey": "course-not-found",
    "enrollments_student_id_fkey": "student-not-found",
    "courses_pkey": "course-id-taken",
}

MESSAGES = {
    "email-taken": "This e-mail is already registered",
    "already-enrolled": "The student is already enrolled in this course",
    "course-not-found": "Course not found",
    "student-not-found": "Student not found",
    "enrollment-not-found": "Enrollment not found",
    "course-id-taken": "A course with this id already exists",
    "course-has-enrollments": "The course has enrollments and cannot be deleted",
    "enrollment-has-certificate": "Enrollment cannot be cancelled after receiving a certificate",
    "lesson-not-found": "Lesson not found",
    "video-not-found": "This lesson has no video",
    "not-enrolled": "Enroll in the course to open this lesson",
    "student-profile-required": "This feature requires a student account",
    "already-favorited": "This course is already in your favorites",
    "favorite-not-found": "This course is not in your favorites",
    "tag-exists": "A tag with that slug or name already exists",
    "tag-not-found": "Tag not found",
    "already-reviewed": "You already reviewed this course",
    "review-not-found": "Review not found",
}


class ServiceError(Exception):
    """An expected error with a code that REST and GraphQL translate in their own way."""

    def __init__(self, code: str, message: str | None = None):
        message = message or MESSAGES.get(code, code)
        super().__init__(message)
        self.code = code
        self.message = message


# --- post-commit events (RT-01): published only after a successful commit ------

EventPublisher = Callable[[list[dict]], None]
_publishers: list[EventPublisher] = []


def add_event_publisher(publisher: EventPublisher) -> None:
    _publishers.append(publisher)


def emit(db: Session, event_type: str, **payload) -> None:
    db.info.setdefault("pending_events", []).append({"type": event_type, **payload})


def commit(db: Session, overrides: dict[str, str] | None = None) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        db.info.pop("pending_events", None)
        diag = getattr(getattr(exc, "orig", None), "diag", None)
        constraint = getattr(diag, "constraint_name", None)
        mapping = {**CONSTRAINT_ERRORS, **(overrides or {})}
        if constraint in mapping:
            raise ServiceError(mapping[constraint]) from exc
        raise
    events = db.info.pop("pending_events", [])
    if events:
        for publisher in _publishers:
            publisher(events)


# --- access helpers -------------------------------------------------------------


def can_access_student(user: User, student_id: int) -> bool:
    """An administrator sees everyone, a student only themselves (owner from the token)."""
    return user.role == "admin" or (user.student_id is not None and user.student_id == student_id)


def get_student_for(db: Session, user: User, student_id: int) -> Student:
    """Someone else's profile is indistinguishable from a missing one (ADR-1: 404)."""
    if not can_access_student(user, student_id):
        raise ServiceError("student-not-found")
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("student-not-found")
    return student


def normalize_email(email: str) -> str:
    return email.strip().lower()


# --- registration and students ---------------------------------------------------


def register_student(db: Session, email: str, name: str, password_hash: str) -> User:
    """Create the student and user in the transaction that starts their session."""
    email = normalize_email(email)
    student = Student(name=name.strip(), email=email)
    db.add(student)
    try:
        db.flush()
        user = User(email=email, password_hash=password_hash, role="student", student_id=student.id)
        db.add(user)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ServiceError("email-taken") from None
    return user


def create_student(db: Session, name: str, email: str) -> Student:
    student = Student(name=name.strip(), email=normalize_email(email))
    db.add(student)
    commit(db)
    return student


# --- courses ------------------------------------------------------------------------


def enrolled_count_subquery():
    return (
        select(func.count(Enrollment.id))
        .where(Enrollment.course_id == Course.id)
        .correlate(Course)
        .scalar_subquery()
    )


def lessons_aggregate_subqueries():
    """Number and total duration of ready lessons, as correlated subqueries (API-05)."""
    ready = (Lesson.course_id == Course.id) & (Lesson.video_status == "ready")
    count = select(func.count(Lesson.id)).where(ready).correlate(Course).scalar_subquery()
    duration = (
        select(func.coalesce(func.sum(Lesson.duration_seconds), 0)).where(ready).correlate(Course).scalar_subquery()
    )
    return count, duration


def course_with_aggregates():
    lessons_count, duration = lessons_aggregate_subqueries()
    ratings = (
        select(Review.course_id, func.avg(Review.rating).label("average"), func.count().label("reviews_count"))
        .where(Review.is_hidden.is_(False))
        .group_by(Review.course_id)
        .subquery()
    )
    return (
        select(
            Course, enrolled_count_subquery(), lessons_count, duration,
            ratings.c.average, func.coalesce(ratings.c.reviews_count, 0),
        )
        .outerjoin(ratings, ratings.c.course_id == Course.id)
        .options(selectinload(Course.tags))
    )


def get_course(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("course-not-found")
    return course


def enrolled_count(db: Session, course_id: str) -> int:
    return db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)) or 0


def liked_course(db: Session, course_id: str, user_id: int) -> bool:
    get_course(db, course_id)
    return db.get(CourseLike, (course_id, user_id)) is not None


def like_course(db: Session, course_id: str, user_id: int) -> Course:
    # Keep the course available to the foreign key while registering the like.
    existing = db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(read=True, key_share=True))
    if existing is None:
        raise ServiceError("course-not-found")
    inserted = db.scalar(
        insert(CourseLike).values(course_id=course_id, user_id=user_id)
        .on_conflict_do_nothing().returning(CourseLike.user_id)
    )
    if inserted is None:
        return get_course(db, course_id)
    course = db.scalars(
        update(Course).where(Course.id == course_id).values(likes=Course.likes + 1).returning(Course)
    ).one()
    emit(db, "course.liked", courseId=course_id, likes=course.likes)
    commit(db)
    return course


def unlike_course(db: Session, course_id: str, user_id: int) -> Course:
    existing = db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(read=True, key_share=True))
    if existing is None:
        raise ServiceError("course-not-found")
    deleted = db.scalar(
        delete(CourseLike)
        .where(CourseLike.course_id == course_id, CourseLike.user_id == user_id)
        .returning(CourseLike.user_id)
    )
    if deleted is None:
        return get_course(db, course_id)
    course = db.scalars(
        update(Course)
        .where(Course.id == course_id)
        .values(likes=func.greatest(Course.likes - 1, 0))
        .returning(Course)
    ).one()
    emit(db, "course.liked", courseId=course_id, likes=course.likes)
    commit(db)
    return course


def create_course(db: Session, data: dict) -> Course:
    course = Course(**data)
    db.add(course)
    emit(db, "course.updated", courseId=course.id)
    commit(db)
    return course


def update_course(db: Session, course_id: str, data: dict) -> Course:
    course = db.get(Course, course_id, with_for_update={"key_share": True})
    if course is None:
        raise ServiceError("course-not-found")
    if any(getattr(course, field) != data[field] for field in ("title", "description", "level")):
        db.execute(delete(CourseEmbedding).where(CourseEmbedding.course_id == course_id))
    for key, value in data.items():
        setattr(course, key, value)
    emit(db, "course.updated", courseId=course.id)
    commit(db)
    return course


def delete_course(db: Session, course_id: str) -> None:
    course = get_course(db, course_id)
    keys = _lesson_file_keys(db, select(Lesson).where(Lesson.course_id == course_id))
    db.delete(course)
    emit(db, "course.deleted", courseId=course_id)
    # Same FK, different meaning: on delete it is a conflict, not a missing course (FR-07).
    commit(db, overrides={"enrollments_course_id_fkey": "course-has-enrollments"})
    # Files go only after the rows are gone (lessons are deleted by ON DELETE CASCADE).
    for key in keys:
        video_storage.delete(key)


# --- enrollments --------------------------------------------------------------------


def enroll(db: Session, user: User, course_id: str, student_id: int | None) -> Enrollment:
    if student_id is None:
        if user.student_id is None:
            raise ServiceError("student-not-found", "studentId is required for this account")
        student_id = user.student_id
    if not can_access_student(user, student_id):
        raise ServiceError("student-not-found")
    # Serialize enrollment changes for the same course so each event carries its committed total.
    db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(key_share=True))
    enrollment = Enrollment(course_id=course_id, student_id=student_id)
    db.add(enrollment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        raise ServiceError(CONSTRAINT_ERRORS.get(constraint, "course-not-found")) from exc
    emit(db, "enrollment.created", courseId=course_id, enrolled=enrolled_count(db, course_id))
    commit(db)
    return enrollment


def cancel_enrollment(db: Session, user: User, enrollment_id: int) -> None:
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None or not can_access_student(user, enrollment.student_id):
        raise ServiceError("enrollment-not-found")
    course_id = enrollment.course_id
    db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(key_share=True))
    enrollment = db.get(Enrollment, enrollment_id, populate_existing=True)
    if enrollment is None:
        raise ServiceError("enrollment-not-found")
    if user.role != "admin":
        active_certificate = db.scalar(
            select(Certificate.id).where(
                Certificate.student_id == enrollment.student_id,
                Certificate.course_id == course_id,
                Certificate.revoked_at.is_(None),
            )
        )
        if active_certificate is not None:
            raise ServiceError("enrollment-has-certificate")
    db.delete(enrollment)
    db.flush()
    emit(db, "enrollment.deleted", courseId=course_id, enrolled=enrolled_count(db, course_id))
    commit(db)


# --- lessons (VID-02, Table 5.1) ---------------------------------------------------------


def _lesson_file_keys(db: Session, stmt) -> list[str]:
    keys: list[str] = []
    for lesson in db.scalars(stmt):
        keys += [k for k in (lesson.video_key, lesson.poster_key) if k]
    return keys


def lessons_of_course(db: Session, course_id: str, include_drafts: bool) -> list[Lesson]:
    get_course(db, course_id)
    stmt = select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.position, Lesson.id)
    if not include_drafts:
        stmt = stmt.where(Lesson.video_status == "ready")
    return list(db.scalars(stmt))


def enrollment_id_for(
    db: Session, user: User, course_id: str, *, lock: bool = False, exclusive: bool = False,
) -> int | None:
    if user.student_id is None:
        return None
    stmt = select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.student_id == user.student_id)
    return db.scalar(stmt.with_for_update(read=not exclusive, key_share=exclusive) if lock or exclusive else stmt)


def get_lesson_for_admin(db: Session, lesson_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("lesson-not-found")
    return lesson


def get_lesson_for(db: Session, user: User, lesson_id: int) -> Lesson:
    """Admin: any lesson. Others: only ready lessons; enrolled students, or anyone signed in for a preview."""
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("lesson-not-found")
    if user.role == "admin":
        return lesson
    if lesson.video_status != "ready":
        raise ServiceError("lesson-not-found")  # a draft does not exist for non-admins
    if lesson.is_preview or enrollment_id_for(db, user, lesson.course_id) is not None:
        return lesson
    raise ServiceError("not-enrolled")


def create_lesson(db: Session, course_id: str, data: dict) -> Lesson:
    existing = db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(key_share=True))
    if existing is None:
        raise ServiceError("course-not-found")
    if data.get("position") is None:
        last = db.scalar(select(func.max(Lesson.position)).where(Lesson.course_id == course_id))
        data["position"] = (last or 0) + 1
    else:
        pos = data["position"]
        collision = db.scalar(
            select(Lesson.id).where(Lesson.course_id == course_id, Lesson.position == pos).limit(1)
        )
        if collision is not None:
            db.execute(
                update(Lesson)
                .where(Lesson.course_id == course_id, Lesson.position >= pos)
                .values(position=Lesson.position + 1)
            )
            emit(db, "course.updated", courseId=course_id)
    lesson = Lesson(course_id=course_id, **data)
    db.add(lesson)
    commit(db)
    return lesson


def update_lesson(db: Session, lesson_id: int, data: dict) -> Lesson:
    lesson = get_lesson_for_admin(db, lesson_id)
    db.scalar(select(Course.id).where(Course.id == lesson.course_id).with_for_update(key_share=True))
    lesson = db.get(Lesson, lesson_id, populate_existing=True)
    if lesson is None:
        raise ServiceError("lesson-not-found")
    if data.get("position") is None:
        data.pop("position", None)  # keep the current position
    else:
        old_pos = lesson.position
        new_pos = data["position"]
        if new_pos != old_pos:
            collision = db.scalar(
                select(Lesson.id)
                .where(
                    Lesson.course_id == lesson.course_id,
                    Lesson.id != lesson.id,
                    Lesson.position == new_pos,
                )
                .limit(1)
            )
            if collision is not None:
                if new_pos < old_pos:
                    db.execute(
                        update(Lesson)
                        .where(
                            Lesson.course_id == lesson.course_id,
                            Lesson.id != lesson.id,
                            Lesson.position >= new_pos,
                            Lesson.position < old_pos,
                        )
                        .values(position=Lesson.position + 1)
                    )
                else:
                    old_occupied = db.scalar(
                        select(Lesson.id)
                        .where(
                            Lesson.course_id == lesson.course_id,
                            Lesson.id != lesson.id,
                            Lesson.position == old_pos,
                        )
                        .limit(1)
                    )
                    if old_occupied is None:
                        db.execute(
                            update(Lesson)
                            .where(
                                Lesson.course_id == lesson.course_id,
                                Lesson.id != lesson.id,
                                Lesson.position > old_pos,
                                Lesson.position <= new_pos,
                            )
                            .values(position=Lesson.position - 1)
                        )
                    else:
                        db.execute(
                            update(Lesson)
                            .where(
                                Lesson.course_id == lesson.course_id,
                                Lesson.id != lesson.id,
                                Lesson.position >= new_pos,
                            )
                            .values(position=Lesson.position + 1)
                        )
    for key, value in data.items():
        setattr(lesson, key, value)
    emit(db, "course.updated", courseId=lesson.course_id)
    commit(db)
    return lesson


def delete_lesson(db: Session, lesson_id: int) -> None:
    lesson = get_lesson_for_admin(db, lesson_id)
    keys = [k for k in (lesson.video_key, lesson.poster_key) if k]
    course_id = lesson.course_id
    db.delete(lesson)  # progress marks go by ON DELETE CASCADE
    emit(db, "course.updated", courseId=course_id)
    commit(db)
    for key in keys:
        video_storage.delete(key)


def attach_video(db: Session, lesson_id: int, key: str, kind: str, size: int) -> Lesson:
    """Point the lesson at a freshly written file; the old file is deleted only after the commit."""
    try:
        lesson = db.get(Lesson, lesson_id, populate_existing=True, with_for_update=True)
        if lesson is None:
            raise ServiceError("lesson-not-found")
        old = [k for k in (lesson.video_key, lesson.poster_key) if k]
        lesson.video_key, lesson.video_type, lesson.video_size = key, kind, size
        lesson.poster_key = lesson.video_codec = None
        lesson.video_status = "processing"
        emit(db, "lesson.video_status", courseId=lesson.course_id, lessonId=lesson.id, status="processing")
        emit(db, "course.updated", courseId=lesson.course_id)
        commit(db)
    except Exception:
        video_storage.delete(key)  # no orphan file when the DB write fails
        raise
    for k in old:
        if k != key:
            video_storage.delete(k)
    return lesson


# --- lesson progress (VID-05) ----------------------------------------------------------


@dataclass(frozen=True)
class CourseProgress:
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


def summarize_progress(lesson_ids: list[int], completed: set[int]) -> CourseProgress:
    done = [lesson_id for lesson_id in lesson_ids if lesson_id in completed]
    total = len(lesson_ids)
    next_lesson = next((lesson_id for lesson_id in lesson_ids if lesson_id not in completed), None)
    return CourseProgress(done, len(done), total, len(done) * 100 // total if total else 0, next_lesson)


def enrolled_course_progress(db: Session, course_id: str, student_id: int) -> CourseProgress:
    stmt = (
        select(Lesson.id, LessonProgress.completed_at)
        .outerjoin(
            LessonProgress,
            (LessonProgress.lesson_id == Lesson.id) & (LessonProgress.student_id == student_id),
        )
        .where(Lesson.course_id == course_id, Lesson.video_status == "ready")
        .order_by(Lesson.position, Lesson.id)
    )
    rows = db.execute(stmt).all()
    return summarize_progress([row.id for row in rows], {row.id for row in rows if row.completed_at is not None})


def course_progress(db: Session, user: User, course_id: str) -> CourseProgress:
    get_course(db, course_id)
    if user.student_id is None or enrollment_id_for(db, user, course_id) is None:
        return CourseProgress([], 0, 0, 0, None)
    return enrolled_course_progress(db, course_id, user.student_id)


def update_lesson_progress(db: Session, user: User, lesson_id: int, completed: bool) -> CourseProgress:
    if user.student_id is None:
        raise ServiceError("not-enrolled")
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not lesson.has_video:
        raise ServiceError("lesson-not-found")
    course_id, student_id = lesson.course_id, user.student_id
    if enrollment_id_for(db, user, course_id, exclusive=True) is None:
        raise ServiceError("not-enrolled")

    # The enrollment lock orders cancellation against progress writes. Lock the lesson too
    # so its deletion cannot cascade through the mark while this transaction is updating it.
    ready = db.scalar(
        select(Lesson.id)
        .where(Lesson.id == lesson_id, Lesson.video_status == "ready")
        .with_for_update(read=True)
    )
    if ready is None:
        raise ServiceError("lesson-not-found")

    if completed:
        stmt = insert(LessonProgress).values(student_id=student_id, lesson_id=lesson_id, completed_at=func.now())
        db.execute(stmt.on_conflict_do_update(
            index_elements=[LessonProgress.student_id, LessonProgress.lesson_id],
            set_={"completed_at": stmt.excluded.completed_at},
            where=LessonProgress.completed_at.is_(None),
        ))
    else:
        # Clearing completion keeps the existing resume position and is safe to repeat.
        db.execute(update(LessonProgress).where(
            LessonProgress.student_id == student_id,
            LessonProgress.lesson_id == lesson_id,
            LessonProgress.completed_at.is_not(None),
        ).values(completed_at=None, updated_at=LessonProgress.updated_at))
    progress = enrolled_course_progress(db, course_id, student_id)
    if completed and progress.percent == 100:
        certificate_service.issue(db, student_id, course_id)
    commit(db)
    return progress
