"""Favorite, tag, review and resume mutations."""

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import services
from models import Course, CourseTag, Favorite, Lesson, LessonProgress, Review, Tag, User


class InvalidTags(ValueError):
    pass


class InvalidPosition(ValueError):
    pass


def require_student(user: User) -> int:
    if user.student_id is None:
        raise services.ServiceError("student-profile-required")
    return user.student_id


def add_favorite(db: Session, user: User, course_id: str) -> Favorite:
    student_id = require_student(user)
    if db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(read=True, key_share=True)) is None:
        raise services.ServiceError("course-not-found")
    stmt = (
        insert(Favorite).values(student_id=student_id, course_id=course_id)
        .on_conflict_do_nothing().returning(Favorite)
    )
    item = db.scalar(stmt)
    if item is None:
        raise services.ServiceError("already-favorited")
    services.commit(db)
    return item


def remove_favorite(db: Session, user: User, course_id: str) -> None:
    student_id = require_student(user)
    removed = db.scalar(delete(Favorite).where(
        Favorite.student_id == student_id, Favorite.course_id == course_id,
    ).returning(Favorite.course_id))
    if removed is None:
        raise services.ServiceError("favorite-not-found")
    services.commit(db)


def add_tag(db: Session, slug: str, name: str) -> Tag:
    tag = db.scalar(insert(Tag).values(slug=slug, name=name).on_conflict_do_nothing().returning(Tag))
    if tag is None:
        raise services.ServiceError("tag-exists")
    services.commit(db)
    return tag


def remove_tag(db: Session, slug: str) -> None:
    removed = db.scalar(delete(Tag).where(Tag.slug == slug).returning(Tag.id))
    if removed is None:
        raise services.ServiceError("tag-not-found")
    services.commit(db)


def replace_course_tags(db: Session, course_id: str, slugs: list[str]) -> list[Tag]:
    if db.scalar(select(Course.id).where(Course.id == course_id).with_for_update(key_share=True)) is None:
        raise services.ServiceError("course-not-found")
    tags = list(db.scalars(
        select(Tag).where(Tag.slug.in_(slugs)).order_by(Tag.name).with_for_update(read=True, key_share=True)
    ))
    missing = set(slugs) - {tag.slug for tag in tags}
    if missing:
        raise InvalidTags(f"Unknown tags: {', '.join(sorted(missing))}")
    db.execute(delete(CourseTag).where(CourseTag.course_id == course_id))
    if tags:
        db.execute(insert(CourseTag).values([{"course_id": course_id, "tag_id": tag.id} for tag in tags]))
    services.emit(db, "course.updated", courseId=course_id)
    services.commit(db)
    return tags


def enrolled_student(db: Session, user: User, course_id: str, *, lock: bool, message: str | None = None) -> int:
    if user.student_id is None:
        raise services.ServiceError("not-enrolled", message)
    services.get_course(db, course_id)
    if services.enrollment_id_for(db, user, course_id, lock=lock) is None:
        raise services.ServiceError("not-enrolled", message)
    return user.student_id


def review_for(db: Session, user: User, course_id: str) -> Review:
    student_id = enrolled_student(db, user, course_id, lock=False, message="Enroll in the course to review it")
    review = db.scalar(select(Review).where(Review.course_id == course_id, Review.student_id == student_id))
    if review is None:
        raise services.ServiceError("review-not-found")
    return review


def write_review(db: Session, user: User, course_id: str, rating: int, comment: str, *, create: bool) -> Review:
    student_id = enrolled_student(db, user, course_id, lock=True, message="Enroll in the course to review it")
    if create:
        stmt = (
            insert(Review).values(student_id=student_id, course_id=course_id, rating=rating, comment=comment)
            .on_conflict_do_nothing().returning(Review)
        )
    else:
        stmt = update(Review).where(Review.student_id == student_id, Review.course_id == course_id).values(
            rating=rating, comment=comment,
        ).returning(Review)
    item = db.scalar(stmt)
    if item is None:
        raise services.ServiceError("already-reviewed" if create else "review-not-found")
    services.emit(db, "course.updated", courseId=course_id)
    services.commit(db)
    return item


def moderate_review(db: Session, review_id: int, hidden: bool) -> Review:
    item = db.scalar(update(Review).where(Review.id == review_id).values(is_hidden=hidden).returning(Review))
    if item is None:
        raise services.ServiceError("review-not-found")
    services.emit(db, "course.updated", courseId=item.course_id)
    services.commit(db)
    return item


def save_position(db: Session, user: User, lesson_id: int, seconds: int) -> LessonProgress:
    if user.student_id is None:
        raise services.ServiceError("not-enrolled")
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not lesson.has_video:
        raise services.ServiceError("lesson-not-found")
    student_id = enrolled_student(db, user, lesson.course_id, lock=True)
    duration = db.scalar(select(Lesson.duration_seconds).where(
        Lesson.id == lesson_id, Lesson.video_status == "ready",
    ).with_for_update(read=True))
    if duration is None:
        raise services.ServiceError("lesson-not-found")
    if seconds > duration:
        raise InvalidPosition("Position must be within the lesson duration")
    stmt = insert(LessonProgress).values(student_id=student_id, lesson_id=lesson_id, position_seconds=seconds)
    saved = db.scalars(stmt.on_conflict_do_update(
        index_elements=[LessonProgress.student_id, LessonProgress.lesson_id],
        set_={"position_seconds": stmt.excluded.position_seconds, "updated_at": func.now()},
    ).returning(LessonProgress)).one()
    services.commit(db)
    return saved
