"""Favorites, tags, reviews, resume progress, and the extra-feature read routes."""

from datetime import date, datetime
from os import fstat
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from pydantic import Field, StringConstraints
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, aliased
from starlette.background import BackgroundTask

import feature_services
import services
import video_storage
from auth import AdminUser, CurrentUser
from db import get_db
from models import (
    Course,
    CourseEmbedding,
    CourseTag,
    Favorite,
    Lesson,
    LessonProgress,
    Review,
    Tag,
)
from problem import ApiError
from schemas import CamelInput, CamelModel, CourseTagOut, TagSlug, errors

router = APIRouter(tags=["extra features"])
SessionDep = Annotated[Session, Depends(get_db)]


class FavoriteOut(CamelModel):
    course_id: str
    title: str
    created_at: datetime


@router.get(
    "/favorites", response_model=list[FavoriteOut],
    summary="List the current student's favorite courses", responses=errors(401, 403),
)
def favorites(db: SessionDep, user: CurrentUser):
    student_id = feature_services.require_student(user)
    stmt = (
        select(Favorite.course_id, Course.title, Favorite.created_at)
        .join(Course, Course.id == Favorite.course_id)
        .where(Favorite.student_id == student_id)
        .order_by(Favorite.created_at.desc(), Favorite.course_id)
    )
    return db.execute(stmt).all()


class FavoriteCreated(CamelModel):
    course_id: str
    created_at: datetime


@router.post(
    "/favorites/{course_id}", response_model=FavoriteCreated, status_code=201,
    summary="Save a course to the current student's favorites", responses=errors(401, 403, 404, 409),
)
def add_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    return feature_services.add_favorite(db, user, course_id)


@router.delete(
    "/favorites/{course_id}", status_code=204,
    summary="Remove a saved course from the current student's favorites", responses=errors(401, 403, 404),
)
def remove_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    feature_services.remove_favorite(db, user, course_id)
    return Response(status_code=204)


class ReviewOut(CamelModel):
    id: int
    rating: int
    comment: str
    created_at: datetime


class OwnReviewOut(ReviewOut):
    is_hidden: bool


class AdminReviewOut(OwnReviewOut):
    course_id: str
    course_title: str


class ReviewIn(CamelInput):
    rating: int = Field(strict=True, ge=1, le=5)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ModerationIn(CamelInput):
    is_hidden: bool = Field(strict=True)


@router.get(
    "/courses/{course_id}/reviews", response_model=list[ReviewOut],
    summary="List the visible reviews for a course", responses=errors(404),
)
def reviews(course_id: str, db: SessionDep):
    services.get_course(db, course_id)
    return db.scalars(
        select(Review)
        .where(Review.course_id == course_id, Review.is_hidden.is_(False))
        .order_by(Review.created_at.desc(), Review.id.desc())
    ).all()


@router.post(
    "/courses/{course_id}/reviews", response_model=OwnReviewOut, status_code=201,
    summary="Review a course in which the current student is enrolled", responses=errors(401, 403, 404, 409, 422),
)
def add_review(course_id: str, data: ReviewIn, db: SessionDep, user: CurrentUser):
    return feature_services.write_review(db, user, course_id, data.rating, data.comment, create=True)


@router.get(
    "/courses/{course_id}/reviews/me", response_model=OwnReviewOut,
    summary="Read the enrolled student's own review", responses=errors(401, 403, 404),
)
def own_review(course_id: str, db: SessionDep, user: CurrentUser):
    return feature_services.review_for(db, user, course_id)


@router.put(
    "/courses/{course_id}/reviews/me", response_model=OwnReviewOut,
    summary="Edit the enrolled student's own review", responses=errors(401, 403, 404, 422),
)
def update_review(course_id: str, data: ReviewIn, db: SessionDep, user: CurrentUser):
    return feature_services.write_review(db, user, course_id, data.rating, data.comment, create=False)


@router.get(
    "/admin/reviews", response_model=list[AdminReviewOut],
    summary="Review all catalog feedback, including hidden reviews (admin)", responses=errors(401, 403),
)
def review_queue(db: SessionDep, _: AdminUser):
    stmt = (
        select(Review.id, Review.course_id, Course.title.label("course_title"),
               Review.rating, Review.comment, Review.created_at, Review.is_hidden)
        .join(Course, Course.id == Review.course_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
    )
    return db.execute(stmt).all()


@router.patch(
    "/reviews/{review_id}", response_model=OwnReviewOut,
    summary="Hide or restore a public review (admin)", responses=errors(401, 403, 404, 422),
)
def moderate_review(review_id: int, data: ModerationIn, db: SessionDep, _: AdminUser):
    return feature_services.moderate_review(db, review_id, data.is_hidden)


class TagOut(CamelModel):
    slug: str
    name: str
    courses_count: int


@router.get(
    "/tags", response_model=list[TagOut],
    summary="List tags, most used first", responses=errors(422),
)
def popular_tags(db: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 10):
    count = func.count(CourseTag.course_id)
    stmt = (
        select(Tag.slug, Tag.name, count.label("courses_count"))
        .outerjoin(CourseTag, CourseTag.tag_id == Tag.id)
        .group_by(Tag.id)
        .order_by(count.desc(), Tag.slug)
        .limit(limit)
    )
    return db.execute(stmt).all()


class TagIn(CamelInput):
    slug: TagSlug
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]


class CourseTagsIn(CamelInput):
    tags: list[TagSlug] = Field(max_length=100)


@router.post(
    "/tags", response_model=CourseTagOut, status_code=201,
    summary="Create a catalog tag (admin)", responses=errors(401, 403, 409, 422),
)
def create_tag(data: TagIn, db: SessionDep, _: AdminUser):
    return feature_services.add_tag(db, data.slug, data.name)


@router.delete(
    "/tags/{slug}", status_code=204,
    summary="Remove a tag and its course associations (admin)", responses=errors(401, 403, 404, 422),
)
def delete_tag(slug: TagSlug, db: SessionDep, _: AdminUser):
    feature_services.remove_tag(db, slug)
    return Response(status_code=204)


@router.put(
    "/courses/{course_id}/tags", response_model=list[CourseTagOut],
    summary="Replace the tag selection for a course (admin)", responses=errors(401, 403, 404, 422),
)
def set_tags(course_id: str, data: CourseTagsIn, db: SessionDep, _: AdminUser):
    try:
        return feature_services.replace_course_tags(db, course_id, data.tags)
    except feature_services.InvalidTags as error:
        raise RequestValidationError([{"loc": ("body", "tags"), "msg": str(error), "type": "value_error"}]) from None


class PositionOut(CamelModel):
    position_seconds: int
    updated_at: datetime | None


@router.get(
    "/lessons/{lesson_id}/position", response_model=PositionOut,
    summary="Read the enrolled student's saved position in a lesson", responses=errors(401, 403, 404, 422),
)
def position(lesson_id: int, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None:
        raise services.ServiceError("not-enrolled")
    lesson = services.get_lesson_for(db, user, lesson_id)
    if lesson.is_preview and services.enrollment_id_for(db, user, lesson.course_id) is None:
        raise services.ServiceError("not-enrolled")
    saved = db.get(LessonProgress, (user.student_id, lesson.id))
    return saved if saved else PositionOut(position_seconds=0, updated_at=None)


class PositionIn(CamelInput):
    position_seconds: int = Field(strict=True, ge=0, le=21_600)


@router.put(
    "/lessons/{lesson_id}/position", response_model=PositionOut,
    summary="Save the enrolled student's playback position", responses=errors(401, 403, 404, 422),
)
def save_position(lesson_id: int, data: PositionIn, db: SessionDep, user: CurrentUser):
    try:
        return feature_services.save_position(db, user, lesson_id, data.position_seconds)
    except feature_services.InvalidPosition as error:
        raise RequestValidationError([
            {"loc": ("body", "positionSeconds"), "msg": str(error), "type": "value_error"},
        ]) from None


class CourseCount(CamelModel):
    course_id: str
    title: str
    count: int


class DayCount(CamelModel):
    day: date
    count: int


class LessonCount(CamelModel):
    lesson_id: int
    title: str
    count: int


class AnalyticsOut(CamelModel):
    enrollments_by_course: list[CourseCount]
    enrollments_by_day: list[DayCount]
    popular_courses: list[CourseCount]
    top_completed_lessons: list[LessonCount]


ANALYTICS = text("""
WITH bounds AS (
    SELECT CAST(timezone('UTC', CURRENT_TIMESTAMP) AS date) + 1 AS end_day
), enrollments_in_period AS (
    SELECT e.course_id, course.title,
           CAST(date_trunc('day', e.enrolled_at AT TIME ZONE 'UTC') AS date) AS day
    FROM enrollments e JOIN courses course ON course.id = e.course_id
    CROSS JOIN bounds
    WHERE e.enrolled_at >= CAST(bounds.end_day - :days AS timestamp) AT TIME ZONE 'UTC'
      AND e.enrolled_at < CAST(bounds.end_day AS timestamp) AT TIME ZONE 'UTC'
), by_course AS (
    SELECT course_id, title, count(*) AS count
    FROM enrollments_in_period GROUP BY course_id, title
), daily_counts AS (
    SELECT day, count(*) AS count FROM enrollments_in_period GROUP BY day
), days_in_period AS (
    SELECT CAST(day_value AS date) AS day, COALESCE(daily_counts.count, 0) AS count
    FROM bounds
    CROSS JOIN LATERAL generate_series(
        CAST(bounds.end_day - :days AS timestamp), CAST(bounds.end_day - 1 AS timestamp), interval '1 day'
    ) AS day_value
    LEFT JOIN daily_counts ON daily_counts.day = CAST(day_value AS date)
), top_lessons AS (
    SELECT lesson.id AS lesson_id, lesson.title, count(*) AS count
    FROM lesson_progress progress JOIN lessons lesson ON lesson.id = progress.lesson_id
    CROSS JOIN bounds
    WHERE progress.completed_at >= CAST(bounds.end_day - :days AS timestamp) AT TIME ZONE 'UTC'
      AND progress.completed_at < CAST(bounds.end_day AS timestamp) AT TIME ZONE 'UTC'
      AND lesson.video_status = 'ready'
    GROUP BY lesson.id, lesson.title
    ORDER BY count DESC, lesson.id LIMIT 5
)
SELECT
    COALESCE((SELECT jsonb_agg(to_jsonb(by_course) ORDER BY count DESC, course_id) FROM by_course), '[]'::jsonb)
        AS enrollments_by_course,
    COALESCE((SELECT jsonb_agg(to_jsonb(days_in_period) ORDER BY day) FROM days_in_period), '[]'::jsonb)
        AS enrollments_by_day,
    COALESCE((SELECT jsonb_agg(to_jsonb(top_courses) ORDER BY count DESC, course_id)
              FROM (SELECT * FROM by_course ORDER BY count DESC, course_id LIMIT 5) top_courses), '[]'::jsonb)
        AS popular_courses,
    COALESCE((SELECT jsonb_agg(to_jsonb(top_lessons) ORDER BY count DESC, lesson_id) FROM top_lessons), '[]'::jsonb)
        AS top_completed_lessons
""")


@router.get(
    "/admin/analytics", response_model=AnalyticsOut,
    summary="Read enrollment and completion totals for a period (admin)", responses=errors(401, 403, 422),
)
def analytics(db: SessionDep, _: AdminUser, days: Annotated[int, Query(ge=1, le=365)] = 30):
    return db.execute(ANALYTICS, {"days": days}).mappings().one()


class SimilarOut(CamelModel):
    course_id: str
    title: str
    score: float


@router.get(
    "/courses/{course_id}/similar", response_model=list[SimilarOut],
    summary="Read similar courses using stored embeddings", responses=errors(404, 422),
)
def similar(course_id: str, db: SessionDep, limit: Annotated[int, Query(ge=1, le=10)] = 4):
    services.get_course(db, course_id)
    source = aliased(CourseEmbedding)
    distance = CourseEmbedding.embedding.cosine_distance(source.embedding)
    stmt = (
        select(CourseEmbedding.course_id, Course.title, (1 - distance).label("score"))
        .join(Course, Course.id == CourseEmbedding.course_id)
        .join(source, source.course_id == course_id)
        .where(CourseEmbedding.course_id != course_id, CourseEmbedding.model == source.model, distance <= 2.0)
        .order_by(distance, CourseEmbedding.course_id)
        .limit(limit)
    )
    return db.execute(stmt).all()


@router.get(
    "/lessons/{lesson_id}/poster", response_class=Response,
    summary="Read the public poster of a published lesson",
    responses={**errors(404, 422), 200: {"content": {"image/jpeg": {}}}},
)
def poster(lesson_id: int, db: SessionDep):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not lesson.has_video:
        raise services.ServiceError("lesson-not-found")
    if lesson.poster_key is None:
        raise ApiError(404, "poster-not-found", "This lesson has no poster")
    try:
        file = video_storage.path_for(lesson.poster_key).open("rb")
    except (FileNotFoundError, IsADirectoryError, ValueError):
        raise ApiError(404, "poster-not-found", "This lesson has no poster") from None
    db.close()
    size = fstat(file.fileno()).st_size
    return StreamingResponse(
        video_storage.read_bytes(file, 0, size), media_type="image/jpeg",
        headers={"Content-Length": str(size), "Cache-Control": "private", "X-Content-Type-Options": "nosniff"},
        background=BackgroundTask(file.close),
    )


class TranscriptOut(CamelModel):
    transcript_text: str | None


@router.get(
    "/lessons/{lesson_id}/transcript", response_model=TranscriptOut,
    summary="Read the current lesson transcript for editing (admin)", responses=errors(401, 403, 404, 422),
)
def transcript(lesson_id: int, db: SessionDep, _: AdminUser):
    return services.get_lesson_for_admin(db, lesson_id)
